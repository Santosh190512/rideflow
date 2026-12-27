/** Component tests for shared UI, Rider status stepper, and Driver offer actions. */

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import DriverOffersCard from "../components/driver/DriverOffersCard";
import LocationSearchInput from "../components/rider/LocationSearchInput";
import RideStatusCard from "../components/rider/RideStatusCard";

describe("Common Components", () => {
  it("renders LoadingSpinner with status role and message", () => {
    render(<LoadingSpinner message="Loading rides..." />);
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(screen.getByText("Loading rides...")).toBeInTheDocument();
  });

  it("renders ErrorMessage and triggers onRetry callback", () => {
    const onRetry = vi.fn();
    render(<ErrorMessage title="Conflict Error" message="Already claimed" onRetry={onRetry} />);
    expect(screen.getByText("Conflict Error")).toBeInTheDocument();
    expect(screen.getByText("Already claimed")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});

describe("RideFlow Domain Cards", () => {
  it("renders RideStatusCard with driver details and hides cancel once IN_PROGRESS", () => {
    const { rerender } = render(
      <RideStatusCard
        ride={{ id: 12, status: "ACCEPTED", estimated_fare: "180.00" }}
        driverInfo={{ full_name: "Vikram Driver", vehicle_type: "SEDAN", vehicle_model: "Honda City", vehicle_number: "DL01RF2026", rating: 4.9 }}
        wsConnected
        busy={false}
        error=""
        onCancel={vi.fn()}
        onReset={vi.fn()}
      />
    );
    expect(screen.getByText("Ride #12")).toBeInTheDocument();
    expect(screen.getByText("Vikram Driver")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /cancel ride/i })).toBeInTheDocument();

    rerender(
      <RideStatusCard
        ride={{ id: 12, status: "IN_PROGRESS", estimated_fare: "180.00" }}
        driverInfo={null}
        wsConnected
        busy={false}
        error=""
        onCancel={vi.fn()}
        onReset={vi.fn()}
      />
    );
    expect(screen.queryByRole("button", { name: /cancel ride/i })).not.toBeInTheDocument();
  });

  it("triggers Accept and Accept & Simulate Ride on DriverOffersCard", () => {
    const onAccept = vi.fn();
    const onAcceptAndSimulate = vi.fn();
    render(
      <DriverOffersCard
        isOnline
        offers={[{ ride_id: 7, vehicle_type: "SEDAN", estimated_fare: "145.00", pickup_address: "CP", drop_address: "India Gate", distance_km: 3.1 }]}
        onRefresh={vi.fn()}
        onAccept={onAccept}
        onAcceptAndSimulate={onAcceptAndSimulate}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /accept & simulate ride/i }));
    expect(onAcceptAndSimulate).toHaveBeenCalledWith(7);

    fireEvent.click(screen.getByRole("button", { name: /^accept$/i }));
    expect(onAccept).toHaveBeenCalledWith(7);
  });

  it("shows live location suggestions while typing and selects a suggestion", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => [
        {
          place_id: 101,
          name: "India Gate",
          display_name: "India Gate, New Delhi, Delhi, India",
          lat: "28.6129",
          lon: "77.2295",
          address: { city: "New Delhi", state: "Delhi" },
        },
      ],
    });
    const onSelect = vi.fn();

    render(
      <LocationSearchInput
        label="Drop-off Destination (D)"
        placeholder="Search destination"
        value={null}
        isActive
        onFocusField={vi.fn()}
        onSelect={onSelect}
        onClear={vi.fn()}
      />
    );

    const input = screen.getByLabelText("Drop-off Destination (D)");
    fireEvent.change(input, { target: { value: "India Gate" } });

    const option = await screen.findByText("India Gate, New Delhi, Delhi");
    fireEvent.click(option);

    expect(onSelect).toHaveBeenCalledWith({
      lat: 28.6129,
      lng: 77.2295,
      label: "India Gate, New Delhi, Delhi",
    });
    fetchSpy.mockRestore();
  });
});
