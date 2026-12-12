# ComicBox Server GTB Integration v1.6.2

## UI refinements
- Added 13px spacing between the GTB connection action buttons and the saved-token status message.
- Fixed the administration sidebar to the viewport below the application top bar; it now stays in place while the main content scrolls.
- Kept the sidebar's service-running indicator anchored at the bottom of the sidebar.
- Removed the "演示界面" label from the sidebar footer.
- Adjusted the main content offset to account for the fixed sidebar.

## Validation
- Pytest: 54 passed.
- Docker build and live iStoreOS integration were not run.
- Two existing FastAPI on_event deprecation warnings remain.
