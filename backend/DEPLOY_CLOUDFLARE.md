# Prakalp backend on Cloudflare Containers

This folder deploys the FastAPI backend as a Cloudflare Container, with a small Worker (`src/index.ts`) routing requests to the container. The database is Supabase Postgres (set via secrets).

## Prereqs
- Cloudflare account with Containers enabled
- Docker running locally (Wrangler builds/pushes the image)
- Supabase `DATABASE_URL` (Session Pooler, `?sslmode=require`)

## Setup
```bash
cd backend
bun install
bunx wrangler login
```

## Secrets (required)
```bash
bunx wrangler secret put DATABASE_URL
bunx wrangler secret put JWT_SECRET
```

## Vars (non-secret) — edit `wrangler.jsonc` or set via dashboard
- `APP_ENV` = `production`
- `CORS_ORIGINS` = `https://<your-vercel-domain>` (comma-separated)
- `JWT_ALGORITHM` = `HS256`
- `JWT_EXPIRE_MINUTES` = `1440`
- `AUTO_INIT_DB` = `false`
- `AUTO_SEED_DEMO` = `false`

To set vars in `wrangler.jsonc`, add a `"vars"` block (do NOT put secrets there):
```jsonc
"vars": {
  "APP_ENV": "production",
  "CORS_ORIGINS": "https://your-app.vercel.app",
  "JWT_ALGORITHM": "HS256",
  "JWT_EXPIRE_MINUTES": "1440",
  "AUTO_INIT_DB": "false",
  "AUTO_SEED_DEMO": "false"
}
```

## Deploy
```bash
bun run deploy
```
The container runs `alembic upgrade head && uvicorn ...` on boot (see `Dockerfile`), so migrations apply automatically against Supabase.

## Verify
```bash
curl https://prakalp-backend.<your-subdomain>.workers.dev/health
```

## Notes
- Container listens on port 8000 (see `src/index.ts` `defaultPort`).
- `uploads/` is ephemeral container disk; move to R2/Supabase Storage for durable file uploads.
- Do not enable `AUTO_SEED_DEMO` in production (`config.py` rejects it when `APP_ENV=production`).
