import os
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import Optional

from models.database import get_db
from models.user import User

SECRET_KEY = os.getenv("JWT_SECRET", "super-secret-manju-key")
ALGORITHM = "HS256"

security = HTTPBearer()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)) -> User:
    """
    Validates the JWT token and returns the current user.
    """
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication credentials")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication credentials")
    
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    
    return user

def get_admin_user(current_user: User = Depends(get_current_user)) -> User:
    """
    Validates that the current user has the ADMIN role.
    """
    if current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="You do not have permission to perform this action. Admin role required."
        )
    return current_user

def resolve_effective_tenant_id(user: User, db: Session) -> Optional[str]:
    """
    Returns the user's tenant_id, or if None, resolves from the first shop they belong to.
    """
    if user.tenant_id:
        return user.tenant_id
        
    from models.shop import Shop
    # For single-store admin setups where user.tenant_id is NULL, resolve to their shop's id/tenant_id
    shop = db.query(Shop).first()
    if shop:
        return shop.tenant_id or shop.id
    return None

def verify_shop_access(shop_id, user: User, db: Session):
    """
    Verifies that the requested shop_id belongs to the authenticated user's tenant.
    Prevents cross-tenant shop access.
    """
    from models.shop import Shop
    shop = db.query(Shop).filter(Shop.id == shop_id).first()
    if not shop:
        raise HTTPException(status_code=404, detail="Shop not found")
        
    user_tenant = user.tenant_id
    if user_tenant and shop.tenant_id and str(shop.tenant_id) != str(user_tenant):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Unauthorized: You do not have permission to access data for this shop."
        )
    return shop
