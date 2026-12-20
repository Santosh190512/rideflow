/** Ride API methods for fare estimation, booking, history, and lifecycle actions. */

import { apiRequest } from "./client";

export const ridesApi = {
  estimateFare: (payload) =>
    apiRequest("/api/v1/rides/estimate", { method: "POST", body: payload }),

  bookRide: (payload, idempotencyKey) =>
    apiRequest("/api/v1/rides/", {
      method: "POST",
      body: payload,
      headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {},
    }),

  getMyRides: () => apiRequest("/api/v1/rides/my"),
  getAvailableRides: () => apiRequest("/api/v1/rides/available"),
  acceptRide: (rideId) => apiRequest(`/api/v1/rides/${rideId}/accept`, { method: "POST" }),
  arriveRide: (rideId) => apiRequest(`/api/v1/rides/${rideId}/arrive`, { method: "POST" }),
  startRide: (rideId) => apiRequest(`/api/v1/rides/${rideId}/start`, { method: "POST" }),
  completeRide: (rideId) => apiRequest(`/api/v1/rides/${rideId}/complete`, { method: "POST" }),
  cancelRide: (rideId) => apiRequest(`/api/v1/rides/${rideId}/cancel`, { method: "POST" }),
};

export default ridesApi;
