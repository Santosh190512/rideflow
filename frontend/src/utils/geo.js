/** Geospatial helpers, WebSocket URL builder, and API error formatter. */

export const DEFAULT_CENTER = { lat: 28.6315, lng: 77.2167 };

export const DEMO_ROUTE = {
  pickup: { lat: 28.6315, lng: 77.2167, label: "Connaught Place" },
  drop: { lat: 28.6129, lng: 77.2295, label: "India Gate" },
  driverStart: { lat: 28.6375, lng: 77.2115 },
};

/** Generate evenly spaced GPS points from start to end for smooth car movement. */
export function interpolateRoute(start, end, steps = 8) {
  if (steps <= 1) {
    return [{ lat: end.lat, lng: end.lng }];
  }
  const points = [];
  for (let i = 1; i <= steps; i += 1) {
    const ratio = i / steps;
    points.push({
      lat: Number((start.lat + (end.lat - start.lat) * ratio).toFixed(6)),
      lng: Number((start.lng + (end.lng - start.lng) * ratio).toFixed(6)),
    });
  }
  return points;
}

/** Format latitude and longitude cleanly for UI display. */
export function formatCoords(point) {
  if (!point) return "Not selected";
  return `${point.lat.toFixed(4)}, ${point.lng.toFixed(4)}`;
}

/** Build a WebSocket URL for local proxy or configured production WS origin. */
export function buildWsUrl(path, token, configuredWsBase = "", locationObj = null) {
  const cleanBase = configuredWsBase.replace(/\/$/, "");
  const query = `?token=${encodeURIComponent(token)}`;
  if (cleanBase) {
    return `${cleanBase}${path}${query}`;
  }
  const loc = locationObj || window.location;
  const protocol = loc.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${loc.host}${path}${query}`;
}

/** Format backend HTTP errors cleanly, highlighting 409 Conflict and 429 Rate Limits. */
export function formatApiError(status, detail, retryAfter = null) {
  const rawMessage =
    typeof detail === "string"
      ? detail
      : Array.isArray(detail) && detail[0]?.msg
        ? detail[0].msg
        : `Request failed (${status})`;

  if (status === 409) {
    return `Conflict (409): ${rawMessage}`;
  }
  if (status === 429) {
    const waitHint = retryAfter ? ` Retry after ${retryAfter}s.` : "";
    return `Rate limit reached (429): ${rawMessage}${waitHint}`;
  }
  return rawMessage;
}
