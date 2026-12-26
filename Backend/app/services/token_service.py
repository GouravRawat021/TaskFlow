import uuid
from sqlalchemy.exc import IntegrityError
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User
from app.repositories import refresh_token_repo,user_repo
from app.core import security

class InvalidRefreshTokenError(Exception):
    pass

def _now () -> datetime:
    return datetime.now(timezone.utc)

async def _add_token (db:AsyncSession,user_id:uuid.UUID,family_id:uuid.UUID):
    raw_token = security.generate_refresh_token()
    expires_at = _now() + timedelta(days=security.get_settings().REFRESH_TOKEN_EXPIRE_DAYS)

    await refresh_token_repo.create(db=db,user_id=user_id,token_hash=security.hash_refresh_token(raw_token),family_id=family_id,expires_at=expires_at)

    return raw_token

async def login_token(db:AsyncSession,user:User)-> tuple[str,str]:
    family_id = uuid.uuid4()
    raw = await _add_token(db=db,user_id=user.id,family_id=family_id)
    access_token = security.create_access_token(str(user.id))
    await db.commit()
    return access_token,raw

async def rotate(db:AsyncSession,raw_token:str)-> tuple[str,str]:
    hash_token = security.hash_refresh_token(raw_token)
    token = await refresh_token_repo.get_by_hash(db,hash_token)
    if token is None :
        raise InvalidRefreshTokenError

    now = _now()
    if token.revoked_at is not None:
        await refresh_token_repo.revoke_family(db=db,family_id=token.family_id,when=now)
        await db.commit()
        raise InvalidRefreshTokenError

    if token.expires_at <= now:
        raise InvalidRefreshTokenError

    user = await user_repo.get_by_id(db=db,user_id=token.user_id)
    if user is None or not user.is_active : 
        await refresh_token_repo.revoke_family(db=db,family_id=token.family_id,when=now)
        await db.commit()
        raise InvalidRefreshTokenError

    await refresh_token_repo.revoke(db,token,now)
    new_token = await _add_token(db,user.id,token.family_id)
    access = security.create_access_token(str(user.id))
    await db.commit()

    return access,new_token

async def revoke(db,raw_token):
    token = await refresh_token_repo.get_by_hash(db, security.hash_refresh_token(raw_token))
    if token is None:
        return
    await refresh_token_repo.revoke_family(db, token.family_id, _now())
    await db.commit()
