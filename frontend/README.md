# RideFlow Frontend (React + Vite + Tailwind CSS + Leaflet)

Real-time ride-hailing frontend structured with modular `api/`, `context/`, `components/`, `pages/`, `utils/`, and `test/` folders.

## Project Structure

```text
src/
├── api/                 # client.js, auth.js, drivers.js, rides.js
├── context/             # AuthContext.jsx (sessionStorage for two-tab Rider + Driver demos)
├── components/
│   ├── common/          # Navbar, Footer, ErrorMessage, LoadingSpinner, ProtectedRoute
│   ├── map/             # RideMap (Leaflet OpenStreetMap), EventLog
│   ├── rider/           # FareBookingCard, RideStatusCard
│   └── driver/          # DriverStatusCard, DriverOffersCard, ActiveDriveCard
├── pages/               # Home, Login, Registration, RiderDashboard, DriverDashboard, RideHistory, UserProfile
├── utils/               # geo.js, ws.js, rideSim.js
└── test/                # setup.js, geo.test.js, components.test.jsx
```

## Run Locally

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in two browser tabs:
1. **Tab 1 (Rider):** Click **Quick Demo: Rider** → click Pickup & Drop on the map (or **Demo Route**) → **Book Ride**.
2. **Tab 2 (Driver):** Click **Quick Demo: Driver** → **Go Online** → click **Accept & Simulate Ride** on the incoming live offer and watch the car move smoothly on both tabs.

## Scripts

- `npm run dev` — Start Vite dev server (proxies `/api` and `/ws` to `http://127.0.0.1:8000`)
- `npm run build` — Production bundle build
- `npm test` — Run Vitest unit & component tests
