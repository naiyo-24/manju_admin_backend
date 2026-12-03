from uuid import UUID
from models.database import SessionLocal
from models.user import User
from models.doctor import Doctor
from models.lab_catalog import LabCatalog
from models.appointment import Appointment
from models.lab_booking import LabBooking
from models.testimonial import Testimonial

MANJU_TENANT_ID = UUID("11111111-1111-1111-1111-111111111111")
TEST_TENANT_ID = UUID("22222222-2222-2222-2222-222222222222")

db = SessionLocal()

admins_to_create = [
    {"email": "manju_admin", "password": "password", "role": "ADMIN", "name": "Manju Medical Admin", "phone": "94775 50022", "tenant_id": MANJU_TENANT_ID},
    {"email": "test_admin", "password": "test1234", "role": "ADMIN", "name": "Naiyo24", "phone": "9836723590", "tenant_id": TEST_TENANT_ID},
]

for admin_data in admins_to_create:
    existing_user = db.query(User).filter(User.email == admin_data["email"]).first()
    if existing_user:
        print(f"User {admin_data['email']} already exists. Updating password and tenant_id.")
        existing_user.password = admin_data["password"]
        existing_user.tenant_id = admin_data["tenant_id"]
    else:
        new_admin = User(**admin_data)
        db.add(new_admin)
        print(f"Created user {admin_data['email']}.")

# Backfill existing records without a tenant_id to Manju Medical's tenant
for model in (User, Doctor, LabCatalog, Appointment, LabBooking, Testimonial):
    db.query(model).filter(model.tenant_id.is_(None)).update(
        {model.tenant_id: MANJU_TENANT_ID}, synchronize_session=False
    )

db.commit()
db.close()
print("Done.")
