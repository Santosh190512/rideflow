/** Auth context backed by sessionStorage so Rider and Driver tabs work side-by-side. */

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import authApi from "../api/auth";
import { TOKEN_KEY, USER_KEY } from "../api/client";

const AuthContext = createContext(null);

const DEMO_USERS = {
  RIDER: {
    email: "demo.rider@rideflow.dev",
    full_name: "Aarav Rider",
    phone: "+919811111101",
    password: "password123",
    role: "RIDER",
  },
  DRIVER: {
    email: "demo.driver@rideflow.dev",
    full_name: "Vikram Driver",
    phone: "+919811111102",
    password: "password123",
    role: "DRIVER",
    vehicle_type: "SEDAN",
    vehicle_number: "DL01RF2026",
    vehicle_model: "Honda City",
  },
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      return JSON.parse(sessionStorage.getItem(USER_KEY) || "null");
    } catch {
      return null;
    }
  });
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY));
  const [loading, setLoading] = useState(true);

  const saveSession = useCallback(({ access_token: jwt, user: userData }) => {
    sessionStorage.setItem(TOKEN_KEY, jwt);
    sessionStorage.setItem(USER_KEY, JSON.stringify(userData));
    setToken(jwt);
    setUser(userData);
    return userData;
  }, []);

  const logout = useCallback(() => {
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(USER_KEY);
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    let active = true;
    const savedToken = sessionStorage.getItem(TOKEN_KEY);
    if (!savedToken) {
      setLoading(false);
      return undefined;
    }
    authApi
      .getMe()
      .then((profile) => {
        if (!active) return;
        sessionStorage.setItem(USER_KEY, JSON.stringify(profile));
        setUser(profile);
      })
      .catch((err) => {
        if (err.status === 401) logout();
      })
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [logout]);

  const login = async (email, password) => saveSession(await authApi.login({ email, password }));
  const register = async (payload) => saveSession(await authApi.register(payload));

  const quickDemoLogin = async (targetRole) => {
    const demo = DEMO_USERS[targetRole];
    try {
      return saveSession(await authApi.login({ email: demo.email, password: demo.password }));
    } catch (loginErr) {
      if (loginErr.status !== 401) throw loginErr;
      return saveSession(await authApi.register(demo));
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: Boolean(user && token),
        loading,
        login,
        register,
        quickDemoLogin,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within an AuthProvider");
  return ctx;
}

export default AuthContext;
