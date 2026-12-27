/** Rider workspace: search or click map for pickup/drop, preview fare, book, and track live car. */

import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Clock } from "lucide-react";
import { wsUrls } from "../api/client";
import driversApi from "../api/drivers";
import ridesApi from "../api/rides";
import { useAuth } from "../context/AuthContext";
import { DEFAULT_CENTER, DEMO_ROUTE, formatCoords } from "../utils/geo";
import { reverseGeocode } from "../utils/geocode";
import { connectSocket } from "../utils/ws";
import EventLog from "../components/map/EventLog";
import RideMap from "../components/map/RideMap";
import FareBookingCard from "../components/rider/FareBookingCard";
import RideStatusCard from "../components/rider/RideStatusCard";

const ACTIVE_STATUSES = new Set(["REQUESTED", "ACCEPTED", "ARRIVED", "IN_PROGRESS"]);

function buildBookingPayload(pickup, drop, vehicleType, isPeak) {
  return {
    pickup_lat: pickup.lat,
    pickup_lng: pickup.lng,
    pickup_address: pickup.label || "Map Pickup",
    drop_lat: drop.lat,
    drop_lng: drop.lng,
    drop_address: drop.label || "Map Drop-off",
    vehicle_type: vehicleType,
    is_peak: isPeak,
  };
}

