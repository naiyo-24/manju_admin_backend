# Manju Admin Backend

FastAPI + Strawberry GraphQL backend for **Manju Medical**, backed by PostgreSQL, SQLAlchemy, Alembic, Redis, and WebSockets—supporting the Flutter Mobile App, Flutter Admin Panel (`Manju_Admin`), and Outdoor/Indoor Display Screens.

---

## Tech Stack

- **API Framework:** FastAPI & Uvicorn (REST + WebSockets)
- **GraphQL:** Strawberry GraphQL (`/graphql`)
- **Database & ORM:** PostgreSQL 15 (`psycopg2-binary`), SQLAlchemy 2.x, Alembic
- **Caching & Versioning:** Redis 7 (versioned cache keys for instant invalidation)
- **Authentication:** PyJWT (`HS256` Bearer tokens)
- **Files & PDFs:** `aiofiles`, `pypdf`, `reportlab`
- **Containerization:** Docker & Docker Compose (`backend`, `db`, `redis`, `pgadmin`, `redisinsight`)

---

## System Architecture

```mermaid
flowchart TB
    subgraph Clients
        APP["Mobile App (Flutter + Riverpod)"]
        ADMIN["Admin Panel (Flutter Web)"]
        SCREENS["Outdoor & Indoor TV Screens"]
    end

    subgraph Backend["FastAPI Backend (:8039)"]
        REST["REST Routers (/api/*)"]
        GQL["Strawberry GraphQL (/graphql)"]
        WS_USER["User WebSocket (/ws/user/{user_id})"]
        WS_ADMIN["Admin WebSocket (/ws/admin/medicine-orders)"]
        STATIC["Static Media (/uploads/*)"]
    end

    subgraph Data["Data & Cache"]
        PG[("PostgreSQL 15")]
        REDIS[("Redis 7 Cache")]
        DISK[("Local Volume ./uploads")]
    end

    APP -->|HTTP / GraphQL| REST
    APP -->|HTTP / GraphQL| GQL
    APP <-->|WSS Live Updates| WS_USER

    ADMIN -->|Admin REST / GraphQL| REST
    ADMIN -->|Admin GraphQL| GQL
    ADMIN <-->|WSS New Orders| WS_ADMIN

    SCREENS -->|Public REST| REST
    SCREENS -->|Media| STATIC

    REST --> PG
    GQL --> PG
    REST --> REDIS
    GQL --> REDIS
    REST --> DISK
    REST -.->|notify_user| WS_USER
    REST -.->|broadcast| WS_ADMIN
```

---

## Project Structure

```text
manju_admin_backend/
├── main.py                      # FastAPI entry point, CORS, startup schema sync, /uploads, routers & GraphQL
├── dependencies.py              # JWT verification, admin role checks & tenant access helpers
├── seed_admins.py               # Admin & tenant seeding helper (run manually when initializing)
├── docker-compose.yml           # Docker stack: backend, db, redis, pgadmin, redisinsight
├── Dockerfile                   # Python 3.11-slim container image
├── requirements.txt
├── alembic/                     # Database migrations
├── models/                      # SQLAlchemy ORM models
├── schemas/                     # Pydantic v2 request/response schemas
├── crud/                        # Database query & mutation helpers
├── routes/                      # REST & WebSocket routers
├── graphql_api/                 # Strawberry GraphQL schema, types, queries & mutations
├── utils/                       # Redis cache helpers & utilities
└── uploads/                     # Persisted media (avatars, doctors, banners, prescriptions, reports, screens)
```

---

## Setup & Installation

### 1. Environment Variables (`.env`)
Create a `.env` file in the project root (never commit `.env` or real credentials to version control):

```env
DB_USER=<your_db_user>
DB_PASSWORD=<your_db_password>
DB_HOST=localhost          # Overridden to "db" automatically in docker-compose.yml
DB_PORT=5432
DB_NAME=<your_db_name>

JWT_SECRET=<your_32_plus_char_random_secret>
REDIS_URL=redis://localhost:6379/0

PGADMIN_EMAIL=<your_pgadmin_email>
PGADMIN_PASSWORD=<your_pgadmin_password>
```

### 2. Run with Docker Compose (Recommended)

```bash
# Build and start all services (backend, Postgres, Redis, pgAdmin, RedisInsight)
docker compose up -d --build

# Run Alembic migrations
docker compose exec backend alembic upgrade head

# View logs
docker compose logs -f backend
```

**Service Ports (Local Dev):**
- **Backend API & Swagger UI:** `http://localhost:8039/docs`
- **GraphQL Playground:** `http://localhost:8039/graphql`
- **pgAdmin:** `http://localhost:8040`
- **RedisInsight:** `http://localhost:8041`

