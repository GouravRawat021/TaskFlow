import uuid
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.enums import Role
from app.models.workspace import Workspace
from app.models.user import User
from app.schemas.workspace import WorkspaceRead,MemberAdd,MemberRoleUpdate
from app.repositories import user_repo,workspace_repo

class UserNotFoundError(Exception):
    pass

class AlreadyMemberError(Exception):
    pass   

class MemberNotFoundError(Exception):
    pass

class OwnerProtectedError(Exception):
    pass

class InvalidRoleError(Exception):
    pass

async def create_workspace(db,owner,data):

    try:
        workspace = await workspace_repo.create_workspace(db=db,name=data.name,owner_id=owner.id)
        workspaceMember = await workspace_repo.add_member(db=db,workspace_id=workspace.id,user_id=owner.id,role=Role.OWNER)
    except IntegrityError:
        db.rollback()
        raise IntegrityError 

    await db.commit()
    await db.refresh(workspace)
    return workspace

async def list_workspace(db,user):
    result = await workspace_repo.list_workspaces_for_user(db,user.id)
    return result

async def add_member(db,workspace_id,data):
    if data.role == Role.OWNER:
        raise InvalidRoleError

    user = await user_repo.get_by_email(db,data.email.lower())
    if user == None:
        raise UserNotFoundError
    membership = await workspace_repo.get_membership(db,workspace_id,user.id)
    if membership :
        raise AlreadyMemberError
    try:
        await workspace_repo.add_member(db=db,workspace_id=workspace_id,user_id=user.id,role=data.role)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise AlreadyMemberError

    return await workspace_repo.get_member(db,workspace_id=workspace_id,user_id=user.id)

async def change_role(db,workspace_id,target_user_id,data):
    if data.role == Role.OWNER:
        raise InvalidRoleError
    membership = await workspace_repo.get_membership(db,workspace_id,target_user_id)
    if membership == None:
        raise MemberNotFoundError
    
    if membership.role == Role.OWNER:
        raise OwnerProtectedError

    await workspace_repo.update_member_role(db,membership,data.role)
    await db.commit()
    member = await workspace_repo.get_member(db,workspace_id,target_user_id)

    return member

async def remove_member(db,workspace_id,target_user_id):
    membership = await workspace_repo.get_membership(db,workspace_id,target_user_id)
    if membership == None:
        raise MemberNotFoundError
    if membership.role == Role.OWNER:
        raise OwnerProtectedError
    await workspace_repo.remove_member(db,membership)
    await db.commit()
    member = await workspace_repo.get_member(db,workspace_id,target_user_id)
    return member

async def delete_workspace(db,workspace):
    await workspace_repo.delete_workspace(db,workspace)

async def get_workspace(db,workspace_id):
    workspace = await workspace_repo.get_workspace(db,workspace_id)
    return workspace or None

async def list_member(db,workspace_id):
    members = await workspace_repo.list_members(db,workspace_id)
    return members 