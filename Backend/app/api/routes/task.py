import uuid
from fastapi import APIRouter,Depends,status,HTTPException,Query
from typing import Annotated
from app.api.dependencies import currentUser,dbsession,require_role,member_access,viewer_access,owner_access,admin_access
from app.schemas.task import TaskUpdate,TaskCreate,TaskRead,TaskFilters,TaskPage
from app.services import task_service


router = APIRouter(prefix="/workspaces/{workspace_id}/boards/{board_id}/tasks",tags=["tasks"])


@router.post("",status_code=status.HTTP_201_CREATED,response_model=TaskRead)
async def register_task(data:TaskCreate,current_user: currentUser,workspace_id:uuid.UUID,db:dbsession,membership:member_access,board_id:uuid.UUID) :
    try:
        return await task_service.create_task(db=db,workspace_id=workspace_id,board_id=board_id,current_user=current_user,data=data)
    except task_service.AssigneeNotMemberError:
        raise HTTPException(status_code=400,detail="Assignee must be the member of this workspace")
    except task_service.BoardNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="board not found",
            )

@router.get("",response_model=TaskPage)
async def list_task(membership:viewer_access,db:dbsession,workspace_id:uuid.UUID,board_id:uuid.UUID,filters: Annotated [TaskFilters, Query()]):
    try:(tasks,total) = await task_service.list_tasks(db=db,workspace_id=workspace_id,board_id=board_id,filters=filters)
    except task_service.BoardNotFoundError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="board not found",
                )   
    task = [TaskRead.model_validate(u) for u in tasks]
    return TaskPage(
        items=task,
        total=total,
        limit=filters.limit,
        offset=filters.offset
    )

@router.get("/{task_id}",response_model=TaskRead)
async def read_board(workspace_id:uuid.UUID,membership:viewer_access,db:dbsession,board_id:uuid.UUID,task_id:uuid.UUID) -> TaskRead:
    try:
        task = await task_service.get_task(db,workspace_id,board_id,task_id)
    except task_service.TaskNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="task not found",
        )
    except task_service.BoardNotFoundError:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="board not found",
                    )

    return task

@router.patch("/{task_id}",response_model=TaskRead)
async def update_board(workspace_id:uuid.UUID,membership:member_access,db:dbsession,board_id:uuid.UUID,task_id:uuid.UUID,data:TaskUpdate):
    try:
        task = await task_service.update_task(db,workspace_id,board_id,task_id,data)
    except task_service.BoardNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="board not found",
            )
    except task_service.TaskNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="task not found",
            )
    except task_service.AssigneeNotMemberError:
        raise HTTPException(status_code=400,detail="Assignee must be the member of this workspace")
        
    
    return task

@router.delete("/{task_id}",status_code=status.HTTP_204_NO_CONTENT)
async def delete_board(workspace_id:uuid.UUID,membership:member_access,db:dbsession,board_id:uuid.UUID,task_id:uuid.UUID):
    try:
        await task_service.delete_task(db,workspace_id,board_id,task_id)
    except task_service.TaskNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="task not found",
        )
    except task_service.BoardNotFoundError:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="board not found",
                    )
    

    