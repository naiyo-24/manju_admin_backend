from models.database import SessionLocal
from models.user import User

db = SessionLocal()

admins_to_create = [
    {"email": "manju_admin", "password": "password", "role": "ADMIN", "name": "Manju Medical Admin", "phone": "94775 50022"},
    {"email": "test_admin", "password": "test1234", "role": "ADMIN", "name": "Naiyo24", "phone": "9836723590"},
]

for admin_data in admins_to_create:
    existing_user = db.query(User).filter(User.email == admin_data["email"]).first()
    if existing_user:
        print(f"User {admin_data['email']} already exists. Updating password.")
        existing_user.password = admin_data["password"]
    else:
        new_admin = User(**admin_data)
        db.add(new_admin)
        print(f"Created user {admin_data['email']}.")

db.commit()
db.close()
print("Done.")
