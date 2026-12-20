/** RideFlow landing page with 1-click Rider/Driver demo launchers and tier cards. */

import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Car, Clock, MapPin, Navigation, Radio, ShieldCheck, Sparkles, Zap } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import ErrorMessage from "../components/common/ErrorMessage";

const VEHICLE_TIERS = [
  { key: "MINI", title: "RideFlow Mini", mult: "1.0x Base", desc: "Affordable compact hatchbacks for quick daily city commutes.", badge: "Most Popular" },
  { key: "SEDAN", title: "RideFlow Sedan", mult: "1.3x Base", desc: "Spacious sedans with extra legroom and top-rated drivers.", badge: "Comfort" },
  { key: "SUV", title: "RideFlow SUV", mult: "1.6x Base", desc: "6-seater SUVs ideal for airport runs and group travel.", badge: "Group Travel" },
];

const ARCHITECTURE_BADGES = [
  { icon: MapPin, color: "text-blue-600", title: "Redis GEO Search", sub: "Sub-millisecond nearby matching" },
  { icon: Radio, color: "text-emerald-600", title: "Live WebSockets", sub: "Real-time car GPS & offers" },
  { icon: ShieldCheck, color: "text-amber-600", title: "Atomic 409 Locks", sub: "Zero double-booking races" },
  { icon: Zap, color: "text-purple-600", title: "Idempotent Rides", sub: "Safe retries & rate limits" },
];

export default function Home() {
  const { isAuthenticated, user, quickDemoLogin } = useAuth();
  const navigate = useNavigate();
  const [busyRole, setBusyRole] = useState(null);
  const [error, setError] = useState(null);

  async function handleDemo(role) {
    setError(null);
    setBusyRole(role);
    try {
      await quickDemoLogin(role);
      navigate(role === "DRIVER" ? "/driver" : "/rider");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyRole(null);
    }
  }

  return (
    <div className="space-y-8 pb-12">
      {/* Quick Action Strip */}
      <section className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6">
        <div className="space-y-2 max-w-2xl">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-700 bg-blue-50 px-3 py-1 rounded-full">
            <Radio className="w-3.5 h-3.5" /> Real-Time Ride Hailing Demo
          </span>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900">
            Book, Dispatch &amp; Track Rides Live on OpenStreetMap
          </h1>
          <p className="text-sm text-slate-600">
            Launch a Rider in Tab 1 and a Driver in Tab 2 to watch live fare estimates, WebSocket ride offers, and smooth GPS tracking in action.
          </p>
        </div>

        <div className="flex flex-wrap gap-3 w-full lg:w-auto">
          {isAuthenticated ? (
            <Link
              to={user.role === "DRIVER" ? "/driver" : "/rider"}
              className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold"
            >
              <Navigation className="w-4 h-4" />
              <span>Open {user.role === "DRIVER" ? "Driver Console" : "Rider Map"}</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
          ) : (
            <>
              <button
                type="button"
                disabled={Boolean(busyRole)}
                onClick={() => handleDemo("RIDER")}
                className="flex-1 sm:flex-none inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold disabled:opacity-50"
              >
                <Navigation className="w-4 h-4" />
                <span>{busyRole === "RIDER" ? "Starting..." : "Quick Demo: Rider"}</span>
              </button>
              <button
                type="button"
                disabled={Boolean(busyRole)}
                onClick={() => handleDemo("DRIVER")}
                className="flex-1 sm:flex-none inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold disabled:opacity-50"
              >
                <Car className="w-4 h-4" />
                <span>{busyRole === "DRIVER" ? "Starting..." : "Quick Demo: Driver"}</span>
              </button>
            </>
          )}
        </div>
      </section>

      {error && <ErrorMessage title="Demo Login Error" message={error} />}

      {/* Vehicle Tiers */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <h2 className="text-xl font-bold text-slate-900">Vehicle Tiers &amp; Pricing</h2>
            <span className="text-xs font-medium text-slate-500 bg-slate-100 px-2.5 py-0.5 rounded-full">
              Strategy Pattern
            </span>
          </div>
          <Link to={isAuthenticated ? "/rides" : "/register"} className="text-sm font-semibold text-blue-600 hover:underline inline-flex items-center gap-1">
            <span>{isAuthenticated ? "View Ride History" : "Create Account"}</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {VEHICLE_TIERS.map((tier) => (
            <div key={tier.key} className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm hover:border-blue-300 transition-colors space-y-3">
              <div className="flex items-center justify-between">
                <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
                  <Car className="w-5 h-5" />
                </div>
                <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700">
                  {tier.badge}
                </span>
              </div>
              <div>
                <h3 className="font-bold text-slate-900">{tier.title}</h3>
                <p className="text-xs text-slate-500 mt-1">{tier.desc}</p>
              </div>
              <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-xs">
                <span className="text-slate-500">Rate Multiplier</span>
                <span className="font-mono font-bold text-blue-600">{tier.mult}</span>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Slim Two-Tab Demo Banner */}
      <section className="rounded-2xl bg-gradient-to-r from-blue-600 to-indigo-700 text-white px-6 py-4 flex flex-col sm:flex-row items-center justify-between gap-4 shadow-md">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-white/15 rounded-xl">
            <Sparkles className="w-5 h-5 text-amber-300" />
          </div>
          <div>
            <p className="font-bold text-sm sm:text-base">Instant 1-Click Route Simulation</p>
            <p className="text-xs text-blue-100">
              Click <span className="font-mono font-bold bg-white/20 px-1.5 py-0.5 rounded">Demo Route</span> as Rider, then{" "}
              <span className="font-mono font-bold bg-white/20 px-1.5 py-0.5 rounded">Accept &amp; Simulate Ride</span> as Driver.
            </p>
          </div>
        </div>
        <Link to="/login" className="px-4 py-2 rounded-xl bg-white text-blue-700 hover:bg-blue-50 text-xs font-bold whitespace-nowrap inline-flex items-center gap-1.5">
          <Clock className="w-3.5 h-3.5" />
          <span>Sign In &rarr;</span>
        </Link>
      </section>

      {/* Architecture Trust Strip */}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-4 pt-1">
        {ARCHITECTURE_BADGES.map(({ icon: Icon, color, title, sub }) => (
          <div key={title} className="p-4 bg-white rounded-xl border border-slate-200 flex items-center gap-3">
            <Icon className={`w-5 h-5 ${color} flex-shrink-0`} />
            <div>
              <p className="font-semibold text-slate-900 text-xs">{title}</p>
              <p className="text-[11px] text-slate-500">{sub}</p>
            </div>
          </div>
        ))}
      </section>
    </div>
  );
}
