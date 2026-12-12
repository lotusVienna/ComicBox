# ComicBox Server GTB Integration v1.6

## UI refinements
- GTB modal action buttons (Test connection / Verify and save / Disconnect) are now equal-sized at 96 × 34 px, reduced from 112 × 38 px.
- Button font size reduced to 10 px for proportionate visual balance.
- Online-gallery tab hover tooltip delay reduced from 2 seconds to 1 second. Mouse-leave still removes the tooltip immediately.

## Validation
- Pytest: 52 passed.
- Node JavaScript syntax check: passed.
- ZIP integrity: checked after packaging.
- Docker build and live iStoreOS integration were not run.
- Two existing FastAPI on_event deprecation warnings remain.
