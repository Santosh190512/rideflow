/** Smooth road-following route simulation helper for the 1-click Driver demo ride flow. */

import driversApi from "../api/drivers";
import ridesApi from "../api/rides";
import { interpolateRoute } from "./geo";
import { fetchRoadRoute, sampleWaypoints } from "./routing";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Drive smoothly along OSRM road waypoints from driver -> pickup -> drop (with fallback). */
export async function runRideSimulation({
  ride,
  getPos,
  setPos,
  setActiveRide,
  logEvent,
  isCancelled,
}) {
  const drivePath = async (start, end, steps) => {
    const route = await fetchRoadRoute(start, end);
    const waypoints = route.isFallback
      ? interpolateRoute(start, end, steps)
      : sampleWaypoints(route.points, steps);

    for (const point of waypoints) {
      if (isCancelled()) return false;
      setPos(point);
      await driversApi.sendLocation(point.lat, point.lng);
      await sleep(550);
    }
    return !isCancelled();
  };

  const pickup = { lat: ride.pickup_lat, lng: ride.pickup_lng };
  const drop = { lat: ride.drop_lat, lng: ride.drop_lng };
  let current = ride;

  if (current.status === "ACCEPTED") {
    logEvent("Driving along roads to pickup...");
    if (!(await drivePath(getPos(), pickup, 8))) return null;
    current = await ridesApi.arriveRide(current.id);
    setActiveRide(current);
    logEvent("Arrived at pickup!");
    await sleep(900);
  }
  if (isCancelled()) return null;

  if (current.status === "ARRIVED") {
    current = await ridesApi.startRide(current.id);
    setActiveRide(current);
    logEvent("Trip started — driving along roads to drop-off...");
  }
  if (!(await drivePath(getPos(), drop, 12))) return null;

  const completed = await ridesApi.completeRide(current.id);
  setActiveRide(null);
  logEvent(`Ride #${completed.id} COMPLETED! Final fare ₹${completed.final_fare || completed.estimated_fare}`);
  return completed;
}
