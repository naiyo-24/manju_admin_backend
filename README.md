# Manju Admin Backend

FastAPI + Strawberry GraphQL backend for **Manju Medical**, backed by PostgreSQL and SQLAlchemy, with JWT authentication and multi-tenant isolation.

---

## Tech Stack

- **Framework:** FastAPI & Uvicorn
- **GraphQL:** Strawberry GraphQL (`/graphql`)
- **Database & ORM:** PostgreSQL (`psycopg2-binary`), SQLAlchemy, Alembic
- **Auth:** PyJWT (`HS256` Bearer tokens)
- **Files & PDFs:** `aiofiles`, `pypdf`, `reportlab`

---

## Project Structure

```text
manju_admin_backend/
├── main.py                  # FastAPI app entry point, CORS, static /uploads, routers & GraphQL
├── dependencies.py          # JWT verification, admin role & tenant/user access helpers
├── seed_admins.py           # Seeds admin accounts with tenant_ids and backfills null tenants
├── requirements.txt
├── models/                  # SQLAlchemy models (User, Doctor, LabCatalog, Appointment, LabBooking, Testimonial, OTPStore)
├── schemas/                 # Pydantic request/response schemas
├── crud/                    # Database CRUD helpers
├── routes/                  # REST API routers
├── graphql_api/             # Strawberry GraphQL schema, types, queries, and mutations
└── uploads/                 # Local storage for avatars, doctor photos, prescriptions, reports, testimonials
```

---

## Setup & Installation

### 1. Configure Environment Variables
Create or update `.env` in the project root:

```env
DB_USER=shamim
DB_PASSWORD=postgres
DB_HOST=localhost
DB_PORT=5432
DB_NAME=manju_admin
JWT_SECRET=change-this-to-a-32-char-secret-key-1234
```

### 2. Create Virtual Environment & Install Dependencies
```zsh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Seed Admin Accounts & Start the Server
```zsh
source .venv/bin/activate
python seed_admins.py
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

On startup, `main.py` creates any missing tables via `Base.metadata.create_all(bind=engine)` and serves:
- **Swagger UI:** `http://localhost:8000/docs`
- **GraphQL Playground:** `http://localhost:8000/graphql`

---

## Authentication & Multi-Tenant Isolation

- **JWT Claims:** Tokens include `sub` (`user_id`) and `tenant_id`.
- **Route Protection:** Protected REST and GraphQL endpoints derive `user_id`, `role`, and `tenant_id` from the verified Bearer token (`Authorization: Bearer <token>`).
- **Tenant Isolation:** Admin queries and mutations are strictly scoped to the authenticated admin's `tenant_id`. Cross-tenant access returns `403 Forbidden`.
- **Patient Isolation:** Non-admin users can only view/modify their own profile, addresses, appointments, and lab bookings.

### Seeded Admin Accounts (`seed_admins.py`)
| Email | Password | Role | Tenant ID |
| --- | --- | --- | --- |
| `manju_admin` | `password` | `ADMIN` | `11111111-1111-1111-1111-111111111111` |
| `test_admin` | `test1234` | `ADMIN` | `22222222-2222-2222-2222-222222222222` |

---

## API Endpoints

### Auth (`/api/auth`)
- `POST /api/auth/send-otp` — Send OTP
- `POST /api/auth/verify-otp` — Verify OTP & issue JWT
- `POST /api/auth/admin-login` — Admin login with `{ "email", "password" }`

