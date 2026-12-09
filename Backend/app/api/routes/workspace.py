import uuid
from fastapi import APIRouter,Depends,status,HTTPException
from typing import Annotated
from app.api.dependencies import currentUser,dbsession,require_role
from app.models.enum import Role
from app.models.workspace_member import WorkspaceMember
from app.services import workspace_service
from app.schemas.workspace import WorkspaceCreate,WorkspaceRead,WorkspaceWithRole,MemberRoleUpdate,MemberAdd,MemberRead

router = APIRouter(prefix="/workspaces",tags=["workspaces"])

admin_access = Annotated[WorkspaceMember, Depends(require_role(Role.ADMIN))]
viewer_access = Annotated[WorkspaceMember, Depends(require_role(Role.VIEWER))]
owner_access = Annotated[WorkspaceMember, Depends(require_role(Role.OWNER))]

@router.post("",status_code=status.HTTP_201_CREATED,response_model=WorkspaceRead)
async def register_workspace(data:WorkspaceCreate,current_user:currentUser,db:dbsession):
    return await workspace_service.create_workspace(db,current_user,data)

@router.get("",response_model=list[WorkspaceWithRole])
async def list_workspaces(db:dbsession,current_user:currentUser):
    return await workspace_service.list_workspace(db,current_user)

@router.get("/{workspace_id}",response_model=WorkspaceWithRole)
async def read_workspace(workspace_id:uuid.UUID,membership:viewer_access,db:dbsession) -> WorkspaceWithRole:
    workspace = await workspace_service.get_workspace(db, workspace_id)
    if workspace is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        )

    return WorkspaceWithRole(
        id=workspace.id,
        name=workspace.name,
        owner_id=workspace.owner_id,
        created_at=workspace.created_at,
        role=membership.role,
    )

@router.get("/{workspace_id}/members",response_model=list[MemberRead])
async def member_list(db:dbsession,membership : viewer_access,workspace_id):
    list = await workspace_service.list_member(db,workspace_id)
    return list

@router.post("/{workspace_id}/members",status_code=status.HTTP_201_CREATED,response_model=MemberRead)
async def register_member(db:dbsession,workspace_id,data:MemberAdd,membership:admin_access):
    try : 
        member = await workspace_service.add_member(db,workspace_id,data)
    except workspace_service.UserNotFoundError:
            raise HTTPException(status_code=404,detail= "User not found")
    except workspace_service.AlreadyMemberError:
            raise HTTPException(status_code=409,detail= "User already a member")
    except workspace_service.InvalidRoleError:
            raise HTTPException(status_code=400,detail= "Cannot assign owner role")
        
    return member

@router.patch("/{workspace_id}/members/{user_id}",response_model=MemberRead)
async def change_member_role(membership:admin_access,db:dbsession,workspace_id:uuid.UUID,user_id:uuid.UUID,data:MemberRoleUpdate):
    try:
        member = await workspace_service.change_role(db,workspace_id,user_id,data)
    except workspace_service.InvalidRoleError:
        raise HTTPException(status_code=400,detail="Cannot assign the owner role")
    except workspace_service.OwnerProtectedError:
        raise HTTPException(status_code=403,detail="The owner's role cannot be changed")
    except workspace_service.MemberNotFoundError:
        raise HTTPException(status_code=404,detail="Member not found")
    return member

@router.delete("/{workspace_id}/members/{user_id}",status_code=status.HTTP_204_NO_CONTENT)
async def delete_member(membership:admin_access,db:dbsession,workspace_id,user_id):
    try : 
        await workspace_service.remove_member(db,workspace_id,user_id)
    except workspace_service.OwnerProtectedError:
        raise HTTPException(status_code=403,detail="Owner cannot be removed ")
    except workspace_service.MemberNotFoundError:
         raise HTTPException(status_code=404,detail="Member not found")

@router.delete("/{workspace_id}",status_code=status.HTTP_204_NO_CONTENT)
async def remove_workspace(membership:owner_access,db:dbsession,workspace_id:uuid.UUID):
    workspace = await workspace_service.get_workspace(db,workspace_id) 
    if workspace == None:
        raise HTTPException(status_code=404,detail="workspace not found")
    await workspace_service.delete_workspace(db,workspace)
    
    