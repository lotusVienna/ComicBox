# ComicBox Server (alpha.1)

A read-only API for browsing existing ComicBox CBZ and CBX archives.

## API

- `GET /api/health`
- `GET /api/library?q=keyword`
- `GET /api/comics/{id}`
- `GET /api/comics/{id}/pages/{page_number}`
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
- No archive mutation, upload, rename, or delete endpoints are implemented.
- Keep port 8780 restricted to the trusted home LAN using the router/firewall.
- Do not expose this service directly to the internet.
- User accounts, authorization, write grants, audit logs, reading-progress sync,
  and the browser UI are later phases; this alpha does not claim to implement them.


## Web Alpha 1.5 — Requirements 26–28

See `WEB-ALPHA1-REQUIREMENTS-26-28.md` for desktop scroll-step control, dedicated folder covers, and CBX metadata-aware numeric sorting.
