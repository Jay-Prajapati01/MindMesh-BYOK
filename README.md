# MindMesh with BYOK

MindMesh is a personal knowledge workspace for saving YouTube videos, Instagram content, PDFs, documents, audio and web pages, then searching and asking questions about them. The web app can also be installed as a PWA.

Users create an account and connect their own AI provider keys. MindMesh stores encrypted keys on the backend and uses the configured user key for supported AI calls. Users pay their AI providers separately. MindMesh hosts the application and its supporting infrastructure.

> **Development status:** This project is not ready for public production or paid subscriptions. Pro checkout and subscription renewal/cancellation are not implemented. Read [implementation status](docs/BYOK_IMPLEMENTATION_STATUS.md) before deploying or promising features.

## Documentation

- [Local setup and configuration](docs/SETUP.md)
- [User guide: connect AI keys](docs/BYOK_USER_GUIDE.md)
- [Pricing, allowances and billing](docs/PRICING_AND_BILLING.md)
- [Architecture and operations](docs/ARCHITECTURE_AND_OPERATIONS.md)
- [Current implementation status and remaining work](docs/BYOK_IMPLEMENTATION_STATUS.md)
- [Pricing and BYOK implementation plan](docs/PRICING_BYOK_IMPLEMENTATION_PLAN.md)

## Repository layout

| Path | Purpose |
| --- | --- |
| `frontend/` | Next.js web app, installable PWA and provider settings |
| `backend/` | FastAPI service, AI adapters, processing pipelines and tests |
| `supabase/` | Database migrations and contact schema |
| `workers/` | Background worker integrations |
| `scripts/` | Migration, maintenance and QA helpers |
| `docker-compose.yml` | Local development services |

## Install the PWA

On localhost or an HTTPS deployment, use the browser's install prompt or menu. On iPhone and iPad, use **Share → Add to Home Screen**. Sign-in, saved content and AI features need internet access. When navigation fails offline, the app shows a reconnect screen; its service worker does not cache private pages or API responses.

## License

See [LICENSE](LICENSE).
