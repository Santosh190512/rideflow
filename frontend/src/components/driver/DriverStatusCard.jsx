/** Driver availability status card with GPS coordinates, WS badge, and error feedback. */

import { Car, MapPin, Power, Radio } from "lucide-react";
import { formatCoords } from "../../utils/geo";
import ErrorMessage from "../common/ErrorMessage";

export default function DriverStatusCard({
  profile,
  isOnline,
  wsConnected,
  driverPos,
  simulating,
  error,
  onToggleOnline,
}) {
  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-3.5">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <Car className="w-4 h-4 text-emerald-600" />
          <span>Driver Console</span>
        </h2>
        <span
          className={`inline-flex items-center gap-1 text-xs font-semibold px-2.5 py-0.5 rounded-full ${
            isOnline ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"
          }`}
        >
          <Radio className="w-3 h-3" />
          {isOnline ? (wsConnected ? "ONLINE • WS Live" : "ONLINE") : "OFFLINE"}
        </span>
      </div>

      <div className="text-xs text-slate-600 space-y-1.5">
        <p className="font-medium text-slate-800">
          {profile.vehicle_model} ({profile.vehicle_type}) &middot;{" "}
          <span className="font-mono">{profile.vehicle_number}</span>
        </p>
        <div className="flex items-center justify-between p-2.5 rounded-xl bg-slate-50 border border-slate-200">
          <span className="flex items-center gap-1.5 text-slate-500">
            <MapPin className="w-3.5 h-3.5 text-blue-600" /> Live GPS
          </span>
          <span className="font-mono font-semibold text-slate-900">{formatCoords(driverPos)}</span>
        </div>
      </div>

      <button
        type="button"
        disabled={simulating}
        onClick={onToggleOnline}
        className={`w-full py-2.5 rounded-xl text-white text-sm font-semibold inline-flex items-center justify-center gap-2 transition-colors disabled:opacity-50 ${
          isOnline ? "bg-rose-600 hover:bg-rose-700" : "bg-emerald-600 hover:bg-emerald-700"
        }`}
      >
        <Power className="w-4 h-4" />
        <span>{isOnline ? "Go Offline" : "Go Online"}</span>
      </button>

      {error && <ErrorMessage title="Driver Action Notice" message={error} />}
    </div>
  );
}
