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

## Quick Start (Day 1)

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