### Users / Customers (`/api/users`)
- `GET /api/users` — List customers in admin's tenant (`?search=...`) *(Admin)*
- `POST /api/users/create` — Create customer in admin's tenant *(Admin)*
- `GET /api/users/{user_id}` — Get customer/user profile *(Owner or Tenant Admin)*
- `PATCH /api/users/{user_id}` — Update profile *(Owner or Tenant Admin)*
- `POST /api/users/{user_id}/upload-avatar` — Upload profile image *(Owner or Tenant Admin)*
- `GET /api/users/{user_id}/upcoming-appointment` — Next upcoming appointment *(Owner or Tenant Admin)*
- `GET /api/users/{user_id}/appointments` — Appointment history *(Owner or Tenant Admin)*
- `POST /api/users/{user_id}/address`, `PUT /api/users/{user_id}/address/{address_id}`, `DELETE /api/users/{user_id}/address/{address_id}` — Manage saved addresses *(Owner or Tenant Admin)*
- `DELETE /api/users/{user_id}` — Delete customer *(Admin)*

### Doctors (`/api/admin/doctors`) *(Admin)*
- `GET /api/admin/doctors/` & `GET /api/admin/doctors/{doctor_id}`
- `POST /api/admin/doctors/`
- `POST /api/admin/doctors/{doctor_id}/upload-image`
- `PATCH /api/admin/doctors/{doctor_id}`
- `DELETE /api/admin/doctors/{doctor_id}`

### Lab Catalog (`/api/admin/lab-catalog`) *(Admin)*
- `GET /api/admin/lab-catalog/` & `GET /api/admin/lab-catalog/{item_id}`
- `POST /api/admin/lab-catalog/`
- `POST /api/admin/lab-catalog/upload-csv` — Bulk CSV import
- `PATCH /api/admin/lab-catalog/{item_id}`
- `DELETE /api/admin/lab-catalog/{item_id}`

### Appointments (`/api`)
- `POST /api/appointments` — Book appointment *(Auth)*
- `PATCH /api/appointments/{appointment_id}/cancel` — Cancel appointment *(Owner or Tenant Admin)*
- `GET /api/appointments/{appointment_id}/download-prescription` — Download PDF prescription *(Owner or Tenant Admin)*
- `PATCH /api/admin/appointments/{appointment_id}` — Update appointment *(Admin)*
- `POST /api/admin/appointments/{appointment_id}/upload-prescription` — Upload prescription file *(Admin)*
- `DELETE /api/admin/appointments/{appointment_id}` — Delete appointment *(Admin)*

### Lab Bookings (`/api`)
- `GET /api/lab-bookings` — List logged-in user's lab bookings *(Auth)*
- `POST /api/lab-bookings` — Create lab booking *(Auth)*
- `PATCH /api/lab-bookings/{booking_id}/cancel` — Cancel booking *(Owner or Tenant Admin)*
- `GET /api/lab-bookings/{booking_id}/receipt` — Download PDF receipt *(Owner or Tenant Admin)*
- `PATCH /api/admin/lab-bookings/{booking_id}` — Update status, `preferred_date`, `form_details`, `item_ids`, `agent_id`, `admin_notes` *(Admin)*
- `POST /api/admin/lab-bookings/{booking_id}/upload-report` — Upload lab report *(Admin)*
- `DELETE /api/admin/lab-bookings/{booking_id}` — Permanently delete lab booking *(Admin)*

### Testimonials
- `GET /api/testimonials` — Public active testimonials (supports optional `?tenant_id=...`)
- `GET /api/admin/testimonials/` — List all testimonials in tenant *(Admin)*
- `POST /api/admin/testimonials/` — Create testimonial *(Admin)*
- `POST /api/admin/testimonials/{testimonial_id}/upload-image` — Upload testimonial image *(Admin)*
- `PATCH /api/admin/testimonials/{testimonial_id}` — Update testimonial *(Admin)*
- `DELETE /api/admin/testimonials/{testimonial_id}` — Delete testimonial *(Admin)*

### GraphQL (`/graphql`)
- **Queries:** `getDoctors`, `getDoctorById`, `getLabCatalog`, `getLabItemById`, `getAppointment`, `getAdminPendingAppointments`, `getAdminAppointments`, `getLabBooking`, `getAdminPendingLabBookings`, `getAdminLabBookings`
- **Mutations:** `bookAppointment`
# Real-Time WebSocket Architecture (`manju_admin_backend`)

