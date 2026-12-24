# BD BUS API

Node.js API deployed separately from the static game site.

## Routes

- `GET /healthz`: checks API and PostgreSQL connectivity; no private data returned.
- `GET /v1/player/me`: requires a verified Google ID token; returns only the caller's level and earnings.
- `POST /v1/player/progress`: requires Google identity plus a short-lived HMAC-signed reward event. The signing secret must remain on a trusted game server and must never be shipped to the browser.

## Security boundaries

- Browser clients never receive DATABASE_URL or GAME_EVENT_SECRET.
- Google ID tokens are verified against the configured OAuth client ID.
- The account ID always comes from the verified Google token, never request JSON.
- Reward tokens are limited to 120 seconds, 5,000 earnings per event and one level per event.
- Reward event UUIDs are stored with a unique constraint to prevent replay.
- SQL is parameterized and writes are transactional.
- CORS is restricted to ALLOWED_ORIGINS.
- Only player progression and reward-event audit records are stored. No map assets, world state, replays, positions or device settings.

## Environment variables

- `DATABASE_URL`: Neon connection string for the restricted `bdbus_api` role.
- `GOOGLE_CLIENT_ID`: Google OAuth Web client ID. Until configured, authenticated player routes return 503.
- `GAME_EVENT_SECRET`: random high-entropy secret shared only with a trusted game-event issuer.
- `ALLOWED_ORIGINS`: comma-separated allowed browser origins.

## Reward-token format

The trusted game server signs the base64url-encoded JSON payload using HMAC-SHA256 and GAME_EVENT_SECRET. Payload fields:

```json
{
  "sub": "verified-google-subject",
  "eventId": "unique-uuid",
  "earningsDelta": 250,
  "levelDelta": 1,
  "iat": 1798110000,
  "exp": 1798110060
}
```

The client must not be allowed to mint these tokens. This API does not yet include a server-side gameplay/reward issuer; until that is implemented, player progression writes remain unavailable to ordinary clients.

## Local run

```sh
npm install
DATABASE_URL=... GOOGLE_CLIENT_ID=... GAME_EVENT_SECRET=... ALLOWED_ORIGINS=https://bd-bus-7h2d.onrender.com npm start
```
