"""Strict Ride State Machine enforcing allowed lifecycle transitions."""

from app.rides.models import RideStatus

ALLOWED_TRANSITIONS: dict[RideStatus, frozenset[RideStatus]] = {
    RideStatus.REQUESTED: frozenset({RideStatus.ACCEPTED, RideStatus.CANCELLED}),
    RideStatus.ACCEPTED: frozenset({RideStatus.ARRIVED, RideStatus.CANCELLED}),
    RideStatus.ARRIVED: frozenset({RideStatus.IN_PROGRESS, RideStatus.CANCELLED}),
    RideStatus.IN_PROGRESS: frozenset({RideStatus.COMPLETED}),
    RideStatus.COMPLETED: frozenset(),
    RideStatus.CANCELLED: frozenset(),
}

ACTIVE_RIDE_STATUSES: frozenset[RideStatus] = frozenset(
    {
        RideStatus.REQUESTED,
        RideStatus.ACCEPTED,
        RideStatus.ARRIVED,
        RideStatus.IN_PROGRESS,
    }
)


class InvalidStateTransitionError(ValueError):
    """Raised when a ride attempts an unsupported status transition."""

    def __init__(self, current: RideStatus, target: RideStatus) -> None:
        self.current = current
        self.target = target
        super().__init__(
            f"Invalid ride state transition: {current.value} -> {target.value}."
        )


class RideStateMachine:
    """Validates ride lifecycle state transitions."""

    @staticmethod
    def can_transition(current: RideStatus, target: RideStatus) -> bool:
        """Return True if transitioning from current to target status is allowed."""
        return target in ALLOWED_TRANSITIONS[current]

    @staticmethod
    def validate_transition(current: RideStatus, target: RideStatus) -> None:
        """Raise InvalidStateTransitionError if the transition is not permitted."""
        if not RideStateMachine.can_transition(current, target):
            raise InvalidStateTransitionError(current, target)

    @staticmethod
    def allowed_next_states(current: RideStatus) -> list[RideStatus]:
        """Return the list of valid next statuses from the current state."""
        return sorted(ALLOWED_TRANSITIONS[current], key=lambda s: s.value)

    @staticmethod
    def is_terminal(status: RideStatus) -> bool:
        """Return True when no further state transitions are possible."""
        return len(ALLOWED_TRANSITIONS[status]) == 0
