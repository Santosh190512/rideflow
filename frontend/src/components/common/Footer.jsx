/** Dark slate-950 four-column footer with quick links and platform highlights. */

import { Link } from "react-router-dom";
import { MapPin, Navigation, Radio, ShieldCheck, Zap } from "lucide-react";

export default function Footer() {
  return (
    <footer className="bg-slate-950 text-slate-400 border-t border-slate-800 pt-12 pb-8 mt-14">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8 text-sm">
          <div className="space-y-3">
            <div className="flex items-center gap-2 text-white font-bold text-xl">
              <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center">
                <Navigation className="w-4 h-4" />
              </div>
              <span>
                Ride<span className="text-blue-500">Flow</span>
              </span>
            </div>
            <p className="text-xs leading-relaxed">
              Real-time ride hailing platform powered by FastAPI, Redis GEO matching, PostgreSQL locks, and WebSockets.
            </p>
          </div>

          <div>
            <h4 className="font-semibold uppercase text-xs text-white mb-3">Platform</h4>
            <ul className="space-y-2">
              <li><Link to="/" className="hover:text-blue-400">Home</Link></li>
              <li><Link to="/rider" className="hover:text-blue-400">Book a Ride</Link></li>
              <li><Link to="/driver" className="hover:text-blue-400">Driver Console</Link></li>
              <li><Link to="/rides" className="hover:text-blue-400">Ride History</Link></li>
            </ul>
          </div>

          <div>
            <h4 className="font-semibold uppercase text-xs text-white mb-3">Account</h4>
            <ul className="space-y-2">
              <li><Link to="/profile" className="hover:text-blue-400">User Profile</Link></li>
              <li><Link to="/login" className="hover:text-blue-400">Sign In</Link></li>
              <li><Link to="/register" className="hover:text-blue-400">Create Account</Link></li>
            </ul>
          </div>

          <div>
            <h4 className="font-semibold uppercase text-xs text-white mb-3">Architecture</h4>
            <ul className="space-y-2 text-xs">
              <li className="flex items-center gap-2"><MapPin className="w-3.5 h-3.5 text-blue-400" /> Redis GEO Nearby Search</li>
              <li className="flex items-center gap-2"><Radio className="w-3.5 h-3.5 text-emerald-400" /> Live WebSocket Tracking</li>
              <li className="flex items-center gap-2"><ShieldCheck className="w-3.5 h-3.5 text-amber-400" /> Atomic 409 Conflict Guard</li>
              <li className="flex items-center gap-2"><Zap className="w-3.5 h-3.5 text-purple-400" /> Idempotent Ride Booking</li>
            </ul>
          </div>
        </div>

        <div className="border-t border-slate-900 mt-8 pt-6 flex flex-col sm:flex-row items-center justify-between text-xs gap-2">
          <p>&copy; {new Date().getFullYear()} RideFlow. Built with React, Vite &amp; Leaflet OpenStreetMap.</p>
          <p>FastAPI &middot; Redis GEO &middot; WebSockets</p>
        </div>
      </div>
    </footer>
  );
}
