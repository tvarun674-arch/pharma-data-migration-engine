# Pharmaceutical migration engine
Educational prototype; synthetic data only.
## Architecture
Browser → HTTP JSON API → Migration service → SQLite. Batches store source digest, counts and status; products store normalized ID and name; quarantine stores rejected raw records and reasons; audit stores ingest and rollback events.
## Run
Python 3.10+, no dependencies. Run python app.py and open http://127.0.0.1:8000. APP_DB overrides database path.
## API
POST /ingest accepts source text, fmt (csv/json), mapping (target id/name to source column names), optional expected SHA-256. GET /batches lists batches; GET /batches/{id} reconciles actual records and quarantine; POST /rollback accepts batch ID and deletes only that batch's accepted products while preserving audit and quarantine.
## Integrity
SHA-256 is calculated over UTF-8 source text, not original binary file bytes. Transactions serialize writers. Duplicate IDs are rejected across active batches. Rollback is atomic and does not restore previously rejected records.
## Tests
python -m unittest -v engine test_migration
Covers mapping, CSV/JSON, duplicates, invalid rows, hash mismatch, persistence, rollback and HTTP integration.
## Limits
Two target fields, no individual authentication, no TLS, no production-scale streaming, no tamper-proof audit or formal GxP validation. Do not use real patient or proprietary data. Public hosting requires security and durable storage changes.
