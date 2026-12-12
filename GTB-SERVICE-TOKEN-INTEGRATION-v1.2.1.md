# GTB Service Token Integration v1.2.1

## Changes
- Unified the post-pairing UI refresh: after a successful save, reload the saved GTB connection and immediately refresh the gallery state using the same server-side credential source.
- On page initialization, load the saved GTB pairing and then refresh gallery state.
- After disconnect, refresh both the pairing display and gallery state so the business UI cannot retain a stale connected state.
- Set all three GTB pairing buttons to the same fixed dimensions (112 × 38 px).
- Added hover lift, pressed feedback, keyboard focus ring, disabled feedback, and a loading spinner.
- Added `prefers-reduced-motion` handling.
- Bumped the app.js cache key to `gtb-token-v1.2.1`.

## Validation
- Pytest: 39 passed.
- FastAPI emits two existing `on_event` deprecation warnings.
- Docker image build and live iStoreOS/GTB integration were not run in this environment.

## Deployment note
Back up and preserve `/data/comicbox-server.sqlite3` and `/data/security/gtb-token.key`.