This document explains the end-to-end real-time update architecture used to push live status changes for **Doctor Appointments**, **Lab Bookings & Reports**, and **Medicine Orders** from the Admin Panel to the Flutter Mobile App.

---

## 1. End-to-End Flow

```
Admin Panel (Flutter Web)
   │  PATCH / POST / DELETE (e.g. update status, upload report/prescription, accept order)
   ▼
FastAPI Backend (routes/appointment.py, routes/lab_booking.py, routes/medicine_order.py)
   │  1. Validates admin JWT & updates PostgreSQL
   │  2. Calls notify_user(user_id, { "type": ..., "id": ..., "status": ... })
   ▼
UserConnectionManager (routes/ws_user.py)
   │  Looks up active WebSocket(s) for user_id
   │  Pushes JSON event over /ws/user/{user_id}
   ▼
Flutter Mobile App (WebSocketService -> Riverpod Providers)
   │  Receives event -> updates state or invalidates provider
   ▼
UI updates immediately (Appointments, Lab Bookings, Medicine Orders)
```

---

## 2. Backend WebSocket Contract

### User WebSocket Endpoint
- **Production URL:** `wss://manjuadminbackend.manjumedicalstores.com/ws/user/{user_id}?token={access_token}`
- **Local Docker Dev URL:** `ws://localhost:8039/ws/user/{user_id}?token={access_token}`
- **Implementation:** `routes/ws_user.py`

### Authentication
- The `token` query parameter must be a valid JWT signed with the backend's `SECRET_KEY` (`HS256`).
- The decoded JWT `sub` claim **must match** the `{user_id}` path parameter.
- If the token is missing, expired, invalid, or belongs to a different user, the server closes the connection with WebSocket code **`1008` (Policy Violation)**.

### Heartbeat (Ping / Pong)
- To keep idle connections alive through NATs, mobile carriers, and reverse proxies, the client can send either:
  - Plain text: `"ping"`
  - JSON string: `{"type": "ping"}`
- The server responds immediately with:
  ```json
  { "type": "pong" }
  ```

### Event Payloads Sent by Server
All real-time status events follow this JSON shape:
```json
{
  "type": "medicine_order_updated | lab_booking_updated | appointment_updated",
  "id": "<record_uuid>",
  "status": "<new_status_or_DELETED>"
}
```

#### Event Triggers by Domain

| Event `type` | Triggered By (Backend Routes) | Possible `status` Values |
|---|---|---|
| `appointment_updated` | `PATCH /api/appointments/{appointment_id}`<br>`PATCH /api/admin/appointments/{appointment_id}`<br>`POST /api/admin/appointments/{appointment_id}/upload-prescription`<br>`DELETE /api/admin/appointments/{appointment_id}` | `PENDING`, `CONFIRMED`, `COMPLETED`, `CANCELLED`, or `"DELETED"` |
| `lab_booking_updated` | `PATCH /api/lab-bookings/{booking_id}`<br>`PATCH /api/admin/lab-bookings/{booking_id}`<br>`POST /api/admin/lab-bookings/{booking_id}/upload-report`<br>`DELETE /api/admin/lab-bookings/{booking_id}` | `PENDING`, `CONFIRMED`, `SAMPLE_COLLECTED`, `REPORT_READY`, `COMPLETED`, `CANCELLED`, or `"DELETED"` |
| `medicine_order_updated` | `POST /api/admin/medicine-orders/{order_id}/accept`<br>`PATCH /api/admin/medicine-orders/{order_id}`<br>`DELETE /api/admin/medicine-orders/{order_id}` | `PENDING_CONFIRMATION`, `CONFIRMED`, `AGENT_ASSIGNED`, `OUT_FOR_DELIVERY`, `DELIVERED`, `CANCELLED`, or `"DELETED"` |

