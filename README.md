# MindMesh with BYOK

This is the web and backend code copied from the existing MindMesh project, with BYOK changes in progress.

- `frontend/`: web app
- `backend/`: API, processing services and tests
- `supabase/`: database migrations and account-related schema
- `workers/` and `scripts/`: background processing and maintenance
- `docker-compose.yml`: local service configuration
- `docs/BYOK_IMPLEMENTATION_STATUS.md`: current implementation and outstanding work

Copy example environment files to your local environment and configure authentication, secure key storage and hosted services before running. AI providers, payments and deployment are not yet production-ready. Do not reuse an existing vector index with a different embedding model.

## Install the PWA

Run the web app on localhost for development, or serve it over HTTPS in production. On supported browsers, use the Install prompt or browser menu; on iPhone/iPad, use Share → Add to Home Screen. The app needs an internet connection for sign-in, stored content, and AI features. If offline, it shows a reconnect screen. Private pages and API responses are not stored in the service-worker cache.
