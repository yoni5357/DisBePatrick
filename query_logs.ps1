Write-Host "=== Recent 10 Trades in Simulator ==="
docker exec poly_db psql -U user -d polymarket_sim -c "SELECT timestamp, substring(question from 1 for 40) as question, status, realized_pnl FROM trade_logs ORDER BY timestamp DESC LIMIT 10;"

Write-Host "`n=== Cumulative Realized PnL ==="
docker exec poly_db psql -U user -d polymarket_sim -c "SELECT SUM(realized_pnl) as total_pnl FROM trade_logs;"

Write-Host "`n=== Trade Status Breakdown ==="
docker exec poly_db psql -U user -d polymarket_sim -c "SELECT status, COUNT(*) as count FROM trade_logs GROUP BY status;"

Write-Host "`nDone."