> **Note:** Source code is copied into the Docker image at build time (`COPY . .`). Whenever you pull or edit Python files, rebuild the `backend` service with `docker compose up -d --build backend`.

### 3. Run Locally Without Docker

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

---

## Authentication & Multi-Tenant Isolation

- **JWT Claims:** Access tokens are signed with `HS256` using `JWT_SECRET` and include `sub` (`user_id`), `role`, and `tenant_id`.
- **Bearer Auth:** Protected REST and GraphQL routes require `Authorization: Bearer <access_token>`.

```mermaid
flowchart LR
    REQ["Incoming Request + JWT"] --> AUTH{"Valid Admin JWT?"}
    AUTH -- No --> R401["401 / 403 Unauthorized"]
    AUTH -- Yes --> SCOPE{"Resource Type?"}
    SCOPE -- "Doctors / Outdoor / Indoor / Users" --> TENANT["Scoped to admin_user.tenant_id"]
    SCOPE -- "Appointments / Lab Bookings / Lab Catalog / Medicine Orders / Banners / Departments" --> GLOBAL["Global Admin Access (All Tenants)"]
```

- **Tenant-Scoped Admin Resources:** Doctors (`/api/admin/doctors/*`), Outdoor Screens (`/api/admin/outdoor/*`), Indoor Screens (`/api/admin/indoor/*`), and Customer lists (`/api/users`) are isolated by `admin_user.tenant_id`.
- **Global Admin Resources:** Appointments, Lab Bookings, Lab Catalog, Medicine Orders, Banners, and Doctor Departments are visible to all authenticated admins across tenants.
- **Mobile App Discovery:** Public/app queries such as GraphQL `getDoctors` and `GET /api/departments` return active records across tenants (excluding the internal `"Preferred"` fallback doctor).

---

## Real-Time WebSocket Architecture

The backend uses FastAPI WebSockets to eliminate polling and deliver instant updates between the Admin Panel and Mobile App.

### End-to-End WebSocket Flow

```mermaid
sequenceDiagram
    autonumber
    participant App as Mobile App (Riverpod)
    participant WS as /ws/user/{user_id}
    participant API as Admin REST Route
    participant DB as PostgreSQL
    participant AdminWS as /ws/admin/medicine-orders

    App->>WS: Connect wss://.../ws/user/{user_id}?token={jwt}
    WS->>WS: Verify JWT sub == user_id (else close 1008)
    WS-->>App: Connection Accepted

    loop Every 30s Heartbeat
        App->>WS: {"type": "ping"} or "ping"
        WS-->>App: {"type": "pong"}
    end

    Note over App,AdminWS: New Medicine Order Flow
    App->>API: POST /api/medicine-orders
    API->>DB: Insert MedicineOrder
    API->>AdminWS: Broadcast new_medicine_order to connected Admins

    Note over App,AdminWS: Admin Status / Document Update Flow
    API->>DB: Admin PATCH status / accept / upload-report / upload-prescription
    API->>WS: notify_user(user_id, {type, id, status})
    WS-->>App: Push JSON event immediately
    App->>App: Update Riverpod state or invalidate provider
```

### 1. User WebSocket (`routes/ws_user.py`)
- **Production URL:** `wss://<backend-domain>/ws/user/{user_id}?token={access_token}`
- **Local Docker URL:** `ws://localhost:8039/ws/user/{user_id}?token={access_token}`
- **Authentication:** Validates the JWT `token` query parameter and verifies `payload["sub"] == user_id`. Invalid, expired, or mismatched tokens are rejected with WebSocket close code **`1008` (Policy Violation)**.
- **Heartbeat:** Accepts `"ping"` or `{"type": "ping"}` and replies with `{"type": "pong"}` to keep mobile/proxy connections alive.
- **Event Payload Format:**
  ```json
  {
    "type": "medicine_order_updated | lab_booking_updated | appointment_updated",
    "id": "<record_uuid>",
    "status": "<new_status_or_DELETED>"
  }
  ```

#### Event Triggers

| Event `type` | Triggered By | Status Values |
|---|---|---|
| `appointment_updated` | `PATCH /api/appointments/{id}`<br>`PATCH /api/admin/appointments/{id}`<br>`POST /api/admin/appointments/{id}/upload-prescription`<br>`DELETE /api/admin/appointments/{id}` | `PENDING`, `CONFIRMED`, `COMPLETED`, `CANCELLED`, `"DELETED"` |
| `lab_booking_updated` | `PATCH /api/lab-bookings/{id}`<br>`PATCH /api/admin/lab-bookings/{id}`<br>`POST /api/admin/lab-bookings/{id}/upload-report`<br>`DELETE /api/admin/lab-bookings/{id}` | `PENDING`, `CONFIRMED`, `SAMPLE_COLLECTED`, `REPORT_READY`, `COMPLETED`, `CANCELLED`, `"DELETED"` |
| `medicine_order_updated` | `POST /api/admin/medicine-orders/{id}/accept`<br>`PATCH /api/admin/medicine-orders/{id}`<br>`DELETE /api/admin/medicine-orders/{id}` | `PENDING_CONFIRMATION`, `CONFIRMED`, `AGENT_ASSIGNED`, `OUT_FOR_DELIVERY`, `DELIVERED`, `CANCELLED`, `"DELETED"` |

