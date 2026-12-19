# Runbook: Database backup & restore

The SQLite file (`./payflow.db`, or `/data/payflow.db` in Docker)
contains merchants (API-key **hashes**), payments, the ledger and
all progress. Treat backups as secrets: they contain key hashes and
full payment history. Never commit a database or backup to git
(`*.db` is gitignored for exactly this reason).

**Backup (server stopped, or use the SQLite online backup):**
```bash
sqlite3 payflow.db ".backup payflow-backup-$(date +%F).db"
# Docker volume:
docker run --rm -v payflow-data:/data -v "$PWD":/backup alpine \
  cp /data/payflow.db /backup/payflow-backup.db
```

**Restore:**
1. Stop the server.
2. Replace the DB file with the backup (keep the `-wal`/`-shm`
   sidecars consistent: delete stale sidecars after replacing).
3. Start the server; migrations run forward automatically and
   `GET /ready` confirms the DB answers.
4. Verify: `GET /api/v1/ledger/balance` trial balance balanced,
   merchant keys still authenticate (hashes restored with the file).

**Never:** edit the DB by hand to "fix" a balance — balances are
derived from ledger entries; a hand-edited file breaks the audit
trail the ledger exists to provide. Restore a backup or post a
correcting entry through the API.
