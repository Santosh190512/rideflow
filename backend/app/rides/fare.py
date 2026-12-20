"""LLD Fare Engine using Strategy and Factory patterns with Haversine distance."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from app.common.geo import estimate_eta_minutes, haversine_km
from app.drivers.models import VehicleType

BASE_FARE = Decimal("40.00")
RATE_PER_KM = Decimal("12.00")
RATE_PER_MINUTE = Decimal("2.00")
MIN_FARE = Decimal("50.00")

VEHICLE_MULTIPLIERS: dict[VehicleType, Decimal] = {
    VehicleType.MINI: Decimal("1.0"),
    VehicleType.SEDAN: Decimal("1.3"),
    VehicleType.SUV: Decimal("1.6"),
}

# Peak commute windows (hour ranges in 24h format, end exclusive)
PEAK_HOUR_WINDOWS: tuple[tuple[int, int], ...] = ((8, 11), (17, 21))


def _money(amount: Decimal) -> Decimal:
    """Round a Decimal currency value to two decimal places."""
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class FareEstimate:
    """Calculated fare breakdown for a requested ride route."""

    distance_km: float
    eta_minutes: int
    vehicle_type: VehicleType
    strategy_name: str
    surge_multiplier: Decimal
    base_fare: Decimal
    distance_fare: Decimal
    time_fare: Decimal
    estimated_fare: Decimal


class FareStrategy(ABC):
    """Abstract pricing strategy for calculating ride fares."""

    name: str
    surge_multiplier: Decimal

    @abstractmethod
    def calculate(
        self,
        distance_km: float,
        eta_minutes: int,
        vehicle_type: VehicleType,
    ) -> FareEstimate:
        """Return a FareEstimate for the given distance, ETA, and vehicle tier."""

    def _build_estimate(
        self,
        distance_km: float,
        eta_minutes: int,
        vehicle_type: VehicleType,
    ) -> FareEstimate:
        """Compute itemized fare using vehicle tier and active surge multiplier."""
        vehicle_mult = VEHICLE_MULTIPLIERS[vehicle_type]
        base = _money(BASE_FARE * vehicle_mult)
        dist_fare = _money(Decimal(str(distance_km)) * RATE_PER_KM * vehicle_mult)
        time_fare = _money(Decimal(eta_minutes) * RATE_PER_MINUTE * vehicle_mult)

        subtotal = (base + dist_fare + time_fare) * self.surge_multiplier
        total = max(MIN_FARE, _money(subtotal))
        return FareEstimate(
            distance_km=round(distance_km, 2),
            eta_minutes=eta_minutes,
            vehicle_type=vehicle_type,
            strategy_name=self.name,
            surge_multiplier=_money(self.surge_multiplier),
            base_fare=base,
            distance_fare=dist_fare,
            time_fare=time_fare,
            estimated_fare=total,
        )


class StandardFareStrategy(FareStrategy):
    """Normal off-peak pricing strategy with 1.0x surge multiplier."""

    name = "standard"
    surge_multiplier = Decimal("1.00")

    def calculate(
        self,
        distance_km: float,
        eta_minutes: int,
        vehicle_type: VehicleType,
    ) -> FareEstimate:
        """Calculate standard fare without surge pricing."""
        return self._build_estimate(distance_km, eta_minutes, vehicle_type)


class PeakSurgeFareStrategy(FareStrategy):
    """Peak-hour pricing strategy applying a surge multiplier (default 1.5x)."""

    name = "peak_surge"

    def __init__(self, surge_multiplier: Decimal = Decimal("1.50")) -> None:
        if surge_multiplier < Decimal("1.00"):
            raise ValueError("Surge multiplier must be at least 1.00.")
        self.surge_multiplier = surge_multiplier

    def calculate(
        self,
        distance_km: float,
        eta_minutes: int,
        vehicle_type: VehicleType,
    ) -> FareEstimate:
        """Calculate surge-adjusted fare for high-demand peak hours."""
        return self._build_estimate(distance_km, eta_minutes, vehicle_type)


class FareStrategyFactory:
    """Factory that selects the appropriate FareStrategy based on peak demand."""

    @staticmethod
    def is_peak_hour(now: datetime | None = None) -> bool:
        """Return True if the given UTC timestamp falls inside a peak window."""
        current = now or datetime.now(timezone.utc)
        return any(start <= current.hour < end for start, end in PEAK_HOUR_WINDOWS)

    @classmethod
    def create(
        cls,
        is_peak: bool | None = None,
        surge_multiplier: Decimal = Decimal("1.50"),
        now: datetime | None = None,
    ) -> FareStrategy:
        """Instantiate PeakSurgeFareStrategy during peak demand, else Standard."""
        use_peak = cls.is_peak_hour(now) if is_peak is None else is_peak
        if use_peak:
            return PeakSurgeFareStrategy(surge_multiplier=surge_multiplier)
        return StandardFareStrategy()


def estimate_ride_fare(
    pickup_lat: float,
    pickup_lng: float,
    drop_lat: float,
    drop_lng: float,
    vehicle_type: VehicleType,
    is_peak: bool | None = None,
    surge_multiplier: Decimal = Decimal("1.50"),
) -> FareEstimate:
    """Compute Haversine distance, ETA, and fare estimate for a trip."""
    distance_km = round(haversine_km(pickup_lat, pickup_lng, drop_lat, drop_lng), 2)
    eta_minutes = estimate_eta_minutes(distance_km)
    strategy = FareStrategyFactory.create(
        is_peak=is_peak,
        surge_multiplier=surge_multiplier,
    )
    return strategy.calculate(distance_km, eta_minutes, vehicle_type)
