import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.board import Board

async def create_board(db,*,workspace_id,name,description):
    board = Board(workspace_id = workspace_id,name = name,description = description)
    db.add(board)
    await db.flush()
    return board

async def get_board(db:AsyncSession,workspace_id:uuid.UUID,board_id:uuid.UUID,):
    result = await db.execute(select(Board).where(
        Board.id == board_id,
        Board.workspace_id == workspace_id
    )
    )
    return result.scalar_one_or_none()

async def list_boards(db:AsyncSession,workspace_id):
    result = await db.execute(select(Board).where(
        Board.workspace_id == workspace_id
        ).order_by(
            Board.created_at
        ))

    return result.scalars().all()

async def update_board(db:AsyncSession,board:Board,changes:dict):
    for field,value in changes.items() :
        setattr(board,field,value)

    await db.flush()
    return board

async def delete_board(db:AsyncSession,board):
    await db.delete(board)
    await db.flush()