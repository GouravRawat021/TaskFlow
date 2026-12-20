import uuid, jwt
from typing import Annotated
from fastapi import HTTPException,Depends,status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import decode_token
from app.db.sessions import get_db
from app.models.user import User
from app.repositories.user_repo import get_by_id
from app.models.enums import Role,ROLE_RANK
from app.models.workspace_member import WorkspaceMember
from app.repositories import workspace_repo


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
DbSession = Annotated[AsyncSession, Depends(get_db)] 

async def get_current_user (token : Annotated[str, Depends(oauth2_scheme)], db: DbSession ) -> User:
    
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
        raise token_error from None

    User = await get_by_id(db, user_id= User_id)
    if User is None or not User.is_active  :
        raise token_error
    return User


CurrentUser = Annotated[ User, Depends(get_current_user) ]


def require_role(min_role):
    async def checker(workspace_id:uuid.UUID,current_user:CurrentUser,db:DbSession):
        membership = await workspace_repo.get_membership(db,workspace_id,current_user.id)
        if membership is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="workspace not found")

        if ROLE_RANK[membership.role] < ROLE_RANK[min_role]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="not enough permissions")

        return membership

    return checker

admin_access = Annotated[WorkspaceMember, Depends(require_role(Role.ADMIN))]
viewer_access = Annotated[WorkspaceMember, Depends(require_role(Role.VIEWER))]
owner_access = Annotated[WorkspaceMember, Depends(require_role(Role.OWNER))]
member_access = Annotated[WorkspaceMember, Depends(require_role(Role.MEMBER))]
