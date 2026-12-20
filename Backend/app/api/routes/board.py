import uuid
from fastapi import APIRouter,Depends,status,HTTPException
from typing import Annotated
from app.api.dependencies import CurrentUser,DbSession,require_role,member_access,viewer_access,owner_access,admin_access
from app.schemas.board import BoardCreate,BoardRead,BoardUpdate
from app.services import board_service

router = APIRouter(prefix="/workspaces/{workspace_id}/boards",tags=["boards"])

@router.post("",status_code=status.HTTP_201_CREATED,response_model=BoardRead)
async def register_board(data:BoardCreate,workspace_id:uuid.UUID,db:DbSession,membership:admin_access):
    return await board_service.create_board(db,workspace_id,data)

@router.get("",response_model=list[BoardRead])
async def list_boards(db:DbSession,workspace_id:uuid.UUID,membership:viewer_access):
    return await board_service.list_boards(db,workspace_id)

@router.get("/{board_id}",response_model=BoardRead)
async def read_board(workspace_id:uuid.UUID,membership:viewer_access,db:DbSession,board_id:uuid.UUID) -> BoardRead:
    try:
        board = await board_service.get_board(db,workspace_id,board_id)
    except board_service.BoardNotFoundError:
        raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="board not found",
                )

    return board

@router.patch("/{board_id}",response_model=BoardRead)
async def update_board(workspace_id:uuid.UUID,membership:admin_access,db:DbSession,board_id:uuid.UUID,data:BoardUpdate):
    try:
        board = await board_service.update_board(db,workspace_id,board_id,data)
    except board_service.BoardNotFoundError:
        raise HTTPException(
                            status_code=status.HTTP_404_NOT_FOUND,
                            detail="board not found",
                        )

    return board

@router.delete("/{board_id}",status_code=status.HTTP_204_NO_CONTENT)
async def delete_board(workspace_id:uuid.UUID,membership:admin_access,db:DbSession,board_id:uuid.UUID):
    try:
        await board_service.delete_board(db,workspace_id,board_id)
    except board_service.BoardNotFoundError:
            raise HTTPException(
                                status_code=status.HTTP_404_NOT_FOUND,
                                detail="board not found",
                            )

    