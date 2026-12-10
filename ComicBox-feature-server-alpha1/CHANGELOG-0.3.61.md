# ComicBox 0.3.61 — Gallery import output directory picker

## Changes
- Added a “CBX 输出目录” field to Admin > 漫画库管理 > 在线画廊导入.
- Added a “选择目录” button that opens the existing server-side directory picker.
- Reused `/api/admin/directories`; no second directory browsing implementation was added.
- The selected output directory is written into the UI field and kept separate from System Settings' active library-root selection.
- The selection is UI-only in this preview; no downloads or CBX files are written.

## Validation
- Python source compilation passed.
- JavaScript syntax check (`node --check`) passed.
- HTML parsed with no duplicate IDs.
- ZIP integrity check passed.
