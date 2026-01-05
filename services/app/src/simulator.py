import time
import random
import logging
from src.db import get_db
from src.models import TradeLog
from src.config import Config

logger = logging.getLogger(__name__)

class Simulator:
    def __init__(self):
        pass

    def execute_arb(self, market, yes_price, no_price, total_cost, cluster_id=None):
        """
        Simulate placing orders.
        Parameters:
            market (dict): Market data
            yes_price (float): Detected YES price
            no_price (float): Detected NO price
            total_cost (float): Sum of prices
            cluster_id (str): Cluster ID if applicable
        """
        
        # 1. Simulate Latency
        latency_ms = random.randint(Config.LATENCY_MIN_MS, Config.LATENCY_MAX_MS)
        time.sleep(latency_ms / 1000.0)
        
        # 2. Determine Fill Probability based on latency and "market heat" (randomized for sim)
        # Higher latency = higher chance the arb is gone
        # Let's say 90% fill rate if latency < 300ms, decaying to 50% at 800ms
        
        fill_prob = max(0.2, 1.0 - (latency_ms / 1500.0))
        
        is_filled = random.random() < fill_prob
        
        status = "NO_FILL"
        filled_size = 0.0
        realized_pnl = 0.0
        failure_reason = None
        
        intended_size = Config.MAX_NOTIONAL
        
        if is_filled:
            # 3. Handle Partial / One-Leg Fills
            # 10% chance of one leg fail
            if random.random() < 0.1:
                status = "ONE_LEG"
                filled_size = intended_size
                # If one leg fills, we are exposed. 
                # Outcome is binary 0 or 1. EV is roughly price.
                # Loss is roughly 1 - price if we lose, or 1 profit if win.
                # For sim simplicity: we dump the leg immediately at a loss (slippage).
                # Slippage loss ~ 5%
                realized_pnl = -(filled_size * 0.05)
                failure_reason = "Leg 2 failed to lift"
            else:
                status = "FILLED_BOTH"
                filled_size = intended_size
                # PnL = (1.0 - total_cost) * size
                edge_per_unit = 1.0 - total_cost
                realized_pnl = edge_per_unit * filled_size
        else:
            status = "NO_FILL"
            failure_reason = "Market moved / Order missed"
        
        # 4. Log to DB
        self._log_trade(
            market=market,
            yes_price=yes_price,
            no_price=no_price,
            total_cost=total_cost,
            intended_size=intended_size,
            filled_size=filled_size,
            status=status,
            realized_pnl=realized_pnl,
            failure_reason=failure_reason,
            cluster_id=cluster_id
        )
        
    def _log_trade(self, market, yes_price, no_price, total_cost, intended_size, filled_size, status, realized_pnl, failure_reason, cluster_id=None):
        try:
            db = next(get_db())
            log_entry = TradeLog(
                market_id=market.get('id'),
                question=market.get('question'),
                condition_id=market.get('conditionId'),
                cluster_id=cluster_id,
                yes_price=yes_price,
                no_price=no_price,
                total_price=total_cost,
                expected_edge=(1.0 - total_cost),
                intended_size=intended_size,
                filled_size=filled_size,
                status=status,
                realized_pnl=realized_pnl,
                failure_reason=failure_reason
            )
            db.add(log_entry)
            db.commit()
            logger.info(f"Trade Logged: {status} | PnL: ${realized_pnl:.2f}")
        except Exception as e:
            logger.error(f"Failed to log trade: {e}")
