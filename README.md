# RideFlow

Real-time ride-hailing platform built with **FastAPI**, **PostgreSQL**, **Redis**, **WebSockets**, and **React + Leaflet**.

## Project Structure

```text
Rideflow/
├── docker-compose.yml        # PostgreSQL 16 + Redis 7
├── backend/
│   ├── alembic/              # Database migrations
│   ├── app/
│   │   ├── auth/             # JWT auth, bcrypt hashing, RBAC (RIDER vs DRIVER)
│   │   ├── common/           # Config, async DB engine, Redis client, /api/v1/health/
│   │   ├── drivers/          # DriverProfile model + Day 2 geo tracking
│   │   ├── rides/            # Ride model + composite B-Tree indexes + Day 3 booking
│   │   └── ws/               # Day 4 WebSocket Hub + Redis Pub/Sub
│   └── tests/                # Pytest async test suite
└── frontend/                 # Day 4 React + Leaflet live map UI
```

## Progress & Implemented Endpoints

- **Day 1 — Foundation, Auth (JWT + RBAC) & DB Schema**
  - `GET /api/v1/health/` — PostgreSQL + Redis health check
  - `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`
  - `GET /api/v1/drivers/me`, `GET /api/v1/rides/my`
- **Day 2 — Driver Tracking & Redis Geospatial Matching**
  - `PATCH /api/v1/drivers/status` — Toggle driver `ONLINE` / `OFFLINE` (syncs Redis GEO + heartbeat)
  - `POST /api/v1/drivers/location` — Update GPS coordinates (`GEOADD drivers:online lng lat driver_id` + `driver:alive:{id}` 30s TTL)
  - `GET /api/v1/drivers/nearby?lat=...&lng=...&radius_km=5` — `GEOSEARCH ... WITHDIST ASC`, stale driver cleanup, and PostgreSQL + Haversine graceful fallback

## Quick Start

1. Start PostgreSQL and Redis:
   ```bash
   docker compose up -d
   ```

2. Create a virtual environment and install backend dependencies:
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```

3. Run database migrations:
   ```bash
   alembic upgrade head
   ```

4. Start the FastAPI server:
   ```bash
   uvicorn app.main:app --reload
   ```
   Open Swagger UI at `http://127.0.0.1:8000/docs`.

5. Run automated tests:
   ```bash
   pytest -v
   ```
