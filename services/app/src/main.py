import time
import schedule
import logging
from src.config import Config
from src.scanner import Scanner
from src.reporter import Reporter
from src.embedding_worker import EmbeddingWorker
from src.cluster_builder import ClusterBuilder
from src.migrate import run_migrations

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("Main")

def main():
    logger.info("Starting Polymarket Arbitrage Sim Bot (Semantic Upgrade)...")
    
    # Run DB migrations on startup
    try:
        run_migrations()
    except Exception as e:
        logger.error(f"Migration failed (db might not be ready yet): {e}")
        time.sleep(5)
    
    scanner = Scanner()
    reporter = Reporter()
    embedder = EmbeddingWorker()
    builder = ClusterBuilder()
    
    # Schedule Background Jobs
    # 1. Daily Report
    schedule.every().day.at("00:00").do(reporter.print_daily_stats)
    
    # 2. Embedding Generation (Process new events every minute)
    schedule.every(1).minutes.do(embedder.process_pending_events)
    
    # 3. Cluster Building (Rebuild clusters every 5 mins)
    schedule.every(5).minutes.do(builder.build_clusters)
    
    logger.info(f"Entering main loop. Scan interval: {Config.SCAN_INTERVAL}s")
    
    # Run initial scan to populate DB, then process embeddings/clusters
    logger.info("Running initial scan pass...")
    try:
        scanner.run_cycle()
    except Exception as e:
        logger.error(f"Initial scan failed: {e}")

    logger.info("Running initial embedding/cluster pass...")
    embedder.process_pending_events()
    builder.build_clusters()
    reporter.print_daily_stats()
    
    while True:
        try:
            start_time = time.time()
            
            scanner.run_cycle()
            schedule.run_pending()
            
            elapsed = time.time() - start_time
            sleep_time = max(0, Config.SCAN_INTERVAL - elapsed)
            time.sleep(sleep_time)
            
        except KeyboardInterrupt:
            logger.info("Stopping bot...")
            break
        except Exception as e:
            logger.error(f"Error in main loop: {e}")
            time.sleep(5) # Prevent tight loop on error

if __name__ == "__main__":
    main()
