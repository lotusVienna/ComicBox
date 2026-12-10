# ComicBox 0.3.58 — Admin settings and library path

## Changes
- Removed the redundant “返回漫画库” action from the admin page header.
- Changed the settings reload control to an icon-only button; the refresh glyph is approximately twice its previous text-glyph size.
- Added a functional library-root editor in System Settings.
- Added `POST /api/admin/library-root` with directory validation and a mounted-root boundary.
- Persisted the selected library root in `comicbox-runtime.json` beside the database; the setting is restored at server startup.
- Applying a new library root starts a background library index refresh.
- The operation changes the indexing root only. It does not move, overwrite, or delete comic files.
- Database path remains read-only in this iteration.

## Important deployment limitation
The selected directory must already be mounted inside the Docker container and must be within the original configured library mount root (normally `/library`). To use a new host directory, add its volume mapping to Docker Compose and recreate the container first.

## Validation
- Python source compilation passed.
- JavaScript syntax check (`node --check`) passed.
- ZIP integrity check passed after packaging.
