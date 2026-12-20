/** Authentication API methods for login, registration, and current user lookup. */

import { apiRequest } from "./client";

export const authApi = {
  register: (payload) =>
    apiRequest("/api/v1/auth/register", { method: "POST", body: payload, auth: false }),

  login: (payload) =>
    apiRequest("/api/v1/auth/login", { method: "POST", body: payload, auth: false }),

  getMe: () => apiRequest("/api/v1/auth/me"),
};

export default authApi;
