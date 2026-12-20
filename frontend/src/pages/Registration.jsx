/** Account registration page with RIDER vs DRIVER role selector and vehicle fields. */

import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Car, Eye, EyeOff, Navigation, UserPlus } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import ErrorMessage from "../components/common/ErrorMessage";

const INPUT_CLS =
  "w-full px-3.5 py-2.5 text-sm bg-slate-50 rounded-xl border border-slate-200 focus:outline-none focus:border-blue-500 focus:bg-white";

export default function Registration() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [role, setRole] = useState("RIDER");
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    vehicle_type: "SEDAN",
    vehicle_number: "",
    vehicle_model: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const onChange = (e) => setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    if (form.password.length < 6) return setError("Password must be at least 6 characters long.");

    setLoading(true);
    try {
      const payload = {
        email: form.email.trim().toLowerCase(),
        full_name: form.full_name.trim(),
        phone: form.phone.trim(),
        password: form.password,
        role,
        ...(role === "DRIVER"
          ? {
              vehicle_type: form.vehicle_type,
              vehicle_number: form.vehicle_number.trim(),
              vehicle_model: form.vehicle_model.trim(),
            }
          : {}),
      };
      const user = await register(payload);
      navigate(user.role === "DRIVER" ? "/driver" : "/rider", { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="max-w-xl mx-auto py-10 px-4">
      <div className="bg-white rounded-3xl border border-slate-200 shadow-xl p-8 space-y-6">
        <div className="text-center space-y-2">
          <div className="w-12 h-12 bg-blue-50 text-blue-600 rounded-2xl flex items-center justify-center mx-auto">
            <UserPlus className="w-6 h-6" />
          </div>
          <h1 className="text-2xl font-bold text-slate-900">Create Your Account</h1>
          <p className="text-sm text-slate-500">Join RideFlow as a Rider or Driver</p>
        </div>

        <div className="grid grid-cols-2 gap-2 p-1 bg-slate-100 rounded-xl">
          {[
            { key: "RIDER", label: "Rider", icon: Navigation },
            { key: "DRIVER", label: "Driver", icon: Car },
          ].map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              type="button"
              onClick={() => setRole(key)}
              className={`py-2 rounded-lg text-sm font-semibold flex items-center justify-center gap-1.5 transition-all ${
                role === key ? "bg-white text-blue-700 shadow-sm" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{label}</span>
            </button>
          ))}
        </div>

        {error && <ErrorMessage title="Registration Error" message={error} />}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <input name="full_name" required value={form.full_name} onChange={onChange} placeholder="Full Name *" className={INPUT_CLS} />
            <input type="tel" name="phone" required value={form.phone} onChange={onChange} placeholder="Phone (+919876543210) *" className={INPUT_CLS} />
          </div>
          <input type="email" name="email" required value={form.email} onChange={onChange} placeholder="Email Address *" autoComplete="email" className={INPUT_CLS} />
          <div className="relative">
            <input
              type={showPassword ? "text" : "password"}
              name="password"
              required
              value={form.password}
              onChange={onChange}
              placeholder="Password (min 6 chars) *"
              autoComplete="new-password"
              className={`${INPUT_CLS} pr-10`}
            />
            <button
              type="button"
              onClick={() => setShowPassword(!showPassword)}
              className="absolute right-3 top-3 text-slate-400 hover:text-slate-600"
              tabIndex={-1}
            >
              {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
          </div>

          {role === "DRIVER" && (
            <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 space-y-3">
              <p className="text-xs font-bold uppercase text-slate-500">Vehicle Details</p>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <select name="vehicle_type" value={form.vehicle_type} onChange={onChange} className={INPUT_CLS}>
                  <option value="MINI">MINI</option>
                  <option value="SEDAN">SEDAN</option>
                  <option value="SUV">SUV</option>
                </select>
                <input name="vehicle_number" required value={form.vehicle_number} onChange={onChange} placeholder="Plate (DL01AB1234)" className={INPUT_CLS} />
                <input name="vehicle_model" required value={form.vehicle_model} onChange={onChange} placeholder="Model (Honda City)" className={INPUT_CLS} />
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-3 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-50"
          >
            <span>{loading ? "Creating Account..." : `Register as ${role}`}</span>
            {!loading && <ArrowRight className="w-4 h-4" />}
          </button>
        </form>

        <p className="pt-4 border-t border-slate-100 text-center text-xs text-slate-500">
          Already have an account?{" "}
          <Link to="/login" className="font-semibold text-blue-600 hover:underline">
            Log in
          </Link>
        </p>
      </div>
    </div>
  );
}
