import uuid
from sqlalchemy import select,update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.refresh_token import RefreshToken
from datetime import datetime


async def create(db:AsyncSession, *, user_id, token_hash, family_id, expires_at) -> RefreshToken:
    refreshToken = RefreshToken(user_id=user_id,family_id=family_id,token_hash=token_hash,expires_at=expires_at)
    db.add(refreshToken)
    await db.flush()
    return refreshToken

async def get_by_hash(db:AsyncSession,token_hash)->RefreshToken:
    tokenHash = await db.execute(select(RefreshToken).where(
        RefreshToken.token_hash == token_hash
    ).with_for_update())

    return tokenHash.scalar_one_or_none()

async def revoke(db:AsyncSession,token :RefreshToken,when:datetime):
    token.revoked_at = when
    await db.flush()

async def revoke_family(db:AsyncSession,family_id:uuid.UUID,when:datetime):
    await db.execute(
        update(RefreshToken).where(
            RefreshToken.family_id == family_id,
            RefreshToken.revoked_at.is_(None),
        ).values(
            revoked_at = when
        )
    )
    

