# ComicBox 0.3.60 — Online Gallery Import UI Preview

## Source review
- Reviewed GalleryToCbxWeb ASP.NET Core/.NET 8 source, Playwright downloader, job queue, settings, Docker files, and CBX packaging.
- The source emits CBX schema version 1 with `manifest.json`, `index.json`, optional `cover.jpg`, and original image files under `pages/`.
- This matches the CBX container layout currently used by ComicBox.

## UI changes
- Added an “在线画廊导入” sub-tab inside Admin > 漫画库管理.
- Kept the existing local library overview unchanged under “本地漫画库”.
- Added a gallery URL entry area, task queue, progress bars, statuses, demo pause/resume/remove controls, queue summary, and import settings preview.
- All new UI interactions are local demo state only. No external website requests, image downloads, CBX creation, or server API calls are performed.

## Integration notes for the later functional phase
- Port the job queue and downloader into the existing FastAPI service rather than deploying a second .NET container.
- Persist task state and per-page progress robustly.
- Use the existing ComicBox library root and existing CBX writer/validator where possible.
- Keep source-specific scraping behind an adapter; this reviewed source currently targets E-Hentai page markup.
- Review metadata mapping (including the fixed `age_rating` value) before generating production CBX files.

## Validation
- Python source compilation passed.
- JavaScript syntax check (`node --check`) passed.
- HTML parsed with no duplicate IDs.
- ZIP integrity check passed.
