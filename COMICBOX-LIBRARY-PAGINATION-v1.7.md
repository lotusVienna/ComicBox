# ComicBox Server v1.7 — Library list pagination

## Changes
- Removed the per-row "查看" action from the local library table.
- Kept "编辑信息" for CBX entries.
- Replaced incremental "加载更多" with numbered pagination controls.
- Added page-size selector: 30, 50, or 100 comics per page.
- Added previous/next controls and current page indicator.
- Search, format filter, and sort changes reset to page 1.
- Page-level selection and select-all now apply to the current page only.

## Validation
- Pytest: 56 passed.
- Node JavaScript syntax check: passed.
- ZIP integrity: checked.
- Docker build and live iStoreOS integration were not run.
