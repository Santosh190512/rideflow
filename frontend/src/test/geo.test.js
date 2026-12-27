/** Unit tests for route interpolation, coordinate formatting, WS URLs, and API errors. */

import { describe, expect, it, vi } from "vitest";
import { buildWsUrl, formatApiError, formatCoords, interpolateRoute } from "../utils/geo";
import { formatShortAddress, searchLocations } from "../utils/geocode";

describe("geo utilities", () => {
  it("interpolates smooth waypoints ending at destination", () => {
    const start = { lat: 28.6, lng: 77.2 };
    const end = { lat: 28.7, lng: 77.3 };
    const points = interpolateRoute(start, end, 4);

    expect(points).toHaveLength(4);
    expect(points[0]).toEqual({ lat: 28.625, lng: 77.225 });
    expect(points[3]).toEqual({ lat: 28.7, lng: 77.3 });
  });

  it("returns only the destination when steps <= 1", () => {
    const start = { lat: 28.6, lng: 77.2 };
    const end = { lat: 28.65, lng: 77.25 };

    expect(interpolateRoute(start, end, 1)).toEqual([end]);
    expect(interpolateRoute(start, end, 0)).toEqual([end]);
  });

  it("formats coordinates cleanly", () => {
    expect(formatCoords(null)).toBe("Not selected");
    expect(formatCoords({ lat: 28.631512, lng: 77.216789 })).toBe("28.6315, 77.2168");
  });

  it("builds authenticated WebSocket URLs with a configured base", () => {
    const url = buildWsUrl("/ws/rides/42", "abc.123", "wss://api.rideflow.dev/");
    expect(url).toBe("wss://api.rideflow.dev/ws/rides/42?token=abc.123");
  });

  it("falls back to location protocol and host when WS base is blank", () => {
    const httpUrl = buildWsUrl("/ws/drivers/7", "tok+en", "", {
      protocol: "http:",
      host: "localhost:5173",
    });
    const httpsUrl = buildWsUrl("/ws/rides/9", "jwt123", "", {
      protocol: "https:",
      host: "rideflow.vercel.app",
    });

    expect(httpUrl).toBe("ws://localhost:5173/ws/drivers/7?token=tok%2Ben");
    expect(httpsUrl).toBe("wss://rideflow.vercel.app/ws/rides/9?token=jwt123");
  });

  it("formats 409 Conflict, 429 Rate Limit, and 422 validation errors", () => {
    expect(formatApiError(409, "Ride was already accepted by another driver.")).toBe(
      "Conflict (409): Ride was already accepted by another driver."
    );
    expect(formatApiError(429, "Too many requests.", "12")).toBe(
      "Rate limit reached (429): Too many requests. Retry after 12s."
    );
    expect(formatApiError(422, [{ msg: "Pickup and drop locations must be different." }])).toBe(
      "Pickup and drop locations must be different."
    );
  });

  it("formats short Nominatim addresses and maps search suggestions", async () => {
    expect(
      formatShortAddress({
        name: "India Gate",
        address: { city: "New Delhi", state: "Delhi" },
      })
    ).toBe("India Gate, New Delhi, Delhi");

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => [
        {
          place_id: 99,
          name: "Connaught Place",
          display_name: "Connaught Place, New Delhi, Delhi, India",
          lat: "28.631501",
          lon: "77.216702",
          address: { city: "New Delhi", state: "Delhi" },
        },
      ],
    });

    const results = await searchLocations("Connaught");
    expect(results).toEqual([
      {
        id: "99",
        label: "Connaught Place, New Delhi, Delhi",
        fullLabel: "Connaught Place, New Delhi, Delhi, India",
        lat: 28.631501,
        lng: 77.216702,
      },
    ]);
    fetchSpy.mockRestore();
  });
});
