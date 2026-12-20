/** Live ride lifecycle stepper, assigned driver card, and cancel/reset controls. */

import { Car, Radio, Star, XCircle } from "lucide-react";
import ErrorMessage from "../common/ErrorMessage";

const LIFECYCLE_STEPS = ["REQUESTED", "ACCEPTED", "ARRIVED", "IN_PROGRESS", "COMPLETED"];
const ACTIVE_STATUSES = new Set(["REQUESTED", "ACCEPTED", "ARRIVED", "IN_PROGRESS"]);
const CANCELLABLE_STATUSES = new Set(["REQUESTED", "ACCEPTED", "ARRIVED"]);

export default function RideStatusCard({
  ride,
  driverInfo,
  wsConnected,
  busy,
  error,
  onCancel,
  onReset,
}) {
  const stepIndex = LIFECYCLE_STEPS.indexOf(ride.status);

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-base font-bold text-slate-900">Ride #{ride.id}</h2>
        <span
          className={`inline-flex items-center gap-1 text-xs font-semibold px-2.5 py-0.5 rounded-full ${
            wsConnected ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"
          }`}
        >
          <Radio className="w-3 h-3" />
          {wsConnected ? "WS Live" : "WS Idle"}
        </span>
      </div>

      {ride.status === "CANCELLED" ? (
        <span className="inline-block text-xs font-bold px-3 py-1 rounded-full bg-rose-100 text-rose-800">
          CANCELLED
        </span>
      ) : (
        <div className="flex flex-wrap gap-1.5">
          {LIFECYCLE_STEPS.map((step, idx) => (
            <span
              key={step}
              className={`px-2 py-1 rounded-md text-[11px] font-bold ${
                idx < stepIndex
                  ? "bg-emerald-100 text-emerald-800"
                  : idx === stepIndex
                    ? "bg-blue-600 text-white"
                    : "bg-slate-100 text-slate-500"
              }`}
            >
              {step}
            </span>
          ))}
        </div>
      )}

      <div className="flex items-center justify-between text-xs text-slate-600 bg-slate-50 rounded-xl p-3 border border-slate-200">
        <span>Status: <strong className="text-slate-900">{ride.status}</strong></span>
        <span className="font-mono font-bold text-sm text-blue-700">₹{ride.final_fare || ride.estimated_fare}</span>
      </div>

      {driverInfo && (
        <div className="rounded-xl bg-blue-50/70 border border-blue-200 p-3.5 flex items-center justify-between gap-3">
          <div className="space-y-0.5 text-xs">
            <div className="font-bold text-slate-900 flex items-center gap-1.5">
              <Car className="w-4 h-4 text-blue-600" />
              <span>{driverInfo.full_name}</span>
              <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-white border border-blue-200 text-blue-700">
                {driverInfo.vehicle_type}
              </span>
            </div>
            <p className="text-slate-600">
              {driverInfo.vehicle_model} &middot; <span className="font-mono">{driverInfo.vehicle_number}</span>
            </p>
          </div>
          {driverInfo.rating != null && (
            <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-700 bg-amber-100 px-2 py-1 rounded-lg">
              <Star className="w-3.5 h-3.5 fill-amber-500 text-amber-500" />
              {Number(driverInfo.rating).toFixed(1)}
            </span>
          )}
        </div>
      )}

      {error && <ErrorMessage title="Ride Update Failed" message={error} />}

      {CANCELLABLE_STATUSES.has(ride.status) && (
        <button
          type="button"
          disabled={busy}
          onClick={onCancel}
          className="w-full py-2.5 rounded-xl bg-rose-50 hover:bg-rose-100 border border-rose-200 text-rose-700 text-sm font-semibold inline-flex items-center justify-center gap-1.5 disabled:opacity-50"
        >
          <XCircle className="w-4 h-4" />
          <span>Cancel Ride</span>
        </button>
      )}

      {!ACTIVE_STATUSES.has(ride.status) && (
        <button
          type="button"
          onClick={onReset}
          className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold"
        >
          Book Another Ride
        </button>
      )}
    </div>
  );
}
