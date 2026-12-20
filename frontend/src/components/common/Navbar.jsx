/** Sticky top navigation bar matching the clean white-and-blue app shell. */

import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Car, Clock, LogOut, Menu, Navigation, Radio, User, X } from "lucide-react";
import { useAuth } from "../../context/AuthContext";

export default function Navbar() {
  const { user, isAuthenticated, logout } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  const dashboardPath = user?.role === "DRIVER" ? "/driver" : "/rider";
  const dashboardLabel = user?.role === "DRIVER" ? "Driver Console" : "Book a Ride";

  const navLinkCls = (path) =>
    `text-sm font-medium transition-colors ${
      pathname === path ? "text-blue-600 font-semibold" : "text-slate-600 hover:text-slate-900"
    }`;

  function handleLogout() {
    logout();
    setMenuOpen(false);
    navigate("/");
  }

  return (
    <header className="sticky top-0 z-40 bg-white/95 backdrop-blur-md border-b border-slate-200">
      <div className="bg-slate-900 text-slate-200 text-xs py-1.5 px-4 text-center flex items-center justify-center gap-2">
        <Radio className="w-3.5 h-3.5 text-emerald-400" />
        <span>
          Two-Tab Live Demo Ready &middot; Open <strong className="text-blue-300">Rider</strong> in Tab 1 &amp;{" "}
          <strong className="text-emerald-300">Driver</strong> in Tab 2 (<span className="font-mono">sessionStorage</span>)
        </span>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <Link to="/" onClick={() => setMenuOpen(false)} className="flex items-center gap-2 flex-shrink-0">
          <div className="w-9 h-9 rounded-xl bg-blue-600 flex items-center justify-center text-white">
            <Navigation className="w-5 h-5" />
          </div>
          <span className="text-xl font-bold text-slate-900">
            Ride<span className="text-blue-600">Flow</span>
          </span>
        </Link>

        <nav className="hidden md:flex items-center gap-6">
          <Link to="/" className={navLinkCls("/")}>Home</Link>
          {isAuthenticated ? (
            <>
              <Link to={dashboardPath} className={`flex items-center gap-1.5 ${navLinkCls(dashboardPath)}`}>
                <Car className="w-4 h-4" />
                <span>{dashboardLabel}</span>
              </Link>
              <Link to="/rides" className={`flex items-center gap-1.5 ${navLinkCls("/rides")}`}>
                <Clock className="w-4 h-4" />
                <span>Ride History</span>
              </Link>
              <Link to="/profile" className={`flex items-center gap-1.5 ${navLinkCls("/profile")}`}>
                <User className="w-4 h-4" />
                <span>{user?.full_name?.split(" ")[0] || "Profile"}</span>
                <span
                  className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                    user?.role === "DRIVER" ? "bg-emerald-100 text-emerald-800" : "bg-blue-100 text-blue-700"
                  }`}
                >
                  {user?.role}
                </span>
              </Link>
              <button
                type="button"
                onClick={handleLogout}
                title="Sign out"
                className="p-1.5 text-slate-500 hover:text-rose-600 rounded-lg hover:bg-slate-100"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </>
          ) : (
            <div className="flex items-center gap-3">
              <Link to="/login" className="text-sm font-semibold text-slate-700 hover:text-blue-600">Log in</Link>
              <Link to="/register" className="px-3.5 py-1.5 text-sm font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-lg">
                Sign up
              </Link>
            </div>
          )}
        </nav>

        <button
          type="button"
          onClick={() => setMenuOpen(!menuOpen)}
          aria-label="Toggle navigation menu"
          className="md:hidden p-2 text-slate-700"
        >
          {menuOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
        </button>
      </div>

      {menuOpen && (
        <div className="md:hidden border-t border-slate-200 bg-white px-4 py-4 space-y-2">
          <Link to="/" onClick={() => setMenuOpen(false)} className="block px-3 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-100">
            Home
          </Link>
          {isAuthenticated ? (
            <>
              <Link to={dashboardPath} onClick={() => setMenuOpen(false)} className="block px-3 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-100">
                {dashboardLabel}
              </Link>
              <Link to="/rides" onClick={() => setMenuOpen(false)} className="block px-3 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-100">
                Ride History
              </Link>
              <Link to="/profile" onClick={() => setMenuOpen(false)} className="block px-3 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-100">
                Profile ({user?.role})
              </Link>
              <button type="button" onClick={handleLogout} className="w-full text-left px-3 py-2 rounded-lg text-sm font-medium text-rose-600 hover:bg-rose-50">
                Sign Out
              </button>
            </>
          ) : (
            <div className="grid grid-cols-2 gap-2 pt-2">
              <Link to="/login" onClick={() => setMenuOpen(false)} className="text-center py-2 border border-slate-300 rounded-lg text-sm font-semibold">
                Log In
              </Link>
              <Link to="/register" onClick={() => setMenuOpen(false)} className="text-center py-2 bg-blue-600 text-white rounded-lg text-sm font-semibold">
                Sign Up
              </Link>
            </div>
          )}
        </div>
      )}
    </header>
  );
}
