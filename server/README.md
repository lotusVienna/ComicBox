# ComicBox Server (alpha.1)

A read-only API for browsing existing ComicBox CBZ and CBX archives.

## API

- `GET /api/health`
- `GET /api/library?q=keyword`
- `GET /api/comics/{comic_id}`
- `GET /api/comics/{comic_id}/pages/{page_number}`
- Interactive API docs: `/docs`

## Local development

```bash
cd server
python -m pip install -r requirements.txt
COMICBOX_LIBRARY_ROOT=/path/to/Comics uvicorn app.main:app --host 127.0.0.1 --port 8780
```

## Security boundary in alpha.1

- The library mount in the supplied Compose file is read-only.
- No archive mutation, upload, rename, or delete endpoints are implemented.
- Keep port 8780 restricted to the trusted home LAN using the router/firewall.
- Do not expose this service directly to the internet.
- User accounts, authorization, write grants, audit logs, reading-progress sync,
  and the browser UI are later phases; this alpha does not claim to implement them.
