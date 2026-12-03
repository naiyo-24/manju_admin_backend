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
