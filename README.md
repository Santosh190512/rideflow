# RideFlow

A real-time ride-hailing platform built with **FastAPI**, **PostgreSQL**, **Redis (GEO + Pub/Sub + Sorted Sets)**, **WebSockets**, and **React + Leaflet**.

See [CLASS_DIAGRAM.md](./CLASS_DIAGRAM.md) for the full LLD class diagrams, state machine, and concurrency sequence diagram.

---

## Architecture Overview

```mermaid
flowchart LR
    Rider["Rider Tab (React + Leaflet)"] <-->|REST + WS /ws/rides/:id| API["FastAPI + Uvicorn (ASGI)"]
    Driver["Driver Tab (React + Leaflet)"] <-->|REST + WS /ws/drivers/:id| API
    API <-->|SQLAlchemy Async + FOR UPDATE| PG[("PostgreSQL (Neon)")]
    API <-->|GEO + Heartbeat TTL + Pub/Sub + Rate Limit ZSET| Redis[("Redis (Upstash)")]
```

---

## Key Engineering Highlights

- **JWT Auth & RBAC**: `bcrypt` password hashing, signed JWT Bearer tokens, and strict `RIDER` vs `DRIVER` role enforcement.
- **Redis Geospatial Matching & Stale Cleanup**: Stores live drivers via `GEOADD drivers:online`, tracks liveness with 30s `driver:alive:{id}` heartbeat TTLs, queries nearest drivers via `GEOSEARCH ... WITHDIST ASC`, prunes expired entries, and gracefully falls back to PostgreSQL + Haversine if Redis is unreachable.
- **LLD Fare Engine (Strategy + Factory)**: `StandardFareStrategy` and `PeakSurgeFareStrategy` with `MINI` (1.0x), `SEDAN` (1.3x), and `SUV` (1.6x) multipliers + Haversine distance and ETA calculation.
- **Strict Ride State Machine**: Only permits valid transitions (`REQUESTED → ACCEPTED → ARRIVED → IN_PROGRESS → COMPLETED`, plus `CANCELLED` before trip start).
- **Atomic Concurrency & Idempotency**:
  - `POST /api/v1/rides/` enforces `Idempotency-Key` replay protection (`X-Idempotent-Replay: true`).
  - `POST /api/v1/rides/{id}/accept` uses PostgreSQL `SELECT ... FOR UPDATE` pessimistic locking (deadlock-free lock order: `DriverProfile` → `Ride`) + version check so exactly **1 driver wins (200)** and concurrent callers receive **409 Conflict**.
- **Real-Time WebSockets + Redis Pub/Sub**: Live `ride_offer`, `ride_status_updated`, and `driver_location` streams backed by Redis Pub/Sub (`ws:*`) for horizontal scaling, with local fallback and dead-socket pruning.
- **Sliding-Window Rate Limiter & Security Headers**: Redis ZSET sliding-window rate limiter (`429 Too Many Requests` + `Retry-After`) with in-memory fallback on auth and booking routes, plus defensive HTTP security headers middleware.
- **Interactive 2-Tab Demo UI**: React + Leaflet OpenStreetMap app with per-tab `sessionStorage` auth and a 1-click **Accept & Simulate Ride** driver demo.

---

## Project Structure

```text
Rideflow/
├── .github/workflows/ci.yml  # GitHub Actions CI (Pytest + Vitest + Vite build)
├── CLASS_DIAGRAM.md          # Mermaid LLD class, state, and sequence diagrams
├── docker-compose.yml        # Local PostgreSQL 16 + Redis 7
├── render.yaml               # Render free-tier FastAPI deployment blueprint
├── backend/
│   ├── alembic/              # Async database migrations
│   ├── app/
│   │   ├── auth/             # JWT auth, bcrypt hashing, RBAC
│   │   ├── common/           # Config, async DB, Redis, rate limiter, security middleware, health
│   │   ├── drivers/          # DriverProfile, status toggle, Redis GEO matching
│   │   ├── rides/            # Ride model, fare strategy, state machine, atomic accept service
│   │   └── ws/               # WebSocket hub, Redis Pub/Sub manager, event publishers
│   ├── tests/                # 35 automated Pytest tests (unit, concurrency, WS, security)
│   ├── .env.example          # Local dev environment template
│   └── .env.prod.example     # Production environment template (Neon + Upstash + Render)
└── frontend/
    ├── src/                  # React + Leaflet Rider & Driver views
    └── vercel.json           # Vercel SPA rewrite + security header config
```

---

## API & WebSocket Endpoints

