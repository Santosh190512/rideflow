/** Incoming ride offers list with manual Accept and 1-click Accept & Simulate Ride. */

import { Bell, Play, RefreshCw } from "lucide-react";

export default function DriverOffersCard({
  isOnline,
  offers,
  onRefresh,
  onAccept,
  onAcceptAndSimulate,
}) {
  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-3.5">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
          <Bell className="w-4 h-4 text-blue-600" />
          <span>Incoming Offers ({offers.length})</span>
        </h3>
        <button
          type="button"
          disabled={!isOnline}
          onClick={onRefresh}
          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Refresh</span>
        </button>
      </div>

      {!isOnline ? (
        <p className="text-xs text-slate-500">Go ONLINE to receive live ride offers over WebSocket.</p>
      ) : offers.length === 0 ? (
        <p className="text-xs text-slate-500">Waiting for nearby riders to book...</p>
      ) : (
        <div className="space-y-3">
          {offers.map((offer) => (
            <div key={offer.ride_id} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5">
              <div className="flex items-center justify-between text-sm">
                <span className="font-bold text-slate-900">
                  Ride #{offer.ride_id}{" "}
                  <span className="text-[11px] font-semibold text-blue-700 bg-blue-50 px-1.5 py-0.5 rounded">
                    {offer.vehicle_type}
                  </span>
                </span>
                <span className="font-mono font-bold text-emerald-700">₹{offer.estimated_fare}</span>
              </div>
              <p className="text-xs text-slate-600">
                {offer.pickup_address || "Pickup"} &rarr; {offer.drop_address || "Drop"} ({offer.distance_km} km)
              </p>
              {offer.distance_to_pickup_km != null && (
                <p className="text-[11px] text-slate-500">
                  {offer.distance_to_pickup_km} km away &middot; ~{offer.eta_to_pickup_minutes} min to pickup
                </p>
              )}
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => onAcceptAndSimulate(offer.ride_id)}
                  className="flex-1 py-2 px-3 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5"
                >
                  <Play className="w-3.5 h-3.5" />
                  <span>Accept &amp; Simulate Ride</span>
                </button>
                <button
                  type="button"
                  onClick={() => onAccept(offer.ride_id)}
                  className="py-2 px-3 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold"
                >
                  Accept
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
