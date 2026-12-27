/** Rider booking panel with location search autocomplete, map pick, tiers, and fare breakdown. */

import { Car, Flame, Navigation, Sparkles } from "lucide-react";
import ErrorMessage from "../common/ErrorMessage";
import LocationSearchInput from "./LocationSearchInput";

const TIERS = [
  { key: "MINI", label: "MINI", mult: "1.0x" },
  { key: "SEDAN", label: "SEDAN", mult: "1.3x" },
  { key: "SUV", label: "SUV", mult: "1.6x" },
];

export default function FareBookingCard({
  pickup,
  drop,
  activeField,
  vehicleType,
  isPeak,
  estimate,
  nearbyCount,
  nearbySource,
  busy,
  error,
  onFocusField,
  onSelectPickup,
  onSelectDrop,
  onDemoRoute,
  onVehicleChange,
  onPeakChange,
  onBook,
}) {
  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <Navigation className="w-4 h-4 text-blue-600" />
          <span>Book a Ride</span>
        </h2>
        <button
          type="button"
          onClick={onDemoRoute}
          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100 text-xs font-semibold transition-colors"
        >
          <Sparkles className="w-3.5 h-3.5" />
          <span>Demo Route</span>
        </button>
      </div>

      <div className="space-y-3">
        <LocationSearchInput
          label="Pickup (P)"
          placeholder="Search pickup (e.g. Connaught Place) or click map"
          pinColorClass="text-emerald-600"
          value={pickup}
          isActive={activeField === "pickup"}
          onFocusField={() => onFocusField("pickup")}
          onSelect={onSelectPickup}
          onClear={() => onSelectPickup(null)}
        />
        <LocationSearchInput
          label="Drop-off Destination (D)"
          placeholder="Search destination (e.g. India Gate) or click map"
          pinColorClass="text-rose-600"
          value={drop}
          isActive={activeField === "drop"}
          onFocusField={() => onFocusField("drop")}
          onSelect={onSelectDrop}
          onClear={() => onSelectDrop(null)}
        />
      </div>

      <div className="grid grid-cols-3 gap-2">
        {TIERS.map(({ key, label, mult }) => (
          <button
            key={key}
            type="button"
            onClick={() => onVehicleChange(key)}
            className={`p-2.5 rounded-xl border text-center transition-all ${
              vehicleType === key
                ? "bg-blue-50 border-blue-500 text-blue-700 ring-1 ring-blue-200"
                : "bg-white border-slate-200 text-slate-600 hover:bg-slate-50"
            }`}
          >
            <Car className="w-4 h-4 mx-auto mb-1" />
            <div className="text-xs font-bold">{label}</div>
            <div className="text-[11px] opacity-75">{mult}</div>
          </button>
        ))}
      </div>

      <div className="flex items-center justify-between text-xs pt-1">
        <label className="flex items-center gap-2 font-medium text-slate-700 cursor-pointer">
          <input
            type="checkbox"
            checked={isPeak}
            onChange={(e) => onPeakChange(e.target.checked)}
            className="rounded border-slate-300 text-blue-600"
          />
          <Flame className="w-3.5 h-3.5 text-amber-500" />
          <span>Peak Surge</span>
        </label>
        <span className="text-slate-500">
          Nearby {vehicleType}: <strong className="text-slate-900">{nearbyCount}</strong>
          {nearbySource ? ` (${nearbySource})` : ""}
        </span>
      </div>

      {estimate && (
        <div className="rounded-xl bg-blue-50/70 border border-blue-200 p-3.5 space-y-2 text-xs">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-slate-700">Estimated Fare</span>
            <span className="text-xl font-bold font-mono text-blue-700">₹{estimate.estimated_fare}</span>
          </div>
          <div className="border-t border-blue-200/70 pt-2 space-y-1 text-slate-600">
            <div className="flex justify-between"><span>Base Fare</span><span className="font-mono">₹{estimate.base_fare}</span></div>
            <div className="flex justify-between"><span>Distance ({estimate.distance_km} km)</span><span className="font-mono">₹{estimate.distance_fare}</span></div>
            <div className="flex justify-between"><span>Time (~{estimate.eta_minutes} min ETA)</span><span className="font-mono">₹{estimate.time_fare}</span></div>
            <div className="flex justify-between"><span>Strategy &amp; Surge</span><span className="font-semibold">{estimate.strategy_name} ({estimate.surge_multiplier}x)</span></div>
          </div>
        </div>
      )}

      {error && <ErrorMessage title="Booking Notice" message={error} />}

      <button
        type="button"
        disabled={!pickup || !drop || busy}
        onClick={onBook}
        className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {busy ? "Booking Ride..." : "Book Ride"}
      </button>
    </div>
  );
}
