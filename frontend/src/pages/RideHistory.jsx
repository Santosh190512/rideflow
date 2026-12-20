/** Expandable Ride History page backed by GET /api/v1/rides/my. */

import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Car, ChevronDown, ChevronUp, Clock, MapPin, RefreshCw, XCircle } from "lucide-react";
import ridesApi from "../api/rides";
import { useAuth } from "../context/AuthContext";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";

const CANCELLABLE = new Set(["REQUESTED", "ACCEPTED", "ARRIVED"]);

function badgeClass(status) {
  if (status === "COMPLETED") return "bg-emerald-100 text-emerald-800";
  if (status === "CANCELLED") return "bg-rose-100 text-rose-800";
  if (status === "IN_PROGRESS") return "bg-blue-100 text-blue-800";
  return "bg-amber-100 text-amber-800";
}

export default function RideHistory() {
  const { user } = useAuth();
  const [rides, setRides] = useState([]);
  const [expandedId, setExpandedId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadRides = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await ridesApi.getMyRides();
      setRides(list);
      setExpandedId((prev) => prev ?? list[0]?.id ?? null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRides();
  }, [loadRides]);

  async function handleCancel(rideId) {
    setError(null);
    try {
      const updated = await ridesApi.cancelRide(rideId);
      setRides((prev) => prev.map((r) => (r.id === rideId ? updated : r)));
    } catch (err) {
      setError(err.message);
    }
  }

  const consolePath = user?.role === "DRIVER" ? "/driver" : "/rider";

  return (
    <div className="space-y-6 pb-16 max-w-4xl mx-auto">
      <div className="border-b border-slate-200 pb-4 flex items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Ride History</h1>
          <p className="text-sm text-slate-500 mt-1">
            Review past trips, fares, coordinates, and active ride status.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={loadRides}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Refresh</span>
          </button>
          <Link to={consolePath} className="text-sm font-semibold text-blue-600 hover:underline">
            Open Live Map
          </Link>
        </div>
      </div>

      {error && <ErrorMessage title="Ride History Error" message={error} onRetry={loadRides} />}

      {loading ? (
        <LoadingSpinner message="Loading ride history..." />
      ) : rides.length === 0 ? (
        <div className="bg-white rounded-3xl border border-slate-200 p-14 text-center space-y-4">
          <Clock className="w-10 h-10 text-slate-400 mx-auto" />
          <h2 className="text-xl font-bold text-slate-900">No Rides Yet</h2>
          <p className="text-sm text-slate-500">Your booked or completed rides will appear here.</p>
          <Link to={consolePath} className="inline-flex items-center gap-2 px-5 py-2.5 bg-blue-600 text-white rounded-xl text-sm font-semibold">
            <Car className="w-4 h-4" />
            <span>{user?.role === "DRIVER" ? "Go to Driver Console" : "Book Your First Ride"}</span>
          </Link>
        </div>
      ) : (
        <div className="space-y-4">
          {rides.map((ride) => {
            const isOpen = expandedId === ride.id;
            return (
              <div key={ride.id} className="bg-white rounded-2xl border border-slate-200 overflow-hidden shadow-sm">
                <div
                  onClick={() => setExpandedId(isOpen ? null : ride.id)}
                  className="p-5 flex items-center justify-between gap-4 cursor-pointer hover:bg-slate-50"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-bold text-slate-900">Ride #{ride.id}</span>
                      <span className={`text-xs font-semibold px-2.5 py-0.5 rounded-full ${badgeClass(ride.status)}`}>
                        {ride.status}
                      </span>
                      <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">
                        {ride.vehicle_type}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 mt-1">
                      {new Date(ride.created_at).toLocaleString()} &middot; {ride.distance_km} km
                    </p>
                  </div>
                  <div className="flex items-center gap-4">
                    <span className="font-mono font-bold text-lg text-slate-950">
                      ₹{ride.final_fare || ride.estimated_fare}
                    </span>
                    {isOpen ? <ChevronUp className="w-5 h-5 text-slate-400" /> : <ChevronDown className="w-5 h-5 text-slate-400" />}
                  </div>
                </div>

                {isOpen && (
                  <div className="border-t border-slate-100 p-5 bg-slate-50/50 space-y-4 text-xs">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-1.5">
                        <span className="font-semibold text-slate-500 uppercase text-[10px]">Route Details</span>
                        <p className="font-semibold text-slate-900 flex items-center gap-1.5">
                          <MapPin className="w-3.5 h-3.5 text-emerald-600" />
                          {ride.pickup_address || "Map Pickup"} ({ride.pickup_lat.toFixed(4)}, {ride.pickup_lng.toFixed(4)})
                        </p>
                        <p className="font-semibold text-slate-900 flex items-center gap-1.5">
                          <MapPin className="w-3.5 h-3.5 text-rose-600" />
                          {ride.drop_address || "Map Drop-off"} ({ride.drop_lat.toFixed(4)}, {ride.drop_lng.toFixed(4)})
                        </p>
                      </div>
                      <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-1">
                        <span className="font-semibold text-slate-500 uppercase text-[10px]">Fare &amp; Metadata</span>
                        <div className="flex justify-between"><span>Estimated Fare</span><span className="font-mono">₹{ride.estimated_fare}</span></div>
                        <div className="flex justify-between"><span>Final Fare</span><span className="font-mono font-bold">₹{ride.final_fare || "Pending"}</span></div>
                        <div className="flex justify-between"><span>Distance</span><span className="font-mono">{ride.distance_km} km</span></div>
                        {ride.idempotency_key && (
                          <div className="flex justify-between text-slate-500"><span>Idempotency Key</span><span className="font-mono">{ride.idempotency_key}</span></div>
                        )}
                      </div>
                    </div>

                    {CANCELLABLE.has(ride.status) && (
                      <button
                        type="button"
                        onClick={() => handleCancel(ride.id)}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-rose-50 border border-rose-200 font-semibold text-rose-700 hover:bg-rose-100"
                      >
                        <XCircle className="w-3.5 h-3.5" />
                        <span>Cancel Ride</span>
                      </button>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
