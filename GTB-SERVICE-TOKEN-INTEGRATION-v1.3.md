# GTB Service Integration v1.3

## UI and settings source changes
- Removed the "新功能预览" badge from the online gallery tab.
- Removed the CBX output-directory input and directory picker from the add-import-task panel. The destination is controlled by GTB.
- Removed the ComicBox-side "save import settings" action; GTB settings are displayed read-only and must be changed in GTB's own management UI.
- Renamed "导入设置预览" to "设置预览" and removed the gear icon.
- Settings preview reads GTB `/api/v1/state` settings: GTB save directory, image delay range, rate-limit auto-resume interval, and temporary-file cleanup policy.
- Backend now preserves the original GTB `saveDir` as `settings.gtbSaveDir` for display, while keeping the host-mapped path separately in `settings.saveDir` for internal output promotion.
- Adding a download task no longer sends a local output path or posts stale ComicBox-side settings to GTB.
- Improved settings preview card layout and responsive spacing.

## Path handling
- GTB's configured path is displayed as returned by GTB (for example `/staging`).
- ComicBox retains its internal `/staging` volume mapping for completed-file promotion and library import.
- The user cannot override GTB's output directory from ComicBox.

## Validation
- Pytest: 42 passed.
- Two existing FastAPI `on_event` deprecation warnings remain.
- Docker build and live iStoreOS/GTB integration were not run in this environment.
