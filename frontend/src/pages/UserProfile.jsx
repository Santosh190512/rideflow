/** User profile page showing account details and driver vehicle stats. */

import { Link, useNavigate } from "react-router-dom";
import { Car, Clock, LogOut, Mail, Phone, Star, User } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import LoadingSpinner from "../components/common/LoadingSpinner";

export default function UserProfile() {
  const { user, loading, logout } = useAuth();
  const navigate = useNavigate();

  if (loading) return <LoadingSpinner message="Loading profile..." />;
  if (!user) return null;

  const profile = user.driver_profile;
  const consolePath = user.role === "DRIVER" ? "/driver" : "/rider";

  function handleSignOut() {
    logout();
    navigate("/");
  }

  return (
    <div className="space-y-8 pb-16 max-w-4xl mx-auto">
      <div className="flex items-center justify-between border-b border-slate-200 pb-5 gap-4">
        <div className="flex items-center gap-3.5">
          <div className="w-14 h-14 rounded-2xl bg-blue-600 text-white flex items-center justify-center font-bold text-xl">
            {(user.full_name || user.email || "U")[0].toUpperCase()}
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">{user.full_name}</h1>
            <p className="text-xs text-slate-500 font-mono">
              {user.email} &middot; {user.role}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={handleSignOut}
          className="inline-flex items-center gap-2 px-4 py-2 border border-rose-200 text-rose-600 rounded-xl text-xs font-semibold hover:bg-rose-50"
        >
          <LogOut className="w-4 h-4" />
          <span>Sign Out</span>
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white rounded-3xl border border-slate-200 p-6 space-y-4">
          <h2 className="font-bold text-slate-900 flex items-center gap-2">
            <User className="w-4 h-4 text-blue-600" />
            <span>Account Information</span>
          </h2>
          <div className="space-y-3 text-sm text-slate-700">
            <div className="flex items-center gap-2.5"><Mail className="w-4 h-4 text-slate-400" /><span>{user.email}</span></div>
            <div className="flex items-center gap-2.5"><Phone className="w-4 h-4 text-slate-400" /><span>{user.phone}</span></div>
            <div className="flex items-center gap-2.5">
              <Clock className="w-4 h-4 text-slate-400" />
              <span>Member since {new Date(user.created_at).toLocaleDateString()}</span>
            </div>
          </div>
          <div className="pt-2 flex gap-2">
            <Link to={consolePath} className="px-4 py-2 rounded-xl bg-blue-600 text-white text-xs font-semibold hover:bg-blue-700">
              Open {user.role === "DRIVER" ? "Driver Console" : "Rider Map"}
            </Link>
            <Link to="/rides" className="px-4 py-2 rounded-xl border border-slate-200 text-slate-700 text-xs font-semibold hover:bg-slate-50">
              Ride History
            </Link>
          </div>
        </div>

        {profile ? (
          <div className="bg-white rounded-3xl border border-slate-200 p-6 space-y-4">
            <h2 className="font-bold text-slate-900 flex items-center gap-2">
              <Car className="w-4 h-4 text-emerald-600" />
              <span>Driver Vehicle &amp; Stats</span>
            </h2>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <p className="text-slate-500">Vehicle</p>
                <p className="font-bold text-slate-900 mt-0.5">{profile.vehicle_model}</p>
                <p className="font-mono text-slate-600">{profile.vehicle_number}</p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <p className="text-slate-500">Tier &amp; Status</p>
                <p className="font-bold text-slate-900 mt-0.5">{profile.vehicle_type}</p>
                <p className={profile.is_online ? "text-emerald-700 font-semibold" : "text-slate-500"}>
                  {profile.is_online ? "ONLINE" : "OFFLINE"}
                </p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <p className="text-slate-500">Rating</p>
                <p className="font-bold text-slate-900 mt-0.5 flex items-center gap-1">
                  <Star className="w-3.5 h-3.5 fill-amber-400 text-amber-400" />
                  {Number(profile.rating).toFixed(1)}
                </p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <p className="text-slate-500">Completed Trips</p>
                <p className="font-bold font-mono text-slate-900 mt-0.5">{profile.total_trips}</p>
              </div>
            </div>
          </div>
        ) : (
          <div className="bg-white rounded-3xl border border-slate-200 p-6 flex flex-col justify-between space-y-4">
            <div className="space-y-2">
              <h2 className="font-bold text-slate-900">Session Isolation</h2>
              <p className="text-xs text-slate-600 leading-relaxed">
                Your JWT token is stored in <span className="font-mono font-semibold">sessionStorage</span>, so you can open a second browser tab and sign in as a Driver simultaneously for live side-by-side demos.
              </p>
            </div>
            <Link to="/rider" className="text-xs font-semibold text-blue-600 hover:underline">
              Book a ride on the live map &rarr;
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
