import os
import jwt
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from strawberry.fastapi import GraphQLRouter

# Create upload directories
os.makedirs("uploads/doctors", exist_ok=True)
os.makedirs("uploads/prescriptions", exist_ok=True)
os.makedirs("uploads/reports", exist_ok=True)
os.makedirs("uploads/testimonials", exist_ok=True)
os.makedirs("uploads/banners", exist_ok=True)
os.makedirs("uploads/stories", exist_ok=True)
os.makedirs("uploads/medicine_orders", exist_ok=True)

# Import models to register them with SQLAlchemy
from models import Base, engine, SessionLocal
from models.user import User
from dependencies import SECRET_KEY, ALGORITHM
from graphql_api.schema import schema

# Create tables if they don't exist
Base.metadata.create_all(bind=engine)


def _ensure_doctor_columns():
    """Ensure the doctors table has all columns added after initial table creation."""
    from sqlalchemy import text
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE doctors ADD COLUMN IF NOT EXISTS chamber_location VARCHAR"))
        conn.execute(
            text(
                "ALTER TABLE doctors ADD COLUMN IF NOT EXISTS is_in_chamber BOOLEAN NOT NULL DEFAULT FALSE"
            )
        )
        conn.execute(
            text(
                "ALTER TABLE doctors ADD COLUMN IF NOT EXISTS available_at JSONB NOT NULL DEFAULT '[]'::jsonb"
            )
        )
        conn.execute(
            text(
                "ALTER TABLE doctors ADD COLUMN IF NOT EXISTS department_id UUID "
                "REFERENCES doctor_departments(id) ON DELETE SET NULL"
            )
        )


_ensure_doctor_columns()

# Ensure a single default "Preferred" doctor exists
def _ensure_preferred_doctors():
    from crud.doctor import get_or_create_preferred_doctor
    db = SessionLocal()
    try:
        get_or_create_preferred_doctor(db)
    finally:
        db.close()

_ensure_preferred_doctors()


# Ensure pg_trgm extension and GIN/composite indexes exist for fast ILIKE search
def _ensure_search_indexes():
    from sqlalchemy import text
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_appointments_patient_name_trgm "
                "ON appointments USING gin ((form_details->>'patient_name') gin_trgm_ops)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_lab_bookings_patient_name_trgm "
                "ON lab_bookings USING gin ((form_details->>'patient_name') gin_trgm_ops)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_medicine_orders_phone_trgm "
                "ON medicine_orders USING gin (phone gin_trgm_ops)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_medicine_orders_patient_name_trgm "
                "ON medicine_orders USING gin (patient_name gin_trgm_ops)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_medicine_orders_status_created_at "
                "ON medicine_orders (status, created_at DESC)"
            )
        )
        # Lab test trigram indexes for fast ILIKE '%...%' search across 1,500+ rows
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_lab_catalog_title_trgm "
                "ON lab_catalog USING gin (title gin_trgm_ops)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_outdoor_lab_tests_name_trgm "
                "ON outdoor_lab_tests USING gin (name gin_trgm_ops)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_outdoor_lab_tests_name_en_trgm "
                "ON outdoor_lab_tests USING gin (name_en gin_trgm_ops)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_indoor_lab_tests_name_trgm "
                "ON indoor_lab_tests USING gin (name gin_trgm_ops)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_indoor_lab_tests_name_en_trgm "
                "ON indoor_lab_tests USING gin (name_en gin_trgm_ops)"
            )
        )


_ensure_search_indexes()


def _ensure_banner_columns():
    """Ensure the banners table has all columns defined on the Banner model."""
    from sqlalchemy import text
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE banners ADD COLUMN IF NOT EXISTS title VARCHAR"))
        conn.execute(text("ALTER TABLE banners DROP COLUMN IF EXISTS action_url"))
        conn.execute(text("ALTER TABLE banners ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT TRUE"))
        conn.execute(text("ALTER TABLE banners ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT NOW()"))


_ensure_banner_columns()


def _ensure_medicine_order_columns():
    """Ensure medicine_orders allows nullable prescription_url and has medicines JSONB."""
    from sqlalchemy import text
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE medicine_orders ALTER COLUMN prescription_url DROP NOT NULL"))
        conn.execute(
            text(
                "ALTER TABLE medicine_orders ADD COLUMN IF NOT EXISTS medicines JSONB NOT NULL DEFAULT '[]'::jsonb"
            )
        )


_ensure_medicine_order_columns()

app = FastAPI(title="Manju Admin Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://manjupanel.manjumedicalstores.com",
        "https://outdoor.manjumedicalstores.com",
        "https://ads.manjumedicalstores.com",
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+)(:\d+)?$",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


async def get_graphql_context(request: Request):
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return {}
    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        return {}
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            return {}
    except jwt.PyJWTError:
        return {}

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return {}
        return {
            "user": user,
            "user_id": str(user.id),
            "role": user.role,
            "tenant_id": str(user.tenant_id) if user.tenant_id else None,
        }
    finally:
        db.close()


# Mount GraphQL Endpoint
graphql_app = GraphQLRouter(schema, context_getter=get_graphql_context)
app.include_router(graphql_app, prefix="/graphql")

# Mount REST Routes
from routes.auth import router as auth_router
from routes.user import router as user_router
from routes.doctor import router as doctor_router
from routes.appointment import router as appointment_router
from routes.lab_catalog import router as lab_catalog_router, lab_test_search_router
from routes.lab_booking import router as lab_booking_router
from routes.testimonial import router as testimonial_router
from routes.story import router as story_router
from routes.banner import router as banner_router
from routes.settings import router as settings_router
from routes.payment import router as payment_router
from routes.outdoor import router as outdoor_router
from routes.indoor import router as indoor_router
from routes.app_update import router as app_update_router
from routes.medicine_order import router as medicine_order_router
from routes.ws_medicine_orders import router as ws_medicine_orders_router
from routes.ws_user import router as ws_user_router
from routes.doctor_department import router as doctor_department_router
from routes.notification import router as notification_router

app.include_router(auth_router)
app.include_router(user_router)
app.include_router(doctor_router)
app.include_router(appointment_router)
app.include_router(lab_catalog_router)
app.include_router(lab_test_search_router)
app.include_router(lab_booking_router)
app.include_router(testimonial_router)
app.include_router(story_router)
app.include_router(banner_router)
app.include_router(settings_router)
app.include_router(payment_router)
app.include_router(outdoor_router)
app.include_router(indoor_router)
app.include_router(app_update_router)
app.include_router(medicine_order_router)
app.include_router(ws_medicine_orders_router)
app.include_router(ws_user_router)
app.include_router(doctor_department_router)
app.include_router(notification_router)

@app.get("/")
def read_root():
    return {"message": "Welcome to Manju Official Backend Which Holds App, Admin Panel and Outdoor & Waiting Screens"}