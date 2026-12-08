# Local setup

These instructions describe development, not a production deployment. You need Docker Desktop with Compose, a Supabase project with Auth enabled, and browser access to provider accounts. The first image build can take substantial time and disk space because document-processing dependencies are large. The frontend Dockerfile currently uses Node 20; some tooling reports newer Node engine requirements. If installation fails, use a compatible newer Node version and review the frontend toolchain.

## 1. Create environment files

From the repository root in PowerShell:

```powershell
Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.example frontend/.env.local
```

In `backend/.env`, set the following values for the project you control:

```dotenv
AUTH_ENABLED=true
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-publishable-or-anon-key
BYOK_ENCRYPTION_KEY=your-generated-base64url-key
EMBEDDING_PROVIDER=gemini
EMBEDDING_MODEL=gemini-embedding-2
EMBEDDING_DIM=768
QDRANT_COLLECTION=mindmesh_gemini_v1
```

Generate a unique 32-byte encryption key using Python, then copy its output into `BYOK_ENCRYPTION_KEY` privately:

```powershell
python -c "import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Keep the encryption key stable across restarts and backed up in a secret manager. Losing or changing it without a migration makes previously saved provider keys unreadable. Never commit `.env`, provider keys, service-role credentials or the encryption key.

In `frontend/.env.local`, set `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` for the **same** Supabase project, and set `NEXT_PUBLIC_API_URL=http://localhost:8000`. Only the publishable/anon key belongs in a browser-exposed setting. The service-role key, database password and BYOK encryption key must remain server-side.

Local Docker Compose explicitly enables authenticated mode, mounts the backend code and data, and runs Qdrant. A user's local data is stored under a user-specific directory in `backend/data`; that directory is not part of Git. Email confirmation and sign-in behavior depend on the Supabase Auth settings for your project.

## 2. Prepare the database when using cloud features

Cloud execution requires the SQL migrations, database access and additional service configuration. Review the SQL files in `supabase/migrations` before applying them. For a database you control, the migration helper reads `SUPABASE_DB_URL` from the environment or `backend/.env`:

```powershell
cd backend
python -m pip install "psycopg[binary]>=3.2,<4"
python scripts/apply_supabase_migrations.py
cd ..
```

The helper applies files in order and records applied filenames. Back up and review the target database first; running it changes that database. A database URL contains a **database password**, not the Supabase service-role key. Some direct Supabase endpoints require IPv6 connectivity. Authenticated local processing uses local files for workspace data and does not require the cloud job tables, though other features such as contact storage can require their own configuration.

## 3. Start local services

```powershell
docker compose up --build
```

Open `http://localhost:3000`, create or sign in to an account, and visit **Plans → AI providers**. Follow the [BYOK guide](BYOK_USER_GUIDE.md). The API is available at `http://localhost:8000`; its interactive documentation is at `http://localhost:8000/docs` in development. Stop the foreground services with Ctrl+C. Docker volumes and `backend/data` retain data unless explicitly removed.

## 4. Verify

From `backend/`, with its Python dependencies installed:

```powershell
python -m pytest tests/test_pricing_byok.py tests/test_byok_only.py tests/test_api_contract.py -q
```

From `frontend/`, with Node dependencies installed:

```powershell
npm ci
npm run build
```

These checks do not verify live provider credentials, real billing or multi-user cloud isolation. See [operations](ARCHITECTURE_AND_OPERATIONS.md) and [status](BYOK_IMPLEMENTATION_STATUS.md).

## Troubleshooting

- **Sign-in unavailable:** check that frontend and backend use the same Supabase URL and publishable/anon key, and that the project is reachable.
- **Secure key storage unavailable:** set a valid base64url-encoded 32-byte `BYOK_ENCRYPTION_KEY` on the backend, then restart it.
- **Feature requires setup:** connect the required provider key and select **Use my key** for the corresponding capability. Connecting a key alone does not activate routing.
- **Embedding index incompatible:** verify the Gemini provider, model, dimension and collection. Changing an index model requires a safe re-index; do not point an existing collection at a different vector space.
- **Provider rejects a request:** check the provider's account, key permissions, model access, rate limits and billing. MindMesh does not substitute a platform AI key.
