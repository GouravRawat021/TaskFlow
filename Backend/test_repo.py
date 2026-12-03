import asyncio

from app.core.security import hash_password
from app.Database.sessions import AsyncSessionLocal
from app.repositories import user_repo


async def main():
    async with AsyncSessionLocal() as db:
        user = await user_repo.create(
            db,
            email="repo-test@example.com",
            hashpassword=hash_password("StrongPass123"),
            fullname="Repo Test",
        )
        print("created:", user.id, user.email)

        by_email = await user_repo.get_by_email(db, "repo-test@example.com")
        print("found by email:", by_email is not None)

        by_id = await user_repo.get_by_id(db, user.id)
        print("found by id:", by_id is not None)

        missing = await user_repo.get_by_email(db, "nobody@example.com")
        print("missing email returns:", missing)

        await db.rollback()


asyncio.run(main())