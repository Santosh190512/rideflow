/** Driver API methods for availability toggle, live GPS pings, and nearby search. */

import { apiRequest } from "./client";

export const driversApi = {
  setStatus: (payload) =>
    apiRequest("/api/v1/drivers/status", { method: "PATCH", body: payload }),

  sendLocation: (lat, lng) =>
    apiRequest("/api/v1/drivers/location", { method: "POST", body: { lat, lng } }),

  getNearby: (lat, lng, { radiusKm = 5, vehicleType = "" } = {}) => {
    const params = new URLSearchParams({
      lat: String(lat),
      lng: String(lng),
      radius_km: String(radiusKm),
    });
    if (vehicleType) params.set("vehicle_type", vehicleType);
    return apiRequest(`/api/v1/drivers/nearby?${params.toString()}`);
  },
};

export default driversApi;