export default function RiderDashboard() {
  const { token } = useAuth();
  const [pickup, setPickup] = useState(null);
  const [drop, setDrop] = useState(null);
  const [activeField, setActiveField] = useState("pickup");
  const [vehicleType, setVehicleType] = useState("SEDAN");
  const [isPeak, setIsPeak] = useState(false);
  const [estimate, setEstimate] = useState(null);
  const [nearby, setNearby] = useState({ drivers: [], source: "" });
  const [activeRide, setActiveRide] = useState(null);
  const [driverInfo, setDriverInfo] = useState(null);
  const [driverLocation, setDriverLocation] = useState(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [events, setEvents] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const logEvent = useCallback((text) => {
    setEvents((prev) => [`[${new Date().toLocaleTimeString()}] ${text}`, ...prev].slice(0, 15));
  }, []);

  // Restore any active ride on mount
  useEffect(() => {
    ridesApi.getMyRides().then((rides) => {
      const current = rides.find((r) => ACTIVE_STATUSES.has(r.status));
      if (!current) return;
      setActiveRide(current);
      setPickup({ lat: current.pickup_lat, lng: current.pickup_lng, label: current.pickup_address });
      setDrop({ lat: current.drop_lat, lng: current.drop_lng, label: current.drop_address });
    }).catch(() => {});
  }, []);

  // Fetch nearby online drivers whenever pickup or vehicle tier changes
  useEffect(() => {
    if (activeRide) return;
    const center = pickup || DEFAULT_CENTER;
    driversApi
      .getNearby(center.lat, center.lng, { radiusKm: 5, vehicleType })
      .then((res) => setNearby({ drivers: res.drivers || [], source: res.source || "" }))
      .catch(() => {});
  }, [pickup?.lat, pickup?.lng, vehicleType, activeRide]);

  // Fetch live itemized fare estimate
  useEffect(() => {
    if (!pickup || !drop || activeRide) { setEstimate(null); return undefined; }
    let cancelled = false;
    ridesApi
      .estimateFare({
        pickup_lat: pickup.lat, pickup_lng: pickup.lng,
        drop_lat: drop.lat, drop_lng: drop.lng,
        vehicle_type: vehicleType, is_peak: isPeak,
      })
      .then((data) => { if (!cancelled) setEstimate(data); })
      .catch((err) => { if (!cancelled) setError(err.message); });
    return () => { cancelled = true; };
  }, [pickup?.lat, pickup?.lng, drop?.lat, drop?.lng, vehicleType, isPeak, activeRide]);

  const isRideActive = Boolean(activeRide && ACTIVE_STATUSES.has(activeRide.status));

  // Subscribe to live status transitions and driver GPS pings
  useEffect(() => {
    if (!activeRide?.id || !isRideActive || !token) { setWsConnected(false); return undefined; }
    return connectSocket(wsUrls.ride(activeRide.id, token), {
      onOpen: () => setWsConnected(true),
      onClose: () => setWsConnected(false),
      onEvent: (msg) => {
        if (msg.event === "connected") {
          logEvent(`Connected to live updates for Ride #${activeRide.id}`);
        } else if (msg.event === "ride_status_updated") {
          const d = msg.data;
          setActiveRide((prev) =>
            prev ? { ...prev, status: d.status, driver_id: d.driver_id, final_fare: d.final_fare } : prev
          );
          if (d.driver) {
            setDriverInfo(d.driver);
            if (d.driver.lat != null && d.driver.lng != null) {
              setDriverLocation({ lat: d.driver.lat, lng: d.driver.lng });
            }
          }
          logEvent(`Ride status -> ${d.status}`);
        } else if (msg.event === "driver_location") {
          setDriverLocation({ lat: msg.data.lat, lng: msg.data.lng });
          logEvent(`Driver GPS: ${msg.data.lat.toFixed(4)}, ${msg.data.lng.toFixed(4)}`);
        }
      },
    });
  }, [activeRide?.id, isRideActive, token, logEvent]);

  function handleSelectPickup(point) {
    setError("");
    setPickup(point);
    if (point && !drop) setActiveField("drop");
  }

  function handleSelectDrop(point) {
    setError("");
    setDrop(point);
  }

  function handleMapClick(point) {
    if (activeRide) return;
    setError("");
    const fallbackLabel = formatCoords(point);
    if (activeField === "pickup") {
      setPickup({ ...point, label: fallbackLabel });
      setActiveField("drop");
      reverseGeocode(point.lat, point.lng).then((name) => {
        if (name) setPickup((prev) => (prev && prev.lat === point.lat && prev.lng === point.lng ? { ...prev, label: name } : prev));
      });
    } else {
      setDrop({ ...point, label: fallbackLabel });
      reverseGeocode(point.lat, point.lng).then((name) => {
        if (name) setDrop((prev) => (prev && prev.lat === point.lat && prev.lng === point.lng ? { ...prev, label: name } : prev));
      });
    }
  }

  async function handleBookRide() {
    if (!pickup || !drop) return;
    setError("");
    setBusy(true);
    try {
      const key = `ride-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      const ride = await ridesApi.bookRide(buildBookingPayload(pickup, drop, vehicleType, isPeak), key);
      setActiveRide(ride);
      setDriverInfo(null);
      setDriverLocation(null);
      logEvent(`Booked Ride #${ride.id} — searching nearby drivers...`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleCancelRide() {
    if (!activeRide) return;
    setError("");
    setBusy(true);
    try {
      const updated = await ridesApi.cancelRide(activeRide.id);
      setActiveRide(updated);
      logEvent(`Ride #${updated.id} cancelled.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function resetForNewRide() {
    setActiveRide(null); setDriverInfo(null); setDriverLocation(null);
    setPickup(null); setDrop(null); setActiveField("pickup"); setEstimate(null); setError("");
  }

  const hintText = activeRide
    ? `Ride #${activeRide.id}: ${activeRide.status}`
    : activeField === "pickup"
      ? "Type Pickup or click map to place Pickup (P)"
      : "Type Destination or click map to place Drop-off (D)";

  return (
    <div className="space-y-4 pb-10">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Rider Console</h1>
          <p className="text-xs text-slate-500">Type locations with live suggestions or click directly on OpenStreetMap.</p>
        </div>
        <Link to="/rides" className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700">
          <Clock className="w-3.5 h-3.5 text-blue-600" />
          <span>Ride History</span>
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-4 space-y-4">
          {!activeRide ? (
            <FareBookingCard
              pickup={pickup} drop={drop} activeField={activeField} vehicleType={vehicleType} isPeak={isPeak}
              estimate={estimate} nearbyCount={nearby.drivers.length} nearbySource={nearby.source}
              busy={busy} error={error}
              onFocusField={setActiveField} onSelectPickup={handleSelectPickup} onSelectDrop={handleSelectDrop}
              onDemoRoute={() => { setError(""); setPickup(DEMO_ROUTE.pickup); setDrop(DEMO_ROUTE.drop); }}
              onVehicleChange={setVehicleType} onPeakChange={setIsPeak} onBook={handleBookRide}
            />
          ) : (
            <RideStatusCard
              ride={activeRide} driverInfo={driverInfo} wsConnected={wsConnected}
              busy={busy} error={error} onCancel={handleCancelRide} onReset={resetForNewRide}
            />
          )}
          <EventLog subtitle={`${nearby.drivers.length} nearby`} events={events} emptyText="Search or pick points on the map to start streaming events." />
        </div>

        <div className="lg:col-span-8">
          <RideMap
            pickup={pickup} drop={drop} driverLocation={driverLocation}
            nearbyDrivers={activeRide ? [] : nearby.drivers} onMapClick={handleMapClick} hintText={hintText}
          />
        </div>
      </div>
    </div>
  );
}
