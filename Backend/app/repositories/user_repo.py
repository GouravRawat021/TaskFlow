import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_session
from app.models.user import User


async def get_by_email(db,email):
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()

async def get_by_id(db, user_id) -> User | None:
    return await db.get(User,user_id)


async def create(db, *, email, hashpassword, fullname):
    user = User(email= email, hashed_password = hashpassword, fullname = fullname)
    db.add(user)
    await db.flush()
    return user
