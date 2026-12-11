<<<<<<< HEAD
# ComicBox Server (alpha.1)

An API for browsing existing ComicBox CBZ and CBX archives, with controlled CBX manifest editing when an explicit write mount is configured.
=======
# ComicBox Server (alpha.1) 

A read-only API for browsing existing ComicBox CBZ and CBX archives.
>>>>>>> d728d7ae38818ed77d764ef68b321e71a3183345

## API

- `GET /api/health`
- `GET /api/library?q=keyword`
- `GET /api/comics/{id}`
- `GET /api/comics/{id}/pages/{page_number}`
<<<<<<< HEAD
- `PATCH /api/comics/{id}/metadata` (CBX only; requires explicit write mount)
- `POST /api/comics/metadata/batch` (up to 100 CBX files; supports partial-field edits and add/remove/replace list operations)
=======
>>>>>>> d728d7ae38818ed77d764ef68b321e71a3183345
- Interactive API docs: `/docs`

Library items keep the original `id` field as the relative archive path for
backward compatibility and add `comic_id` as a persistent UUID for cross-client
features. CBX archives use a valid embedded `metadata.comic_id` on first
registration. CBZ archives receive a server-generated UUID stored in SQLite.
The server identity database also fingerprints archive content, allowing the
UUID to survive a file rename or move within the library. Unchanged files are
cached by path, size, and modification time to avoid hashing the archive on
every library scan.

The identity database is stored at `COMICBOX_DATABASE_PATH` (default
`/data/comicbox-server.sqlite3`). Keep the Docker named volume mounted at
`/data`; deleting that volume will delete server-side identity mappings.

## Local development

```bash
cd server
python -m pip install -r requirements.txt
COMICBOX_LIBRARY_ROOT=/path/to/Comics uvicorn app.main:app --host 127.0.0.1 --port 8780
```

## Security boundary

- The library mount in the supplied Compose file is read-only.
<<<<<<< HEAD
- CBZ remains read-only. CBX editing rewrites only `manifest.json`; page images, `index.json`, `comic_id`, `page_count`, and reading progress are preserved.
- The default configuration does not enable writes. Set `COMICBOX_LIBRARY_WRITE_ROOT` to a separate writable bind mount of the same library. The API verifies that the read and write paths resolve to the same underlying file before editing. The container process (UID 10001) also needs host-level write permission on the target directory.
- Successful edits create durable backups under the database directory at `cbx-backups/`; failed verification triggers rollback.
=======
- No archive mutation, upload, rename, or delete endpoints are implemented.
>>>>>>> d728d7ae38818ed77d764ef68b321e71a3183345
- Keep port 8780 restricted to the trusted home LAN using the router/firewall.
- Do not expose this service directly to the internet.
- User accounts, authorization, write grants, audit logs, reading-progress sync,
  and the browser UI are later phases; this alpha does not claim to implement them.
<<<<<<< HEAD


## Web Alpha 1.5 — Requirements 26–28

See `WEB-ALPHA1-REQUIREMENTS-26-28.md` for desktop scroll-step control, dedicated folder covers, and CBX metadata-aware numeric sorting.
=======
>>>>>>> d728d7ae38818ed77d764ef68b321e71a3183345
