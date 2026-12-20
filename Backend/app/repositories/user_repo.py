import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_session
from app.models.user import user


async def get_by_email(db,email):
    result = await db.execute(select(user).where(user.email == email))
    return result.scalar_one_or_none()

async def get_by_id(db, user_id) -> user | None:
    return await db.get(user,user_id)


async def create(db, *, email, hashpassword, fullname):
    User = user(email= email, hashed_password = hashpassword, fullname = fullname)
    db.add(User)
    await db.flush()
    return User
