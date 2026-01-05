import logging
import time
from src.config import Config
from src.gamma_client import GammaClient
from src.clob_client_public import ClobClient
from src.simulator import Simulator
from src.db import get_db
from src.models import Event, Market, EventCluster

logger = logging.getLogger(__name__)

class Scanner:
    def __init__(self):
        self.gamma = GammaClient()
        self.clob = ClobClient()
        self.simulator = Simulator()
        self.markets_cache = []
        self.last_markets_fetch = 0
        self.MARKETS_REFRESH_INTERVAL = 60 # Refresh market list every minute

    def refresh_markets(self):
        if time.time() - self.last_markets_fetch > self.MARKETS_REFRESH_INTERVAL:
            logger.info("Refreshing markets list...")
            self.markets_cache = self.gamma.fetch_all_active_markets()
            self.last_markets_fetch = time.time()
            self._persist_markets(self.markets_cache)
            logger.info(f"Found {len(self.markets_cache)} active markets.")

    def _persist_markets(self, markets_data):
        from src.db import SessionLocal
        db = SessionLocal()
        try:
            logger.info(f"Attempting to persist {len(markets_data)} items...")
            added_events = set()
            added_markets = set()
            
            for item in markets_data:
                # 1. Update/Insert Event
                event_id = str(item['event_id'])
                event_data = {
                    'id': event_id,
                    'title': item['event_title'],
                    'slug': item['event_slug'],
                    'volume': float(item['event_volume'] or 0),
                    'raw_data': item['raw_event']
                }
                
                if event_id not in added_events:
                    event = db.get(Event, event_id)
                    if not event:
                        event = Event(**event_data)
                        db.add(event)
                    else:
                        event.volume = event_data['volume']
                        event.title = event_data['title']
                    added_events.add(event_id)
                
                # 2. Update/Insert Market
                m_data = item['market']
                market_id = str(m_data['id'])
                if market_id not in added_markets:
                    market = db.get(Market, market_id)
                    if not market:
                        market = Market(
                            id=market_id,
                            event_id=event_id,
                            question=m_data['question'],
                            outcomes=m_data['outcomes']
                        )
                        db.add(market)
                    else:
                        market.active = True
                    added_markets.add(market_id)
                    
            db.commit()
            logger.info(f"Successfully persisted {len(markets_data)} markets/events.")
        except Exception as e:
            logger.error(f"Failed to persist markets: {e}")
            import traceback
            logger.error(traceback.format_exc())
            db.rollback()
        finally:
            db.close()

    def run_cycle(self):
        self.refresh_markets()
        
        # New Strategy: Scan by Clusters
        # 1. Fetch top clusters from DB
        db = next(get_db())
        try:
            # Get unique cluster IDs (anchors) ordered by volume (implicitly via subquery or join if needed, but for now just limit)
            clusters = db.query(EventCluster.cluster_id).distinct().limit(Config.SCAN_CLUSTER_LIMIT).all()
            cluster_ids = [c[0] for c in clusters]
            
            # Map valid event IDs in these clusters
            cluster_items = db.query(EventCluster).filter(EventCluster.cluster_id.in_(cluster_ids)).all()
            # Target both anchors and their discovered semantic neighbors
            target_event_ids = set(cluster_ids) | set([item.event_id for item in cluster_items])
            
            # Fallback: if no clusters yet, scan top volume raw markets
            if not target_event_ids:
                subset = sorted(self.markets_cache, key=lambda x: float(x['event_volume'] or 0), reverse=True)[:30]
            else:
                # Log cluster titles for visibility
                anchor_titles = db.query(Event.title).filter(Event.id.in_(cluster_ids)).all()
                titles_str = ", ".join([t[0] for t in anchor_titles])
                logger.info(f"Targeting Clusters: {titles_str}")
                
                subset = [m for m in self.markets_cache if m['event_id'] in target_event_ids]

        finally:
            db.close()
        
        best_costs = [] # List of (cost, question)
        markets_checked = 0
        
        for item in subset:
            market = item['market']
            event_id = item['event_id']
            
            # Find cluster_id for this market
            cluster_id = None
            if target_event_ids:
                # Inefficient lookup but okay for sim loop < 100 items
                # Real implementation would join or map upfront
                for ci in cluster_items:
                    if ci.event_id == event_id:
                        cluster_id = ci.cluster_id
                        break

            outcomes = market.get('outcomes', [])
            clob_token_ids = market.get('clobTokenIds', [])
            
            if len(outcomes) != 2 or len(clob_token_ids) != 2:
                logger.debug(f"Skipping {market.get('id')}: Outcomes/Tokens mismatch")
                continue

            token_yes = clob_token_ids[0]
            token_no = clob_token_ids[1]
            
            if token_yes == token_no:
                logger.debug(f"Skipping {market.get('id')}: Duplicate token IDs")
                continue
            
            ob_yes = self.clob.get_orderbook(token_yes)
            ob_no = self.clob.get_orderbook(token_no)
            
            if not ob_yes or not ob_no:
                logger.debug(f"Skipping {market.get('id')}: Missing Orderbook")
                continue
                
            cost = self._check_arb(market, ob_yes, ob_no, token_yes, token_no, cluster_id)
            if cost and cost < 1.05:
                best_costs.append((cost, market.get('question')))
                best_costs.sort(key=lambda x: x[0])
                best_costs = best_costs[:3]
                
            markets_checked += 1
            
        if markets_checked > 0:
            summary = " | ".join([f"{c:.4f}: {q[:30]}" for c, q in best_costs])
            logger.info(f"Cycle Checked {markets_checked} markets. Top 3 Costs: {summary}")

    def _check_arb(self, market, ob_yes, ob_no, token_yes, token_no, cluster_id=None):
        asks_yes = ob_yes.get('asks', [])
        asks_no = ob_no.get('asks', [])
        
        if not asks_yes or not asks_no:
            return

        best_ask_yes_price = float(asks_yes[0]['price'])
        best_ask_no_price = float(asks_no[0]['price'])
        
        # CHECK: Minimum Depth
        yes_size = float(asks_yes[0]['size'])
        no_size = float(asks_no[0]['size'])
        MIN_DEPTH = 5.0 # $5 min depth
        
        if (best_ask_yes_price * yes_size < MIN_DEPTH) or (best_ask_no_price * no_size < MIN_DEPTH):
            # We skip logging this as failure to avoid spam, just ignore
            return

        total_cost = best_ask_yes_price + best_ask_no_price
        
        # SAFETY: Bad Data Check
        if total_cost > 1.05:
            logger.debug(f"Data anomaly: cost {total_cost:.4f} for {market['id']}")
            return total_cost

        # Arb condition: YES + NO <= 1 - BUFFER
        if total_cost <= (1.0 - Config.ARB_BUFFER):
            log_msg = f"ARB DETECTED! {market['question']} | Cost: {total_cost:.4f} (Yes: {best_ask_yes_price}, No: {best_ask_no_price})"
            logger.info(log_msg)
            
            self.simulator.execute_arb(
                market=market,
                yes_price=best_ask_yes_price,
                no_price=best_ask_no_price,
                total_cost=total_cost,
                cluster_id=cluster_id
            )
        
        return total_cost
