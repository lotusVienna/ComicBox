# ComicBox Server — GTB Service Token Integration v1.2

## Scope
- Removed the ComicBox administrator login system in v1.1 remains in effect.
- GTB pairing health check now uses `GET /api/v1/health` with `X-GTB-Service-Token`.
- CBWeb now includes a GTB connection panel with URL and password-type Token input, test, verify-and-save, status, and disconnect actions.
- Saved Token is never returned by the connection-status endpoint and is not populated back into the browser.
- Gallery business requests now require an explicitly saved pairing; legacy environment-variable Token fallback has been removed.
- Documented v1 routes are used for state, jobs, job actions, and settings.
- Directory listing and directory creation still use `/api/dirs` and `/api/mkdir`, which are not specified in the supplied GTB API v1 manual. These two operations require separate GTB API confirmation before they can be considered v1-compatible.

## Security
- Token remains encrypted at rest using AES-256-GCM.
- Encryption key remains at `/data/security/gtb-token.key`; preserve it together with the SQLite database during backup/restore.
- Token is sent from browser to CB Server only during pairing submission; all GTB requests are made server-side.
- Restrict port 8780 to the trusted LAN; this build has no ComicBox application-level admin login.

## Validation
- Python compileall: PASS.
- Pytest: 36 passed, 2 deprecation warnings.
- Tests cover v1 health route, pairing UI controls, no Token in status response, explicit pairing requirement, and saved-token header on v1 state request.
- Docker image build and live iStoreOS/GTB integration were not run in this environment.
