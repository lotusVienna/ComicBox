# GTB 2.0 / CB Server implementation status

## Implemented in this development milestone

- CB Server administrator bootstrap: a random one-time temporary password is created only when the admin record does not exist and printed to container stdout once.
- Password hashes use PBKDF2-HMAC-SHA256 with a random salt and 310,000 iterations.
- Admin sessions use random opaque tokens, SHA-256 token hashes in SQLite, 12-hour expiry, and HttpOnly/SameSite=Strict cookies.
- Admin API routes under `/api/admin/` are protected, except the dedicated authentication endpoints.
- Password change requires the current password and a new password of at least 12 characters; all sessions are revoked after change.
- GTB credential storage uses AES-256-GCM, a fresh 96-bit nonce per encryption, fixed AAD `comicbox-gtb-token-v1`, and a persistent 32-byte key at `/data/security/gtb-token.key` with mode 0600.
- GTB connection test/save/disconnect API foundations have been added. Credentials are only persisted after a successful authenticated `/api/service/health` check.
- Existing environment-based GTB settings remain as a migration fallback until web pairing is completed.

## Not yet complete

- GTB itself does not yet expose the new `/api/service/health` endpoint or the redesigned first-run password/token UI.
- The CB Server admin UI has not yet been wired to the new authentication and pairing endpoints.
- Cookie login is currently designed for same-origin access. TLS deployments should use HTTPS; the cookie Secure flag follows the incoming request scheme.
- Initial password display is currently a one-time application startup log, not yet integrated into a deployment-success script.
- A full migration/rollback procedure, key backup workflow, and automated integration tests are still required.
- Do not deploy this milestone over the production container yet.

## Data safety

Back up `/data/comicbox-server.sqlite3` together with `/data/security/gtb-token.key`. Losing the key makes the stored GTB token unrecoverable and requires re-pairing. Never copy the key into a public repository or image.
