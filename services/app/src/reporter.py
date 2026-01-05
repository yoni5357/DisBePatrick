from sqlalchemy import func
from datetime import datetime
from src.db import get_db
from src.models import TradeLog
import logging

logger = logging.getLogger(__name__)

class Reporter:
    def print_daily_stats(self):
        try:
            db = next(get_db())
            
            # Simple query for "today" (UTC)
            today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            
            query = db.query(TradeLog).filter(TradeLog.timestamp >= today_start)
            
            trades = query.all()
            total_attempts = len(trades)
            
            # Cluster breakdown
            cluster_stats = {}
            for t in trades:
                cid = t.cluster_id or "Unclustered"
                if cid not in cluster_stats:
                    cluster_stats[cid] = {"count": 0, "pnl": 0.0}
                cluster_stats[cid]["count"] += 1
                cluster_stats[cid]["pnl"] += t.realized_pnl
            
            top_clusters = sorted(cluster_stats.items(), key=lambda x: x[1]['pnl'], reverse=True)[:3]
            cluster_report = "\nTop Clusters:\n"
            for cid, stats in top_clusters:
                cluster_report += f"  - [{cid}]: {stats['count']} trades, ${stats['pnl']:.2f}\n"

            if total_attempts == 0:
                logger.info("Daily Report: No trades attempted today yet.")
                return

            filled = [t for t in trades if t.status == "FILLED_BOTH"]
            success_count = len(filled)
            success_rate = (success_count / total_attempts) * 100
            
            total_pnl = sum(t.realized_pnl for t in trades)
            avg_edge = sum(t.expected_edge for t in trades) / total_attempts if total_attempts else 0
            
            report = (
                f"\n=== DAILY SIMULATION REPORT ===\n"
                f"Date: {today_start.date()}\n"
                f"Cycles/Trades Attempted: {total_attempts}\n"
                f"Successful Arbs: {success_count} ({success_rate:.1f}%)\n"
                f"Average Expected Edge: {avg_edge:.4f}\n"
                f"Total Realized PnL (Simulated): ${total_pnl:.2f}\n"
                f"{cluster_report}"
                f"===============================\n"
            )
            print(report) # Print to stdout for logs
            logger.info(report)
            
        except Exception as e:
            logger.error(f"Error generating report: {e}")
