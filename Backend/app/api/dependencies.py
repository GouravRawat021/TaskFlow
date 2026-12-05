import uuid, jwt
from typing import Annotated
from fastapi import HTTPException,Depends,status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import decode_token
from app.Database.sessions import get_db
from app.models.user import user
from app.repositories.user_repo import get_by_id

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
dbsession = Annotated[AsyncSession, Depends(get_db)] 

async def get_current_user (token : Annotated[str, Depends(oauth2_scheme)], db: dbsession ) -> user:
    
    token_error = HTTPException(status_code=401,detail="Could not validate credentials",headers={"WWW-Authenticate": "Bearer"})

    try :
        payload = decode_token(token)
    except jwt.InvalidTokenError:
        raise token_error from None
    if payload.get("type") != "access":
        raise token_error
    try:
        User_id = uuid.UUID(payload.get("sub",""))
    except ValueError:
        raise token_error

    User = await get_by_id(db, User_id)
    if User.is_active == False or User.is_active == None :
        raise token_error
    return User


currentUser = Annotated[ user, Depends(get_current_user) ]