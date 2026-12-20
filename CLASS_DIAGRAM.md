# RideFlow — Class Diagrams & System Design (LLD)

This document captures the core Low-Level Design (LLD) models, design patterns, state machine, and real-time infrastructure of **RideFlow**.

---

## 1. Domain Models & Relationships (ORM + SQL Schema)

```mermaid
classDiagram
    class UserRole {
        <<enumeration>>
        RIDER
        DRIVER
    }

    class VehicleType {
        <<enumeration>>
        MINI
        SEDAN
        SUV
    }

    class RideStatus {
        <<enumeration>>
        REQUESTED
        ACCEPTED
        ARRIVED
        IN_PROGRESS
        COMPLETED
        CANCELLED
    }

    class User {
        +int id
        +str email
        +str full_name
        +str phone
        +str password_hash
        +UserRole role
        +bool is_active
        +datetime created_at
    }

    class DriverProfile {
        +int id
        +int user_id
        +VehicleType vehicle_type
        +str vehicle_number
        +str vehicle_model
        +bool is_online
        +bool is_busy
        +float current_lat
        +float current_lng
        +datetime last_location_at
        +float rating
        +int total_trips
    }

    class Ride {
        +int id
        +int rider_id
        +int driver_id
        +float pickup_lat
        +float pickup_lng
        +str pickup_address
        +float drop_lat
        +float drop_lng
        +str drop_address
        +VehicleType vehicle_type
        +float distance_km
        +Decimal estimated_fare
        +Decimal final_fare
        +RideStatus status
        +str idempotency_key
        +int version
        +datetime created_at
        +datetime updated_at
    }

    User "1" --> "0..1" DriverProfile : owns
    User "1" --> "0..*" Ride : books as rider
    User "0..1" --> "0..*" Ride : drives as driver
    User --> UserRole
    DriverProfile --> VehicleType
    Ride --> VehicleType
    Ride --> RideStatus
```

**Composite B-Tree Indexes on `rides`:**
- `ix_rides_rider_created (rider_id, created_at)` — Fast rider trip history
- `ix_rides_driver_created (driver_id, created_at)` — Fast driver trip history
- `ix_rides_status_created (status, created_at)` — Fast open-ride discovery

---

## 2. LLD Fare Engine (Strategy + Factory Pattern)

```mermaid
classDiagram
    class FareEstimate {
        <<dataclass>>
        +float distance_km
        +int eta_minutes
        +VehicleType vehicle_type
        +str strategy_name
        +Decimal surge_multiplier
        +Decimal base_fare
        +Decimal distance_fare
        +Decimal time_fare
        +Decimal estimated_fare
    }

    class FareStrategy {
        <<abstract>>
        +str name
        +Decimal surge_multiplier
        +calculate(distance_km, eta_minutes, vehicle_type) FareEstimate
        #_build_estimate(distance_km, eta_minutes, vehicle_type) FareEstimate
    }

    class StandardFareStrategy {
        +name = "standard"
        +surge_multiplier = 1.00
        +calculate(distance_km, eta_minutes, vehicle_type) FareEstimate
    }

    class PeakSurgeFareStrategy {
        +name = "peak_surge"
        +surge_multiplier = 1.50
        +calculate(distance_km, eta_minutes, vehicle_type) FareEstimate
    }

    class FareStrategyFactory {
        +is_peak_hour(now) bool
        +create(is_peak, surge_multiplier, now) FareStrategy
    }

    FareStrategy <|-- StandardFareStrategy
    FareStrategy <|-- PeakSurgeFareStrategy
    FareStrategyFactory ..> FareStrategy : creates
    FareStrategy ..> FareEstimate : returns
```

---

## 3. Ride Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> REQUESTED : POST /api/v1/rides/
    REQUESTED --> ACCEPTED : POST /accept (FOR UPDATE lock)
    REQUESTED --> CANCELLED : POST /cancel

    ACCEPTED --> ARRIVED : POST /arrive
    ACCEPTED --> CANCELLED : POST /cancel (frees driver)

    ARRIVED --> IN_PROGRESS : POST /start
    ARRIVED --> CANCELLED : POST /cancel (frees driver)

    IN_PROGRESS --> COMPLETED : POST /complete (finalizes fare & frees driver)

    COMPLETED --> [*]
    CANCELLED --> [*]
```

---

## 4. Real-Time Hub & Protection Layer

```mermaid
classDiagram
    class ConnectionManager {
        -dict _channels
        -Redis _pubsub_redis
        -Task _pubsub_task
        -bool _pubsub_active
        +connect(channel, websocket)
        +disconnect(channel, websocket)
        +send_local(channel, payload)
        +publish(redis, channel, event, data)
        +start_pubsub(redis_url) bool
        +stop_pubsub()
    }

    class SlidingWindowRateLimiter {
        -dict _memory_windows
        +check(redis, key, max_requests, window_seconds) RateLimitResult
        -_check_redis(redis, key, max_requests, window_seconds, now)
        -_check_memory(key, max_requests, window_seconds, now)
        +reset_memory()
    }

    class SecurityHeadersMiddleware {
        +bool is_production
        +dispatch(request, call_next) Response
    }

    class RateLimitResult {
        <<dataclass>>
        +bool allowed
        +int limit
        +int remaining
        +int retry_after_seconds
    }

    SlidingWindowRateLimiter ..> RateLimitResult : returns
```

---

## 5. Concurrent Ride Claim Flow (Race Condition Prevention)

```mermaid
sequenceDiagram
    participant D1 as Driver 1
    participant D2 as Driver 2
    participant API as FastAPI /accept
    participant DB as PostgreSQL (ACID)

    par Concurrent Accept Requests
        D1->>API: POST /api/v1/rides/42/accept
        D2->>API: POST /api/v1/rides/42/accept
    end

    API->>DB: SELECT ... FROM driver_profiles FOR UPDATE (Driver 1)
    API->>DB: SELECT ... FROM rides WHERE id=42 FOR UPDATE (locks row)
    Note over DB: Driver 2 waits on row lock for Ride #42
    API->>DB: UPDATE rides SET status='ACCEPTED', driver_id=D1, version=2 WHERE version=1
    API->>DB: UPDATE driver_profiles SET is_busy=true WHERE user_id=D1
    API->>DB: COMMIT
    API-->>D1: 200 OK (ACCEPTED)

    Note over DB: Driver 2 acquires lock and sees status='ACCEPTED'
    API-->>D2: 409 Conflict (Invalid transition: ACCEPTED -> ACCEPTED)
```
