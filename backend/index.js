import express from "express";
import helmet from "helmet";
import cors from "cors";
import rateLimit from "express-rate-limit";
import pg from "pg";
import { OAuth2Client } from "google-auth-library";
import { createHmac, timingSafeEqual } from "node:crypto";

const { Pool } = pg;
const app = express();
const port = Number(process.env.PORT || 10000);
const allowedOrigins = (process.env.ALLOWED_ORIGINS || "")
  .split(",").map((s) => s.trim()).filter(Boolean);
const googleClientId = process.env.GOOGLE_CLIENT_ID || "";
const eventSecret = process.env.GAME_EVENT_SECRET || "";
const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: 5,
  idleTimeoutMillis: 10000,
  connectionTimeoutMillis: 8000,
  ssl: process.env.DATABASE_URL ? { rejectUnauthorized: true } : undefined
});
const googleClient = new OAuth2Client(googleClientId);

app.disable("x-powered-by");
app.use(helmet());
app.use(cors({
  origin(origin, callback) {
    if (!origin || allowedOrigins.includes(origin)) return callback(null, true);
    return callback(new Error("Origin not allowed"));
  },
  methods: ["GET", "POST", "OPTIONS"],
  allowedHeaders: ["Content-Type", "Authorization"]
}));
app.use(express.json({ limit: "12kb", strict: true }));
app.use(rateLimit({ windowMs: 60_000, limit: 90, standardHeaders: "draft-7", legacyHeaders: false }));

app.get("/healthz", async (_req, res) => {
  try {
    await pool.query("SELECT 1");
    res.status(200).json({ status: "ok", database: "connected" });
  } catch {
    res.status(503).json({ status: "degraded", database: "unavailable" });
  }
});

async function requireGoogleUser(req, res, next) {
  if (!googleClientId || googleClientId === "PENDING_CONFIG") {
    return res.status(503).json({ error: "Google sign-in is not configured yet." });
  }
  const header = req.headers.authorization || "";
  const match = header.match(/^Bearer\s+(.+)$/i);
  if (!match) return res.status(401).json({ error: "A Google ID token is required." });
  try {
    const ticket = await googleClient.verifyIdToken({ idToken: match[1], audience: googleClientId });
    const payload = ticket.getPayload();
    if (!payload?.sub || !payload.email_verified) {
      return res.status(401).json({ error: "Google account verification failed." });
    }
    req.player = { accountId: payload.sub };
    return next();
  } catch {
    return res.status(401).json({ error: "Invalid or expired Google ID token." });
  }
}

app.get("/v1/player/me", requireGoogleUser, async (req, res) => {
  try {
    const result = await pool.query(
      "SELECT level, earnings, updated_at FROM public.player_progress WHERE account_id = $1",
      [req.player.accountId]
    );
    const row = result.rows[0] || { level: 1, earnings: "0", updated_at: null };
    return res.json({ player: { level: row.level, earnings: row.earnings, updatedAt: row.updated_at } });
  } catch {
    return res.status(503).json({ error: "Player data is temporarily unavailable." });
  }
});

function verifyRewardToken(token) {
  if (!eventSecret || !token || typeof token !== "string" || token.length > 2048) return null;
  const parts = token.split(".");
  if (parts.length !== 2) return null;
  const [encoded, supplied] = parts;
  const expected = createHmac("sha256", eventSecret).update(encoded).digest("base64url");
  const a = Buffer.from(supplied);
  const b = Buffer.from(expected);
  if (a.length !== b.length || !timingSafeEqual(a, b)) return null;
  try {
    const payload = JSON.parse(Buffer.from(encoded, "base64url").toString("utf8"));
    const now = Math.floor(Date.now() / 1000);
    if (!payload.sub || !payload.eventId || !Number.isInteger(payload.iat) ||
        !Number.isInteger(payload.exp) || payload.iat > now + 10 ||
        payload.exp < now || payload.exp - payload.iat > 120 ||
        !Number.isInteger(payload.earningsDelta) || payload.earningsDelta < 0 ||
        payload.earningsDelta > 5000 ||
        !Number.isInteger(payload.levelDelta) || payload.levelDelta < 0 ||
        payload.levelDelta > 1) return null;
    return payload;
  } catch {
    return null;
  }
}

app.post("/v1/player/progress", requireGoogleUser, async (req, res) => {
  const reward = verifyRewardToken(req.body?.eventToken);
  if (!reward || reward.sub !== req.player.accountId) {
    return res.status(401).json({ error: "A valid server-signed game reward is required." });
  }
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    const event = await client.query(
      "INSERT INTO public.player_reward_events (event_id, account_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
      [reward.eventId, req.player.accountId]
    );
    if (event.rowCount !== 1) {
      await client.query("ROLLBACK");
      return res.status(409).json({ error: "This reward event has already been used." });
    }
    const updated = await client.query(
      `INSERT INTO public.player_progress (account_id, level, earnings, updated_at)
       VALUES ($1, 1 + $2, $3, NOW())
       ON CONFLICT (account_id) DO UPDATE SET
         level = public.player_progress.level + EXCLUDED.level - 1,
         earnings = public.player_progress.earnings + EXCLUDED.earnings,
         updated_at = NOW()
       RETURNING level, earnings, updated_at`,
      [req.player.accountId, reward.levelDelta, reward.earningsDelta]
    );
    await client.query("COMMIT");
    const row = updated.rows[0];
    return res.json({ player: { level: row.level, earnings: row.earnings, updatedAt: row.updated_at } });
  } catch {
    await client.query("ROLLBACK").catch(() => {});
    return res.status(503).json({ error: "Progress could not be saved." });
  } finally {
    client.release();
  }
});

app.use((err, _req, res, _next) => {
  if (err?.message === "Origin not allowed") return res.status(403).json({ error: "Origin not allowed." });
  return res.status(400).json({ error: "Invalid request." });
});

const server = app.listen(port, "0.0.0.0", () => {
  console.log(`BD BUS API listening on ${port}`);
});
async function shutdown() {
  server.close(async () => {
    await pool.end();
    process.exit(0);
  });
}
process.on("SIGTERM", shutdown);
process.on("SIGINT", shutdown);
