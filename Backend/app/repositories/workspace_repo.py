import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.workspace import Workspace
from app.models.workspace_member import WorkspaceMember
from app.models.user import User
from app.models.enums import Role


async def create_workspace(db,*,name,owner_id):
    workspace = Workspace(name=name,owner_id=owner_id)
    db.add(workspace)
    await db.flush()
    return workspace

async def add_member(db,*,workspace_id,user_id,role):
    workspaceMember = WorkspaceMember(workspace_id = workspace_id,user_id=user_id,role=role)
    db.add(workspaceMember)
    await db.flush()
    return workspaceMember


async def get_workspace(db,workspace_id):
    workspace = await db.get(Workspace,workspace_id)
    return workspace or None

async def get_membership(db,workspace_id,user_id):
    membership = await db.get(WorkspaceMember,(workspace_id,user_id))
    return membership or None

async def list_workspaces_for_user(db,user_id):
    result = await db.execute(select(
        Workspace.id,Workspace.name,Workspace.owner_id,Workspace.created_at,WorkspaceMember.role
        ).join(
            WorkspaceMember,WorkspaceMember.workspace_id == Workspace.id
        ).where(
            WorkspaceMember.user_id == user_id
        ).order_by(
            Workspace.created_at
        ))
    return result.all()

async def list_members(db,workspace_id):
    result = await db.execute(select(
        WorkspaceMember.user_id,User.fullname,User.email,WorkspaceMember.role,WorkspaceMember.joined_at
        ).join(
            User,User.id == WorkspaceMember.user_id
        ).where(
            WorkspaceMember.workspace_id == workspace_id
        ).order_by(
            WorkspaceMember.joined_at
        ))
    return result.all()

async def get_member(db,workspace_id,user_id):
    result = await db.execute(select(
            WorkspaceMember.user_id,User.fullname,User.email,WorkspaceMember.role,WorkspaceMember.joined_at
            ).join(
                User,User.id == WorkspaceMember.user_id
            ).where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == user_id
            ).order_by(
                WorkspaceMember.joined_at
            ))

    return result.one_or_none()

async def update_member_role(db,membership,role):
    membership.role = role
    await db.flush()
    return membership

async def remove_member(db,membership):
    await db.delete(membership)
    await db.flush()

async def delete_workspace(db,workspace):
    await db.delete(workspace)
    await db.commit()

