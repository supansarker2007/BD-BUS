-- BD BUS player progression only.
-- Do not store map chunks, assets, replays, live positions, graphics/audio settings,
-- or full gameplay state in this database.

CREATE TABLE IF NOT EXISTS public.player_progress (
  account_id TEXT PRIMARY KEY,
  level INTEGER NOT NULL DEFAULT 1 CHECK (level >= 1),
  earnings BIGINT NOT NULL DEFAULT 0 CHECK (earnings >= 0),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
