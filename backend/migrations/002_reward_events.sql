CREATE TABLE IF NOT EXISTS public.player_reward_events (
  event_id UUID PRIMARY KEY,
  account_id TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS player_reward_events_account_created_idx
  ON public.player_reward_events (account_id, created_at DESC);
