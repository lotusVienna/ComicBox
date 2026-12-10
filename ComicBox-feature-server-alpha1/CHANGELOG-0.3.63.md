# ComicBox 0.3.63 — Functional local library management

## Implemented
- Replaced placeholder local library overview with live data from existing `GET /api/library` and `GET /api/admin/settings`.
- Added live totals: comic count, total pages, CBX count, and CBZ count.
- Added format distribution visualization.
- Added search across title, filename, category, folder, series, and writer metadata.
- Added format filter (all / CBX / CBZ).
- Added sorting by title, page count ascending/descending, and modification time.
- Added paginated display (30 rows at a time).
- Added a “查看” action that opens the existing ComicBox comic detail view.
- Added a manual rescan action using existing `POST /api/library/refresh`; the UI polls while a scan is active.
- Kept the online gallery import tab and its UI preview unchanged.
- No deletion, move, rename, or metadata-write operations were added.

## Data behavior
- The server's existing library index currently includes `.cbz` and `.cbx` archives only.
- Invalid/corrupt archives are skipped by the existing scanner; they do not appear in the list.
- File sizes are not currently exposed by the API, so this version does not claim storage-size totals.

## Validation
- Python source compilation passed.
- JavaScript syntax check passed.
- HTML parsed with no duplicate IDs.
- ZIP integrity check passed.
