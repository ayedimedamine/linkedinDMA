# LinkedIn Data Management API (Stateless)

A stateless FastAPI service that performs LinkedIn OAuth and fetches all profile domains in one shot. No tokens or data are stored server-side; everything is returned to the client.

## Author

- Maintainer: [ayedimedamine](https://github.com/ayedimedamine)

## Features

- OAuth 2.0 redirect flow (token returned via URL query params)
- Single data endpoint `/api/data/collect` fetching 6 domains in parallel: bio, skills, certifications, education, occupations, media
- Fully stateless (no database, no token storage)
- CORS enabled for common dev origins (localhost/127.0.0.1 ports 3000/5500/8080)

## Endpoints

- `GET /` – service info
- `GET /healthz` – health check
- `GET /api/auth/linkedin/login` – start OAuth (returns `auth_url`)
- `GET /api/auth/linkedin/callback` – exchanges code, redirects to frontend with token in URL
- `POST /api/data/collect` – fetch all LinkedIn domains (requires `user_id`, `access_token` query params)

## Quick Start (Docker)

```bash
cd linkedin-service
docker-compose up --build
# API at http://localhost:8000
# Swagger at http://localhost:8000/docs
```

## Environment Variables

- `FRONTEND_URL` – frontend base URL for redirect (default: `http://localhost:5500`)
- LinkedIn OAuth secrets are expected in your existing config (client id/secret, redirect URI aligned with `/api/auth/linkedin/callback`).

## OAuth Flow (client-side)

1. Call `/api/auth/linkedin/login?user_id=YOUR_ID` -> redirect to LinkedIn
2. After consent, LinkedIn redirects to backend callback -> backend exchanges code
3. Backend redirects browser to `FRONTEND_URL` with `user_id`, `access_token`, `expires_in` in the URL
4. Frontend JS reads query params, stores token (e.g., localStorage), and cleans the URL
5. Use the token to call `/api/data/collect`

## Testing Manually

- Auth URL: `GET /api/auth/linkedin/login?user_id=test-user`
- Data: `POST /api/data/collect?user_id=test-user&access_token=YOUR_TOKEN`

## Frontend Example

See `example_frontend.html` for a minimal client that performs login, captures token, and fetches data.

## License

MIT License. See `LICENSE`.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Small, focused PRs with clear testing notes are welcome.