### 2. Admin WebSocket (`routes/ws_medicine_orders.py`)
- **Endpoint:** `wss://<backend-domain>/ws/admin/medicine-orders?token={admin_access_token}`
- **Behavior:** Broadcasts newly created medicine orders (`new_medicine_order`) to all connected admin dashboard sessions in real time.

### 3. How `notify_user` Works Internally
1. **`UserConnectionManager`:** Maintains an in-memory map `Dict[str, List[WebSocket]]` keyed by `user_id` (allowing multiple devices per user) and automatically prunes dead sockets on send failure.
2. **Sync/Async Thread Bridge:** Because most FastAPI REST endpoints are synchronous (`def`) and run inside AnyIO's worker threadpool, `notify_user()` detects whether an event loop is running in the current thread:
   - Async route → schedules `loop.create_task(...)`
   - Sync route → dispatches onto the main event loop via `anyio.from_thread.run(...)`
3. **Best-Effort Delivery:** Socket errors are caught so a disconnected client never fails an HTTP database update.

### 4. Advantages & Disadvantages of This WebSocket Design

| Advantages | Disadvantages & Trade-offs |
|---|---|
| **Instant UX:** Status changes, prescriptions, and lab reports appear in milliseconds without manual refresh. | **Single-Process Memory:** `active_connections` lives in one Uvicorn worker's RAM. Scaling to multiple workers/replicas requires adding Redis Pub/Sub. |
| **Lower Load vs Polling:** Eliminates periodic `GET` polling timers from open mobile clients. | **Offline Gap:** Messages sent while the app is killed or backgrounded are not queued; the mobile client must refresh providers on `AppLifecycleState.resumed`. |
| **Lightweight Signals:** Sends small `{type, id, status}` events and lets existing REST/GraphQL providers fetch full objects safely. | **Connection Overhead:** Reverse proxies (Nginx/Cloudflare) drop idle sockets (~60–100s), requiring client heartbeats (`ping`/`pong`) and exponential-backoff reconnects. |

---

## Core Business Flows

### Medicine Order Acceptance & Delivery Workflow

```mermaid
stateDiagram-v2
    [*] --> PENDING_CONFIRMATION: User uploads prescription + phone
    PENDING_CONFIRMATION --> CONFIRMED: Admin accepts (/accept) - locks order to admin_id
    CONFIRMED --> AGENT_ASSIGNED: Accepting admin assigns delivery agent
    AGENT_ASSIGNED --> OUT_FOR_DELIVERY: Accepting admin dispatches order
    OUT_FOR_DELIVERY --> DELIVERED: Accepting admin marks delivered
    PENDING_CONFIRMATION --> CANCELLED: Cancelled
    CONFIRMED --> CANCELLED: Cancelled
```

Once an admin accepts a medicine order (`POST /api/admin/medicine-orders/{order_id}/accept`), `admin_id` is locked to that admin—other admins receive `409 Conflict` / `403 Forbidden` if they try to accept or modify it.

---

## API Endpoints Reference

### Auth (`/api/auth`)
- `POST /api/auth/send-otp` — Request OTP for mobile login
- `POST /api/auth/verify-otp` — Verify OTP & issue user JWT
- `POST /api/auth/admin-login` — Admin login with credentials, returning admin JWT

### Users / Customers (`/api/users`)
- `GET /api/users` — List customers in admin's tenant (`?search=`) *(Admin)*
- `POST /api/users/create` — Create customer *(Admin)*
- `GET /api/users/{user_id}`, `PATCH /api/users/{user_id}`, `DELETE /api/users/{user_id}`
- `POST /api/users/{user_id}/upload-avatar` — Upload profile picture
- `GET /api/users/{user_id}/upcoming-appointment`, `GET /api/users/{user_id}/appointments`
- `POST/PUT/DELETE /api/users/{user_id}/address...` — Manage saved addresses

### Doctor Departments & Doctors
- **Departments (`routes/doctor_department.py`):**
  - `GET /api/departments` — Public active departments (Redis cached)
  - `GET /api/admin/departments`, `POST /api/admin/departments`, `PATCH /api/admin/departments/{id}`, `DELETE /api/admin/departments/{id}` *(Admin)*
