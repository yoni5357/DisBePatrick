import httpx
import json
import logging
from tenacity import retry, stop_after_attempt, wait_exponential
from src.config import Config

logger = logging.getLogger(__name__)

class GammaClient:
    def __init__(self):
        self.base_url = Config.GAMMA_API_URL

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    def fetch_events(self, limit=50, offset=0):
        """Fetch active events from Gamma API"""
        params = {
            "closed": "false",
            "limit": limit,
            "offset": offset,
            "order": "volume_24h:desc" # Prioritize high volume events
        }
        
        try:
            response = httpx.get(self.base_url, params=params, timeout=10.0)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Error fetching events from Gamma: {e}")
            raise

    def fetch_all_active_markets(self, max_pages=None):
        """Helper to fetch a chunk of active markets"""
        if max_pages is None:
            max_pages = Config.MAX_SCAN_PAGES
        all_markets = []
        for page in range(max_pages):
            try:
                data = self.fetch_events(limit=50, offset=page*50)
                if not data:
                    break
                
                for event in data:
                    markets = event.get('markets', [])
                    for m in markets:
                        # Parse outcomes and clobTokenIds if they are strings
                        outcomes = m.get('outcomes')
                        if isinstance(outcomes, str):
                            try:
                                outcomes = json.loads(outcomes)
                            except:
                                outcomes = []
                        m['outcomes'] = outcomes

                        clob_token_ids = m.get('clobTokenIds')
                        if isinstance(clob_token_ids, str):
                            try:
                                clob_token_ids = json.loads(clob_token_ids)
                            except:
                                clob_token_ids = []
                        m['clobTokenIds'] = clob_token_ids

                        # We only care about binary markets for now
                        if m.get('active') and not m.get('closed'):
                             all_markets.append({
                                 "event_id": event.get('id'),
                                 "event_title": event.get('title'),
                                 "event_slug": event.get('slug'),
                                 "event_volume": event.get('volume_24h'),
                                 "raw_event": event,
                                 "market": m
                             })
            except Exception as e:
                logger.error(f"Error filtering markets: {e}")
                break
        return all_markets
