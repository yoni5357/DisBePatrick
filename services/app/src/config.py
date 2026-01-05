import os

class Config:
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/polymarket_sim")
    CHROMA_HOST = os.getenv("CHROMA_HOST", "chromadb")
    CHROMA_PORT = os.getenv("CHROMA_PORT", "8000")
    GAMMA_API_URL = "https://gamma-api.polymarket.com/events"
    CLOB_API_URL = "https://clob.polymarket.com"
    SCAN_INTERVAL = 2  # seconds
    ARB_BUFFER = 0.001
    MIN_PROFIT_THRESHOLD = 0.0  # We want to see all arbs even if small for sim
    MAX_NOTIONAL = 25.0
    LATENCY_MIN_MS = 200
    LATENCY_MAX_MS = 800
    MAX_SCAN_PAGES = 5  # Increased from 2 to scan 250 markets by default
    
    # Clustering Settings
    CLUSTER_LIMIT = 200        # Widened search: use more high-volume anchors
    SCAN_CLUSTER_LIMIT = 50    # How many clusters to target during a scan cycle
    SIMILARITY_THRESHOLD = 0.95 # Tightened threshold: only very similar events
