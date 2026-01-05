import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
from src.config import Config
import logging

logger = logging.getLogger(__name__)

class ClobClient:
    def __init__(self):
        self.base_url = Config.CLOB_API_URL

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=0.5, min=1, max=5))
    def get_orderbook(self, token_id: str):
        """Fetch Level 2 orderbook for a specific token"""
        url = f"{self.base_url}/book?token_id={token_id}"
        
        try:
            response = httpx.get(url, timeout=5.0)
            if response.status_code == 404:
                return None
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.warning(f"Error fetching OB for {token_id}: {e}")
            return None

    def get_prices(self, condition_id: str):
        """
        Currently the public CLOB API is best queried by token_id (asset_id).
        However, for simulation, we need to map markets to their YES/NO token IDs.
        
        If we have the market object from Gamma, we can extract the token_ids for outcomes[0] and outcomes[1].
        """
        pass
