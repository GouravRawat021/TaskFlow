from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import hash_password,verify_password
from app.models.user import user
from app.schemas.user import UserCreate
from app.repositories.user_repo import *

hash = hash_password("string")

class EmailAlreadyRegisteredError(Exception):
    pass

class InvalidCredentialsError(Exception):
    pass

async def register_user(db: AsyncSession, data : UserCreate ) -> user:
    email = data.email.lower()
    if await get_by_email(db,email=email):
        raise EmailAlreadyRegisteredError
    try:
        user = await create(db,email=email,hashpassword=hash_password(data.password),fullname=data.fullname)
        await db.commit()
    except IntegrityError :
        await db.rollback()
        raise EmailAlreadyRegisteredError from None

    await db.refresh(user)
    return user


async def authenticate(db, email, password) -> user:
    user = await get_by_email(db,email.lower())
    if user is None:
        verify_password(password = password,hashed=hash)
        raise InvalidCredentialsError
    if not verify_password(password ,user.hashed_password):
        raise InvalidCredentialsError
    if not user.is_active :
        raise InvalidCredentialsError

    return user

