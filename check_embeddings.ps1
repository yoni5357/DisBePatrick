# Helper script to check the status of event embeddings and clusters
Write-Host "=== Event Embedding Status ===" -ForegroundColor Cyan
docker exec poly_db psql -U user -d polymarket_sim -c "SELECT embedding_status, count(*) FROM events GROUP BY embedding_status;"

Write-Host "`n=== Cluster Generation Overview ===" -ForegroundColor Cyan
docker exec poly_db psql -U user -d polymarket_sim -c "SELECT count(*) as total_clusters FROM (SELECT distinct cluster_id FROM event_clusters) as tmp; SELECT count(*) as total_cluster_memberships FROM event_clusters;"

Write-Host "`n=== Sample Clusters (Anchor -> Member) ===" -ForegroundColor Cyan
docker exec poly_db psql -U user -d polymarket_sim -c "SELECT e1.title as anchor, e2.title as member, c.similarity_score FROM event_clusters c JOIN events e1 ON c.cluster_id = e1.id JOIN events e2 ON c.event_id = e2.id LIMIT 20;"

Write-Host "`nDone."
