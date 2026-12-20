/** Core HTTP and WebSocket client for the RideFlow FastAPI backend. */

import { buildWsUrl, formatApiError } from "../utils/geo";

export const TOKEN_KEY = "rideflow_token";
export const USER_KEY = "rideflow_user";

const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const WS_BASE = import.meta.env.VITE_WS_URL || "";

/** Send an authenticated JSON request and throw formatted errors (409/429/422). */
export async function apiRequest(path, { method = "GET", body = null, headers = {}, auth = true } = {}) {
  const reqHeaders = { ...headers };
  if (body !== null) {
    reqHeaders["Content-Type"] = "application/json";
  }
  if (auth) {
    const token = sessionStorage.getItem(TOKEN_KEY);
    if (token) reqHeaders.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers: reqHeaders,
    body: body !== null ? JSON.stringify(body) : undefined,
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const retryAfter = res.headers.get("Retry-After");
    const error = new Error(formatApiError(res.status, data.detail, retryAfter));
    error.status = res.status;
    error.retryAfter = retryAfter;
    throw error;
  }
  return data;
}

export const wsUrls = {
  ride: (rideId, token) => buildWsUrl(`/ws/rides/${rideId}`, token, WS_BASE),
  driver: (driverId, token) => buildWsUrl(`/ws/drivers/${driverId}`, token, WS_BASE),
};
