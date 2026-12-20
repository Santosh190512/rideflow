/** Driver workspace: go online, stream GPS heartbeats, accept live offers, and simulate trips. */

import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Clock } from "lucide-react";
import { wsUrls } from "../api/client";
import driversApi from "../api/drivers";
import ridesApi from "../api/rides";
import { useAuth } from "../context/AuthContext";
import { DEMO_ROUTE } from "../utils/geo";
import { runRideSimulation } from "../utils/rideSim";
import { connectSocket } from "../utils/ws";
import ActiveDriveCard from "../components/driver/ActiveDriveCard";
import DriverOffersCard from "../components/driver/DriverOffersCard";
import DriverStatusCard from "../components/driver/DriverStatusCard";
import EventLog from "../components/map/EventLog";
import RideMap from "../components/map/RideMap";

const ACTIVE_STATUSES = new Set(["ACCEPTED", "ARRIVED", "IN_PROGRESS"]);

export default function DriverDashboard() {
  const { user, token } = useAuth();
  const profile = user?.driver_profile || {};
  const [isOnline, setIsOnline] = useState(Boolean(profile.is_online));
  const [driverPos, setDriverPos] = useState({
    lat: profile.current_lat ?? DEMO_ROUTE.driverStart.lat,
    lng: profile.current_lng ?? DEMO_ROUTE.driverStart.lng,
  });
  const [offers, setOffers] = useState([]);
  const [activeRide, setActiveRide] = useState(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [simulating, setSimulating] = useState(false);
  const [events, setEvents] = useState([]);
  const [error, setError] = useState("");

  const simRunRef = useRef(0);
  const posRef = useRef(driverPos);
  posRef.current = driverPos;

  const logEvent = useCallback((text) => {
    setEvents((prev) => [`[${new Date().toLocaleTimeString()}] ${text}`, ...prev].slice(0, 15));
  }, []);

  const refreshAvailableRides = useCallback(async () => {
    try {
      const list = await ridesApi.getAvailableRides();
      setOffers(list.map((r) => ({ ...r, ride_id: r.id })));
    } catch {
      // Ignore transient poll errors
    }
  }, []);

  useEffect(() => {
    ridesApi.getMyRides().then((rides) => {
      const current = rides.find((r) => ACTIVE_STATUSES.has(r.status));
      if (current) setActiveRide(current);
    }).catch(() => {});
    return () => { simRunRef.current += 1; };
  }, []);

  // Refresh Redis 30s heartbeat TTL every 15s while online
  useEffect(() => {
    if (!isOnline) return undefined;
    const timer = setInterval(() => {
      driversApi.sendLocation(posRef.current.lat, posRef.current.lng).catch(() => {});
    }, 15000);
    return () => clearInterval(timer);
  }, [isOnline]);

  // Subscribe to live ride offers and ride status alerts on /ws/drivers/{driver_id}
  useEffect(() => {
    if (!isOnline || !user?.id || !token) { setWsConnected(false); return undefined; }
    refreshAvailableRides();
    return connectSocket(wsUrls.driver(user.id, token), {
      onOpen: () => setWsConnected(true),
      onClose: () => setWsConnected(false),
      onEvent: (msg) => {
        if (msg.event === "connected") {
          logEvent("Connected to live ride offer stream.");
        } else if (msg.event === "ride_offer") {
          const offer = msg.data;
          setOffers((prev) => [offer, ...prev.filter((item) => item.ride_id !== offer.ride_id)]);
          logEvent(`New offer: Ride #${offer.ride_id} (₹${offer.estimated_fare})`);
        } else if (msg.event === "ride_status_updated") {
          const d = msg.data;
          if (d.status === "CANCELLED") {
            simRunRef.current += 1;
            setSimulating(false);
            setActiveRide((prev) => (prev && prev.id === d.ride_id ? null : prev));
            logEvent(`Ride #${d.ride_id} was cancelled.`);
          } else {
            logEvent(`Ride #${d.ride_id} -> ${d.status}`);
          }
        }
      },
    });
  }, [isOnline, user?.id, token, refreshAvailableRides, logEvent]);

  async function toggleOnline() {
    setError("");
    const nextOnline = !isOnline;
    try {
      await driversApi.setStatus({
        is_online: nextOnline,
        ...(nextOnline ? { lat: driverPos.lat, lng: driverPos.lng } : {}),
      });
      setIsOnline(nextOnline);
      logEvent(nextOnline ? "Driver is now ONLINE." : "Driver went OFFLINE.");
    } catch (err) {
      setError(err.message);
    }
  }

  function moveDriverTo(point) {
    setDriverPos(point);
    if (isOnline) {
      driversApi.sendLocation(point.lat, point.lng).catch((err) => setError(err.message));
    }
  }

  async function handleAccept(rideId) {
    setError("");
    try {
      const ride = await ridesApi.acceptRide(rideId);
      setActiveRide(ride);
      setOffers((prev) => prev.filter((item) => item.ride_id !== rideId));
      logEvent(`Accepted Ride #${ride.id}.`);
      return ride;
    } catch (err) {
      setError(err.message);
      if (err.status === 409) {
        setOffers((prev) => prev.filter((item) => item.ride_id !== rideId));
        logEvent(`Ride #${rideId} claim conflict (409).`);
      }
      return null;
    }
  }

  async function advanceRide(action) {
    if (!activeRide) return;
    setError("");
    const actions = { arrive: ridesApi.arriveRide, start: ridesApi.startRide, complete: ridesApi.completeRide };
    try {
      const updated = await actions[action](activeRide.id);
      logEvent(`Ride #${updated.id} -> ${updated.status}`);
      setActiveRide(updated.status === "COMPLETED" ? null : updated);
      if (updated.status === "COMPLETED") refreshAvailableRides();
    } catch (err) {
      setError(err.message);
    }
  }

  async function simulateFullRide(rideToDrive) {
    const runId = simRunRef.current + 1;
    simRunRef.current = runId;
    setSimulating(true);
    setError("");
    try {
      const completed = await runRideSimulation({
        ride: rideToDrive,
        getPos: () => posRef.current,
        setPos: setDriverPos,
        setActiveRide,
        logEvent,
        isCancelled: () => simRunRef.current !== runId,
      });
      if (completed) refreshAvailableRides();
    } catch (err) {
      setError(err.message);
    } finally {
      if (simRunRef.current === runId) setSimulating(false);
    }
  }

  async function handleAcceptAndSimulate(rideId) {
    const ride = await handleAccept(rideId);
    if (ride) await simulateFullRide(ride);
  }

  const pickupPin = activeRide ? { lat: activeRide.pickup_lat, lng: activeRide.pickup_lng } : null;
  const dropPin = activeRide ? { lat: activeRide.drop_lat, lng: activeRide.drop_lng } : null;

  return (
    <div className="space-y-4 pb-10">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Driver Console</h1>
          <p className="text-xs text-slate-500">Go online, click the map to reposition, and accept or simulate live rides.</p>
        </div>
        <Link to="/rides" className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700">
          <Clock className="w-3.5 h-3.5 text-emerald-600" />
          <span>Trip History</span>
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-4 space-y-4">
          <DriverStatusCard
            profile={profile} isOnline={isOnline} wsConnected={wsConnected}
            driverPos={driverPos} simulating={simulating} error={error} onToggleOnline={toggleOnline}
          />
          {activeRide ? (
            <ActiveDriveCard
              ride={activeRide} simulating={simulating} onSimulate={simulateFullRide}
              onStopSimulation={() => { simRunRef.current += 1; setSimulating(false); }}
              onAdvance={advanceRide}
            />
          ) : (
            <DriverOffersCard
              isOnline={isOnline} offers={offers} onRefresh={refreshAvailableRides}
              onAccept={handleAccept} onAcceptAndSimulate={handleAcceptAndSimulate}
            />
          )}
          <EventLog events={events} emptyText="Go online to stream GPS heartbeats and receive live offers." />
        </div>

        <div className="lg:col-span-8">
          <RideMap
            pickup={pickupPin} drop={dropPin} driverLocation={driverPos}
            onMapClick={simulating ? undefined : moveDriverTo}
            hintText={simulating ? "Simulating live drive — watch the Rider tab map!" : "Click map anytime to move your driver GPS position"}
          />
        </div>
      </div>
    </div>
  );
}