> **Note:** On `upload-report` and `upload-prescription`, the backend updates the record (including `report_url` / `prescription_url` and status) and emits the corresponding `*_updated` event so the mobile app refreshes and immediately sees the downloadable document.

### Admin WebSocket Endpoint (Already Active)
- **URL:** `wss://manjuadminbackend.manjumedicalstores.com/ws/admin/medicine-orders?token={admin_access_token}`
- **Implementation:** `routes/ws_medicine_orders.py`
- Broadcasts `new_medicine_order` events to connected Admin Panel sessions when a mobile user places a new medicine order.

---

## 3. How It Works Internally

1. **Connection Registry (`UserConnectionManager`):**
   - Stores `active_connections: Dict[str, List[WebSocket]]` in memory.
   - Supporting a `List[WebSocket]` per `user_id` allows a user logged in on multiple devices (or briefly overlapping during a reconnect) to receive updates on all active sockets.
   - Dead/broken sockets encountered during `send_json` are automatically pruned.

2. **Sync/Async Bridge (`notify_user`):**
   - Most FastAPI REST routes in this codebase are synchronous (`def`), so FastAPI executes them in an AnyIO worker threadpool rather than directly on the `asyncio` event loop.
   - `notify_user(user_id, message)` checks whether an event loop is running in the current thread:
     - If **async** (`asyncio.get_running_loop()` succeeds): schedules `loop.create_task(...)`.
     - If **sync** (worker thread): calls `anyio.from_thread.run(user_ws_manager.send_to_user, uid, message)` to safely dispatch onto the main event loop.
   - Delivery is **best-effort**: if the user has no open socket or a socket fails, the HTTP API call still succeeds without raising an error.

3. **Mobile Client Lifecycle (Riverpod):**
   - `websocket_provider.dart` watches `authProvider` so the socket connects automatically on login and closes cleanly on logout.
   - `AppLifecycleState.paused` disconnects the socket to conserve battery/data; `AppLifecycleState.resumed` reconnects and triggers a refresh of the 3 providers so any updates missed while backgrounded are caught up.

---

## 4. Advantages & Disadvantages

### Advantages
- **Instant UI Updates:** Status changes (`CONFIRMED`, `AGENT_ASSIGNED`, `OUT_FOR_DELIVERY`, `REPORT_READY`, etc.) appear in the mobile app within milliseconds without manual pull-to-refresh.
- **Lower Server & Battery Overhead vs. Polling:** Eliminates periodic `GET` polling timers while the app is open, reducing unnecessary DB queries and mobile network usage.
- **Clean Decoupling:** The mobile app only receives lightweight event signals (`type`, `id`, `status`) and uses existing REST/GraphQL providers to refresh full details (such as `reportUrl` or `prescriptionUrl`).
- **Safe Failure Mode:** `notify_user` is non-blocking and best-effort, so WebSocket issues never fail an admin's HTTP status update.

### Disadvantages & Trade-offs
- **Single-Process In-Memory State:** `UserConnectionManager.active_connections` lives in the FastAPI worker's memory. If you scale the backend to multiple `uvicorn` workers or multiple container replicas behind a load balancer, a user connected to Worker A will miss events triggered on Worker B unless backed by **Redis Pub/Sub** (note: Redis is already in `docker-compose.yml` if multi-worker scaling is needed later).
- **No Guaranteed Delivery While Offline/Backgrounded:** WebSockets only deliver to currently connected clients. Events emitted while the mobile app is killed or backgrounded are not queued—this is why reconnecting + refreshing providers on `AppLifecycleState.resumed` is essential.
- **Proxy/Idle Timeouts:** Reverse proxies (e.g., Nginx/Cloudflare) often close idle WebSocket connections after 60–100 seconds. The client heartbeat (`ping` -> `pong`) and exponential-backoff auto-reconnect are required to keep connections healthy.
- **Stateful Connections:** Each connected mobile client holds an open TCP/TLS socket, which increases file-descriptor and memory usage at very high concurrent user counts compared to stateless HTTP.
