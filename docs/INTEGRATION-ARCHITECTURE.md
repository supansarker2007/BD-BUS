# BD BUS integration architecture

## Connected tools and responsibilities

- **GitHub**: source of truth for code, data manifests, migrations and version history.
- **Render static site**: serves the current browser prototype. It has no trusted server-side API in the current configuration.
- **Neon**: separate PostgreSQL project for BD BUS player progression only.
- **Figma**: editable landscape gameplay HUD and settings-menu design.
- **Replit**: no editable Replit App was found in the connected account during the 2026-12-24 check. Do not assume it is part of the pipeline until an app is created/connected.

## Neon player data

Project: `BD-BUS-Player-Data`
Project ID: `wild-butterfly-49941224`
Region: `aws-ap-southeast-1`
Database: `bdbus`
Default branch: `production`
Branch ID: `br-plain-hall-bi9vpdda`
Table: `public.player_progress`

Persist only:
- account_id (primary key)
- level
- earnings
- updated_at

Do not persist full gameplay state, map chunks, large assets, replays, live player positions, graphics settings, audio settings or other device preferences.

The table was created and verified using a read-only table listing after creation. No player-facing API is implemented yet.

## Required next backend step

The current Render deployment is a **static site**. Browser code must not connect directly to PostgreSQL or contain a database password.

Add a small trusted API service (Render web service or equivalent) that:
- verifies Google/Neon Auth identity tokens server-side;
- accepts only the authenticated account's level/earnings updates;
- validates level and non-negative earnings;
- uses parameterized SQL and least-privilege database credentials;
- exposes read/update endpoints;
- never accepts arbitrary account_id from an unauthenticated client;
- keeps secrets in server environment variables, never in GitHub or browser JS.

Then configure the game client to call that API. Add Google OAuth only after the OAuth client credentials and approved origins are configured.

## Figma

Editable file: https://www.figma.com/design/c2iNTeRl7lvuoMorXRG3Hb
Screens:
- 01 — Gameplay HUD (Landscape)
- 02 — Settings Menu (Landscape)

The Figma mockups are editable design references, not implemented game UI. The HUD screen uses a generic illustrative road and placeholder traffic shapes; it is not a verified real-world route rendering.

## Deployment caution

GitHub commits auto-trigger the existing Render static-site deployment. Documentation, schema and SQL files do not change the live game unless the runtime code or served assets are modified.