| Group | Method & Path | Description |
| :--- | :--- | :--- |
| Health | `GET /api/v1/health/` | Checks PostgreSQL and Redis connectivity (`200` / `503`) |
| Auth | `POST /api/v1/auth/register` | Register a `RIDER` or `DRIVER` (rate-limited) |
| Auth | `POST /api/v1/auth/login` | Login and receive a JWT access token (rate-limited) |
| Auth | `GET /api/v1/auth/me` | Return authenticated user profile |
| Drivers | `GET /api/v1/drivers/me` | Driver profile summary (`DRIVER` only) |
| Drivers | `PATCH /api/v1/drivers/status` | Toggle `ONLINE` / `OFFLINE` and sync Redis GEO |
| Drivers | `POST /api/v1/drivers/location` | Update GPS coordinates + 30s heartbeat + live rider push |
| Drivers | `GET /api/v1/drivers/nearby` | Nearest online drivers sorted by distance (`GEOSEARCH ASC`) |
| Rides | `POST /api/v1/rides/estimate` | Calculate Haversine distance, ETA, and Strategy/Factory fare |
| Rides | `POST /api/v1/rides/` | Book a ride with `Idempotency-Key` protection (rate-limited) |
| Rides | `GET /api/v1/rides/my`, `/available`, `/{id}` | List user rides, open rides, or ride details |
| Rides | `POST /api/v1/rides/{id}/accept` | Atomic driver claim (`FOR UPDATE`, returns `409` on race loss) |
| Rides | `POST /api/v1/rides/{id}/arrive`, `/start`, `/complete`, `/cancel` | Strict state machine lifecycle transitions |
| WebSocket | `WS /ws/drivers/{driver_id}?token=...` | Live `ride_offer` and status alerts for drivers |
| WebSocket | `WS /ws/rides/{ride_id}?token=...` | Instant `ride_status_updated` and `driver_location` stream |

---

## Local Development Setup

### 1. Start PostgreSQL and Redis
```bash
docker compose up -d
```

### 2. Run the FastAPI Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```
Swagger UI is available at `http://127.0.0.1:8000/docs`.

### 3. Run the React + Leaflet Frontend
```bash
cd frontend
npm install
npm run dev
```

### 4. Two-Tab Real-Time Demo
Open `http://localhost:5173` in **2 browser tabs**:
1. **Tab 1 (Rider)**: Click **Quick Demo Rider** → click **Demo Route** (or click Pickup & Drop on map) → preview fare → click **Book Ride**.
2. **Tab 2 (Driver)**: Click **Quick Demo Driver** → click **Go Online** → watch the live ride offer appear → click **Accept & Simulate Ride** and watch the car move smoothly in real time on both maps!

---

## Running Tests

```bash
# Backend (35 tests: Auth RBAC, Redis GEO, Fare/State Machine, Idempotency, 2 & 5-Driver Concurrency, WebSockets, Rate Limit & Security)
cd backend
pytest -v

# Frontend (Vitest unit tests + production build check)
cd frontend
npm test
npm run build
```

---

## Free Cloud Deployment Guide (Neon + Upstash + Render + Vercel)

1. **Neon PostgreSQL (Free Tier)**:
   - Create a project on [Neon](https://neon.tech) and copy the connection string (`postgresql://...?sslmode=require`).
   - RideFlow automatically normalizes `postgresql://` + `sslmode=require` for `asyncpg`.
2. **Upstash Redis (Free Tier)**:
   - Create a database on [Upstash](https://upstash.com) and copy the TLS Redis URL (`rediss://default:...@...upstash.io:6379`).
3. **Render (FastAPI + Uvicorn)**:
   - Connect your GitHub repo on [Render](https://render.com) (uses `render.yaml` automatically, or create a Web Service with Root Directory `backend`):
     - **Build Command**: `pip install -r requirements.txt`
     - **Start Command**: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
     - **Env Vars** (see `backend/.env.prod.example`): `ENVIRONMENT=production`, `DEBUG=false`, `DATABASE_URL`, `REDIS_URL`, `JWT_SECRET_KEY`, `CORS_ORIGINS=https://your-app.vercel.app`.
4. **Vercel (React Frontend)**:
   - Import the repo on [Vercel](https://vercel.com) with **Root Directory** set to `frontend`.
   - Set environment variables:
     - `VITE_API_URL=https://your-render-service.onrender.com`
     - `VITE_WS_URL=wss://your-render-service.onrender.com`
   - Deploy and open the live Vercel URL in 2 tabs to verify the full end-to-end real-time ride flow!
