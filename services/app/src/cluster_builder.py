import logging
from src.config import Config
from src.db import get_db
from src.models import Event, EventCluster
from src.embedding_worker import EmbeddingWorker  # Reuse chroma connection if possible or new
import chromadb

from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type

logger = logging.getLogger(__name__)

class ClusterBuilder:
    def __init__(self):
        self._connect_to_chroma()

    @retry(stop=stop_after_attempt(30), wait=wait_fixed(2), retry=retry_if_exception_type(Exception))
    def _connect_to_chroma(self):
        logger.info(f"Connecting to ChromaDB at {Config.CHROMA_HOST}:{Config.CHROMA_PORT}...")
        self.chroma_client = chromadb.HttpClient(host=Config.CHROMA_HOST, port=int(Config.CHROMA_PORT))
        # Match embedding worker: use cosine distance
        self.collection = self.chroma_client.get_or_create_collection(
            name="polymarket_events",
            metadata={"hnsw:space": "cosine"}
        )
        logger.info("Connected to ChromaDB.")

    def build_clusters(self, volume_threshold=0.0):
        """
        Scan high volume events, find their semantic neighbors, and persist clusters.
        """
        db = next(get_db())
        try:
            # 0. Clear existing clusters for a fresh rebuild
            db.query(EventCluster).delete()
            db.commit()
            
            # 1. Get high volume events that are already embedded
            anchors = db.query(Event).filter(
                Event.volume >= volume_threshold,
                Event.embedding_status == 'DONE'
            ).order_by(Event.volume.desc()).limit(Config.CLUSTER_LIMIT).all()
            
            count_new = 0
            
            for anchor in anchors:
                # 2. Query Chroma for neighbors
                results = self.collection.query(
                    query_texts=[anchor.title.lower()],
                    n_results=20, # Widened neighbor search
                    include=["metadatas", "distances", "documents"]
                )
                
                ids = results['ids'][0]
                distances = results['distances'][0]
                
                # Chroma returns distance (cosine distance). Similarity = 1 - distance.
                # Careful: default might be l2 or cosine. 
                # sentence-transformers + chroma default is typically Cosine Distance. 
                # Sim = 1 - dist? range 0-2? 
                # Actually newer Chroma uses l2 by default if not specified? 
                # Let's assume standard behavior: we filter by what returned.
                
                cluster_rows = []
                for i, event_id in enumerate(ids):
                    # Filter: Skip self-match (anchor clustering with itself)
                    if event_id == anchor.id:
                        continue
                        
                    dist = distances[i]
                    # Log first neighbor for debugging
                    if i == 0:
                        logger.debug(f"Anchor {anchor.id} first neighbor dist: {dist}")
                    
                    if dist > (1 - Config.SIMILARITY_THRESHOLD):
                        continue
                        
                    cluster_rows.append(EventCluster(
                        cluster_id=anchor.id,
                        event_id=event_id,
                        similarity_score=1.0 - dist
                    ))
                
                if cluster_rows:
                    db.add_all(cluster_rows)
                    count_new += 1
            
            db.commit()
            if count_new > 0:
                logger.info(f"Built {count_new} new clusters.")
                
        except Exception as e:
            logger.error(f"Error building clusters: {e}")
            db.rollback()
        finally:
            db.close()
