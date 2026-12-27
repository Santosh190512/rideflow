/** OpenStreetMap Nominatim helpers for location autocomplete and reverse geocoding. */

const NOMINATIM_BASE = "https://nominatim.openstreetmap.org";

/** Build a short readable label from a Nominatim search or reverse-geocode result. */
export function formatShortAddress(item) {
  if (!item) return "";
  const addr = item.address || {};
  const parts = [
    item.name || addr.road || addr.suburb || addr.neighbourhood,
    addr.suburb && addr.suburb !== item.name ? addr.suburb : addr.city || addr.town || addr.village,
    addr.state,
  ].filter(Boolean);

  if (parts.length > 0) {
    return [...new Set(parts)].slice(0, 3).join(", ");
  }
  return (item.display_name || "").split(",").slice(0, 3).map((s) => s.trim()).join(", ");
}

/** Search matching locations for autocomplete suggestions using Nominatim. */
export async function searchLocations(query, { signal, limit = 5 } = {}) {
  const clean = query.trim();
  if (clean.length < 2) return [];

  const params = new URLSearchParams({
    q: clean,
    format: "json",
    addressdetails: "1",
    limit: String(limit),
  });

  const res = await fetch(`${NOMINATIM_BASE}/search?${params.toString()}`, {
    signal,
    headers: { Accept: "application/json" },
  });
  if (!res.ok) return [];

  const rows = await res.json();
  return rows.map((item) => ({
    id: String(item.place_id),
    label: formatShortAddress(item),
    fullLabel: item.display_name || formatShortAddress(item),
    lat: Number(Number(item.lat).toFixed(6)),
    lng: Number(Number(item.lon).toFixed(6)),
  }));
}

/** Resolve a readable place name for map-clicked coordinates (best-effort). */
export async function reverseGeocode(lat, lng) {
  try {
    const params = new URLSearchParams({
      lat: String(lat),
      lon: String(lng),
      format: "json",
      addressdetails: "1",
    });
    const res = await fetch(`${NOMINATIM_BASE}/reverse?${params.toString()}`, {
      headers: { Accept: "application/json" },
    });
    if (!res.ok) return null;
    const data = await res.json();
    return formatShortAddress(data) || null;
  } catch {
    return null;
  }
}
