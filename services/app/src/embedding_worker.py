import logging
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
from sqlalchemy import func
import datetime
from src.db import get_db
from src.models import Event
from src.config import Config

logger = logging.getLogger(__name__)

from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type

class EmbeddingWorker:
    def __init__(self):
        self._model = None
        self._connect_to_chroma()

    @property
    def model(self):
        if self._model is None:
            logger.info("Loading embedding model (lazy)...")
            self._model = SentenceTransformer('all-MiniLM-L6-v2', device='cpu')
        return self._model

    @retry(stop=stop_after_attempt(30), wait=wait_fixed(2))
    def _connect_to_chroma(self):
        try:
            logger.info(f"Connecting to ChromaDB at {Config.CHROMA_HOST}:{Config.CHROMA_PORT}...")
            self.chroma_client = chromadb.HttpClient(host=Config.CHROMA_HOST, port=int(Config.CHROMA_PORT))
            # Use cosine distance for better text similarity matching
            self.collection = self.chroma_client.get_or_create_collection(
                name="polymarket_events",
                metadata={"hnsw:space": "cosine"}
            )
            logger.info("Connected to ChromaDB.")
        except Exception as e:
            logger.error(f"Failed to connect to ChromaDB: {e}")
            import traceback
            logger.error(traceback.format_exc())
            raise e
        
    def process_pending_events(self, batch_size=50):
        db = next(get_db())
        try:
            # Fetch pending events
            pending_events = db.query(Event).filter(Event.embedding_status == 'PENDING').limit(batch_size).all()
            
            if not pending_events:
                return 0
                
            logger.info(f"Embedding {len(pending_events)} new events...")
            
            ids = []
            documents = []
            metadatas = []
            
            for event in pending_events:
                # Normalize title
                clean_title = (event.title or "").lower().strip()
                if not clean_title:
                    continue
                    
                ids.append(event.id)
                documents.append(clean_title)
                metadatas.append({
                    "volume": event.volume or 0.0,
                    "active": True  # Simplified, assume if we fetched it it's somewhat relevant
                })
                
            if ids:
                # Generate Embeddings
                embeddings = self.model.encode(documents).tolist()
                
                # Upsert to Chroma
                self.collection.upsert(
                    ids=ids,
                    embeddings=embeddings,
                    documents=documents,
                    metadatas=metadatas
                )
                
                # Mark as DONE
                for event in pending_events:
                    event.embedding_status = 'DONE'
                    event.embedded_at = datetime.datetime.utcnow()
                
                db.commit()
                
            return len(pending_events)
            
        except Exception as e:
            logger.error(f"Error in embedding worker: {e}")
            db.rollback()
            return 0
        finally:
            db.close()
