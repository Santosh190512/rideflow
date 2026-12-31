/** OSRM road routing helper with graceful straight-line fallback and waypoint sampling. */

const OSRM_BASE = "https://router.project-osrm.org/route/v1/driving";

/** Fetch driving route coordinates along real roads from OSRM (lng,lat -> {lat,lng}). */
export async function fetchRoadRoute(start, end, { signal } = {}) {
  const fallback = {
    points: [
      { lat: start.lat, lng: start.lng },
      { lat: end.lat, lng: end.lng },
    ],
    distanceKm: null,
    durationMin: null,
    isFallback: true,
  };

  try {
    const coords = `${start.lng},${start.lat};${end.lng},${end.lat}`;
    const url = `${OSRM_BASE}/${coords}?overview=full&geometries=geojson`;
    const res = await fetch(url, { signal, headers: { Accept: "application/json" } });
    if (!res.ok) return fallback;

    const data = await res.json();
    const route = data?.routes?.[0];
    const rawCoords = route?.geometry?.coordinates;
    if (!Array.isArray(rawCoords) || rawCoords.length < 2) return fallback;

    const points = rawCoords.map(([lng, lat]) => ({
      lat: Number(Number(lat).toFixed(6)),
      lng: Number(Number(lng).toFixed(6)),
    }));

    return {
      points,
      distanceKm: route.distance != null ? Number((route.distance / 1000).toFixed(2)) : null,
      durationMin: route.duration != null ? Math.max(1, Math.round(route.duration / 60)) : null,
      isFallback: false,
    };
  } catch (err) {
    if (err.name === "AbortError") throw err;
    return fallback;
  }
}

/** Downsample a dense road polyline into N evenly spaced GPS points ending at destination. */
export function sampleWaypoints(points, maxSteps = 10) {
  if (!Array.isArray(points) || points.length === 0) return [];
  if (points.length <= maxSteps) return points.slice(1);

  const sampled = [];
  const lastIdx = points.length - 1;
  for (let i = 1; i <= maxSteps; i += 1) {
    const idx = Math.round((i / maxSteps) * lastIdx);
    sampled.push(points[idx]);
  }
  return sampled;
}
