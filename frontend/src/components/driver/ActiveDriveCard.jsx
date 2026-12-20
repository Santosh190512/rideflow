/** Active driver ride controls with manual lifecycle buttons and smooth simulation toggle. */

import { CheckCircle2, Navigation, Play, Square } from "lucide-react";

export default function ActiveDriveCard({
  ride,
  simulating,
  onSimulate,
  onStopSimulation,
  onAdvance,
}) {
  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-3.5">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
          <Navigation className="w-4 h-4 text-blue-600" />
          <span>Active Ride #{ride.id}</span>
        </h3>
        <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800">
          {ride.status}
        </span>
      </div>

      <p className="text-xs text-slate-600">
        {ride.pickup_address || "Pickup"} &rarr; {ride.drop_address || "Drop"} &middot;{" "}
        <strong className="font-mono text-slate-900">₹{ride.estimated_fare}</strong>
      </p>

      {!simulating ? (
        <div className="space-y-2">
          <button
            type="button"
            onClick={() => onSimulate(ride)}
            className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5"
          >
            <Play className="w-3.5 h-3.5" />
            <span>Simulate Ride Movement</span>
          </button>

          {ride.status === "ACCEPTED" && (
            <button
              type="button"
              onClick={() => onAdvance("arrive")}
              className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold"
            >
              Mark Arrived at Pickup
            </button>
          )}
          {ride.status === "ARRIVED" && (
            <button
              type="button"
              onClick={() => onAdvance("start")}
              className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold"
            >
              Start Trip
            </button>
          )}
          {ride.status === "IN_PROGRESS" && (
            <button
              type="button"
              onClick={() => onAdvance("complete")}
              className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5"
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Complete Trip</span>
            </button>
          )}
        </div>
      ) : (
        <button
          type="button"
          onClick={onStopSimulation}
          className="w-full py-2.5 rounded-xl border border-slate-300 text-slate-700 hover:bg-slate-50 text-xs font-semibold inline-flex items-center justify-center gap-1.5"
        >
          <Square className="w-3.5 h-3.5" />
          <span>Stop Simulation</span>
        </button>
      )}
    </div>
  );
}
