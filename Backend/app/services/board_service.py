import uuid
from sqlalchemy.exc import IntegrityError
from app.repositories import board_repo
from app.models.board import Board


class BoardNotFoundError(Exception):
    pass

async def create_board(db,woorkspace_id:uuid.UUID,data:Board):
    try:
        board = await board_repo.create_board(db=db,workspace_id=woorkspace_id,name=data.name,description=data.description)
    except IntegrityError:
        db.rollback()
        raise IntegrityError 

    await db.commit()
    await db.refresh(board)
    return board



async def list_boards(db,workspace_id):
    boards = await board_repo.list_boards(db,workspace_id)
    return boards

async def get_board(db,workspace_id,board_id):
    board = await board_repo.get_board(db,workspace_id,board_id)

    if board == None:
        raise BoardNotFoundError

    return board

async def update_board(db,workspace_id,board_id,data):
    board = await get_board(db,workspace_id,board_id)
    changes = data.model_dump(exclude_unset = True)
    await board_repo.update_board(db,board = board ,changes= changes)

    await db.commit()
    await db.refresh(board)
    return board

async def delete_board(db,workspace_id,board_id):
    board = await get_board(db,workspace_id,board_id)

    await board_repo.delete_board(db,board)
    await db.commit()