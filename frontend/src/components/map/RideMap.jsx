/** Interactive Leaflet OpenStreetMap component with route auto-fit and live driver marker. */

import { useEffect, useRef } from "react";
import L from "leaflet";
import { DEFAULT_CENTER } from "../../utils/geo";

function makeBadgeIcon(label, className) {
  return L.divIcon({
    className: "rf-marker-wrapper",
    html: `<div class="rf-marker ${className}">${label}</div>`,
    iconSize: [34, 34],
    iconAnchor: [17, 17],
  });
}

const PICKUP_ICON = makeBadgeIcon("P", "rf-marker-pickup");
const DROP_ICON = makeBadgeIcon("D", "rf-marker-drop");
const DRIVER_ICON = makeBadgeIcon("🚗", "rf-marker-driver");
const NEARBY_ICON = makeBadgeIcon("🚕", "rf-marker-nearby");

export default function RideMap({
  pickup,
  drop,
  driverLocation,
  nearbyDrivers = [],
  onMapClick,
  hintText = "",
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const onClickRef = useRef(onMapClick);
  const layersRef = useRef({
    pickup: null,
    drop: null,
    driver: null,
    route: null,
    nearbyGroup: null,
  });

  useEffect(() => {
    onClickRef.current = onMapClick;
  }, [onMapClick]);

  // Initialize Leaflet map once on mount
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return undefined;

    const map = L.map(containerRef.current).setView([DEFAULT_CENTER.lat, DEFAULT_CENTER.lng], 13);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    layersRef.current.nearbyGroup = L.layerGroup().addTo(map);
    map.on("click", (event) => {
      if (onClickRef.current) {
        onClickRef.current({
          lat: Number(event.latlng.lat.toFixed(6)),
          lng: Number(event.latlng.lng.toFixed(6)),
        });
      }
    });
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Sync pickup, drop, dashed route polyline, and auto-fit map view
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const syncPin = (key, point, icon, fallbackTooltip) => {
      if (!point) {
        if (layersRef.current[key]) {
          layersRef.current[key].remove();
          layersRef.current[key] = null;
        }
        return;
      }
      const tooltip = point.label || fallbackTooltip;
      if (!layersRef.current[key]) {
        layersRef.current[key] = L.marker([point.lat, point.lng], { icon })
          .bindTooltip(tooltip, { direction: "top" })
          .addTo(map);
      } else {
        layersRef.current[key].setLatLng([point.lat, point.lng]).setTooltipContent(tooltip);
      }
    };

    syncPin("pickup", pickup, PICKUP_ICON, "Pickup");
    syncPin("drop", drop, DROP_ICON, "Drop-off");

    if (layersRef.current.route) {
      layersRef.current.route.remove();
      layersRef.current.route = null;
    }
    if (pickup && drop) {
      const bounds = [
        [pickup.lat, pickup.lng],
        [drop.lat, drop.lng],
      ];
      layersRef.current.route = L.polyline(bounds, {
        color: "#2563eb",
        weight: 4,
        dashArray: "8 6",
      }).addTo(map);
      map.fitBounds(bounds, { padding: [55, 55], maxZoom: 15 });
    } else if (pickup || drop) {
      const target = pickup || drop;
      map.panTo([target.lat, target.lng]);
    }
  }, [pickup?.lat, pickup?.lng, pickup?.label, drop?.lat, drop?.lng, drop?.label]);

  // Smoothly reposition active driver car marker on every live GPS ping
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (!driverLocation) {
      if (layersRef.current.driver) {
        layersRef.current.driver.remove();
        layersRef.current.driver = null;
      }
      return;
    }

    const pos = [driverLocation.lat, driverLocation.lng];
    if (!layersRef.current.driver) {
      layersRef.current.driver = L.marker(pos, { icon: DRIVER_ICON, zIndexOffset: 500 })
        .bindTooltip("Live Driver", { direction: "top" })
        .addTo(map);
    } else {
      layersRef.current.driver.setLatLng(pos);
    }
  }, [driverLocation]);

  // Render nearby available drivers before booking
  useEffect(() => {
    const group = layersRef.current.nearbyGroup;
    if (!group) return;
    group.clearLayers();
    nearbyDrivers.forEach((d) => {
      L.marker([d.lat, d.lng], { icon: NEARBY_ICON })
        .bindTooltip(`${d.full_name} (${d.vehicle_type}) • ${d.distance_km} km`)
        .addTo(group);
    });
  }, [nearbyDrivers]);

  return (
    <div className="relative rounded-2xl overflow-hidden border border-slate-200 shadow-sm bg-white min-h-[520px] lg:min-h-[640px]">
      {hintText && (
        <div className="absolute top-3 left-1/2 -translate-x-1/2 z-[1000] bg-slate-900/90 text-white text-xs font-medium px-4 py-1.5 rounded-full shadow-md pointer-events-none whitespace-nowrap">
          {hintText}
        </div>
      )}
      <div ref={containerRef} className="w-full h-full min-h-[520px] lg:min-h-[640px]" />
    </div>
  );
}