- **Doctors (`routes/doctor.py`):**
  - `GET /api/admin/doctors/`, `GET /api/admin/doctors/{doctor_id}`, `POST /api/admin/doctors/`, `PATCH /api/admin/doctors/{doctor_id}`, `DELETE /api/admin/doctors/{doctor_id}` *(Admin, tenant-scoped)*
  - `PATCH /api/admin/doctors/{doctor_id}/chamber` — Live toggle for `"BERABERI"`, `"RATANPUR"`, or `null` *(Admin)*
  - `POST /api/admin/doctors/{doctor_id}/upload-image` — Upload doctor photo *(Admin)*
  - Supports `department_id` (auto-syncs `specialty_key`), `qualification`, `hospitals`, `available_at` (`["RATANPUR", "BERABERI"]`), `chamber_location`, and `is_in_chamber`.

### Appointments (`/api`)
- `POST /api/appointments` — Book appointment (if `doctor_id` is `null`/omitted, auto-assigns the global `"Preferred"` doctor)
- `PATCH /api/appointments/{appointment_id}/cancel`
- `GET /api/appointments/{appointment_id}/download-prescription` — Serves original uploaded prescription file (`.png`/`.jpg`/`.webp`/`.pdf`) or generated PDF fallback
- `GET /api/admin/appointments/search` — Global paginated server-side search (`?q=&doctor_id=&status=&limit=&offset=`) *(Admin)*
- `PATCH /api/admin/appointments/{appointment_id}`, `POST /api/admin/appointments/{appointment_id}/upload-prescription`, `DELETE /api/admin/appointments/{appointment_id}` *(Admin)*

### Lab Catalog & Lab Bookings (`/api`)
- `GET /api/admin/lab-catalog/`, `POST /api/admin/lab-catalog/`, `POST /api/admin/lab-catalog/upload-csv`, `PATCH /api/admin/lab-catalog/{item_id}`, `DELETE /api/admin/lab-catalog/{item_id}` *(Admin)*
- `GET /api/admin/lab-tests/search` — Paginated lab catalog search (`?q=&type=&limit=&offset=`) *(Admin)*
- `GET /api/lab-bookings`, `POST /api/lab-bookings`, `PATCH /api/lab-bookings/{booking_id}/cancel`, `GET /api/lab-bookings/{booking_id}/receipt`
- `GET /api/admin/lab-bookings/search` — Global paginated search (`?q=&status=&limit=&offset=`) *(Admin)*
- `PATCH /api/admin/lab-bookings/{booking_id}`, `POST /api/admin/lab-bookings/{booking_id}/upload-report`, `DELETE /api/admin/lab-bookings/{booking_id}` *(Admin)*

### Medicine Orders (`/api`)
- `POST /api/medicine-orders`, `GET /api/medicine-orders` — Create/list user medicine orders
- `GET /api/admin/medicine-orders`, `GET /api/admin/medicine-orders/search` — Global list & paginated search (`?q=&status=&limit=&offset=`) *(Admin)*
- `POST /api/admin/medicine-orders/{order_id}/accept` — Claim/accept order *(Admin)*
- `PATCH /api/admin/medicine-orders/{order_id}`, `DELETE /api/admin/medicine-orders/{order_id}` *(Accepting Admin)*

### Banners, Stories, Testimonials & Notifications
- **Banners:** `GET /api/admin/banners/`, `POST /api/admin/banners/upload` (`file`, `title`, `is_active`), `PATCH /api/admin/banners/{banner_id}`, `DELETE /api/admin/banners/{banner_id}` *(Admin)*
- **Stories & Testimonials:** Public read + Admin CRUD & media upload endpoints
- **Notifications:** User & Admin notification endpoints (`routes/notification.py`)

### Outdoor & Indoor Display Screens
- **Outdoor:** Public `GET /api/outdoor/*` & Admin CRUD `/api/admin/outdoor/*` + `/api/admin/outdoor/lab-tests/search`
- **Indoor:** Public `GET /api/indoor/*` & Admin CRUD `/api/admin/indoor/*` + `/api/admin/indoor/lab-tests/search`

### GraphQL (`/graphql`)
- **Queries:** `getDoctors`, `getDoctorById`, `getLabCatalog`, `getLabItemById`, `getAppointment`, `getAdminPendingAppointments`, `getAdminAppointments`, `getLabBooking`, `getAdminPendingLabBookings`, `getAdminLabBookings`, `getActiveBanners`, `getActiveStories`
- **Mutations:** `bookAppointment`

---

## Performance & Caching

- **PostgreSQL `pg_trgm` GIN Indexes:** Created on startup (`main.py`) for fast `ILIKE '%...%'` searches on patient names, medicine order phones/names, and lab test titles/names across large tables.
- **Versioned Redis Keys:** `doctors`, `departments`, `outdoor`, `indoor`, and `banners:active` use Redis caching with automatic version bumping/invalidation on admin mutations.
