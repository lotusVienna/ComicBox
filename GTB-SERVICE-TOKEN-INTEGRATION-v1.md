# CB Server – GTB Service Token Integration v1

Date: 2026-12-12

## Implemented

- GTB pairing health check now uses `GET /api/v1/health` with `X-GTB-Service-Token`.
- Gallery state, job creation/actions, and settings requests now use the documented `/api/v1/*` routes.
- Gallery business requests require an explicitly saved pairing. The legacy `COMICBOX_GTB_SERVICE_TOKEN` environment-variable fallback has been removed so disconnecting in the admin UI fails closed.
- Existing AES-256-GCM encrypted credential storage is retained.
- Added a GTB connection panel to the ComicBox admin online-import page: test, pair/save, view connection metadata, and disconnect.
- The saved Token is never returned by the connection-status endpoint, written to localStorage, or rendered back into the browser after saving.
- Added integration tests for the v1 health route, v1 state route, and fail-closed behavior when unpaired.

## API routes used

- `GET /api/v1/health`
- `GET /api/v1/state`
- `GET /api/v1/info` (reserved for capability discovery; not yet consumed)
- `POST /api/v1/jobs`
- `POST /api/v1/jobs/{id}/pause|resume|remove`
- `GET|POST /api/v1/settings`

## Important compatibility note

The supplied GTB API v1 manual does not document `/api/dirs` or `/api/mkdir`. The existing directory picker is based on the older API and must not be considered verified against v1 until GTB documents or confirms those endpoints. The core pairing and documented state/job/settings paths are migrated.

The manual also does not specify the exact JSON schemas for `/api/v1/state`, `/api/v1/jobs`, or `/api/v1/settings`. Current CB Server request/response field mapping is retained from the existing integration and still requires a real GTB v7 smoke test.

## Verification

- Python compile check: PASS
- Automated tests: 35 passed
- Docker image build: not run in this environment
- Live iStoreOS ↔ GTB v7 API test: pending

## Deployment

Back up the current CB Server data volume, especially:

- `/data/comicbox-server.sqlite3`
- `/data/security/gtb-token.key`

The SQLite database and matching encryption key must be preserved together. If the key is lost, the stored GTB Token cannot be decrypted and must be paired again.

After deployment, open ComicBox Admin → Online Gallery Import → GTB Service Connection, enter the GTB base URL and the Service Access Token copied from GTB, click Test Connection, then Verify & Save.
