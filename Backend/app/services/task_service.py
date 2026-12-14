import uuid
from sqlalchemy.exc import IntegrityError
from app.repositories import task_repo
from app.models.task import Task
from app.api.dependencies import currentUser
from app.repositories import board_repo,workspace_repo
from app.schemas.task import TaskRead,TaskCreate,TaskUpdate

class BoardNotFoundError(Exception):
    pass

class TaskNotFoundError(Exception):
    pass

class AssigneeNotMemberError(Exception):
    pass

async def _get_board(db,workspace_id,board_id):
    board = await board_repo.get_board(db,workspace_id,board_id)

    if board == None:
        raise BoardNotFoundError

    return board

async def create_task(db,workspace_id,board_id,current_user:currentUser, data:Task):
    board = await _get_board(db,workspace_id,board_id)
    if data.assignee_id is not None:
        membership = await workspace_repo.get_membership(db,workspace_id,data.assignee_id)

        if membership is None:
            raise AssigneeNotMemberError
    position = await task_repo.get_next_position(db,board.id,data.status)

    task = await task_repo.create_task(db=db,board_id=board_id,created_by=current_user.id,title=data.title,description=data.description,status=data.status,priority=data.priority,assignee_id=data.assignee_id,due_date=data.due_date,position=position)

    await db.commit()
    await db.refresh(task)
    return task


async def list_tasks(db,workspace_id,board_id,filters):
    board = await _get_board(db,workspace_id,board_id)

    (tasks, total) = await task_repo.list_tasks(db=db,board_id=board.id,filters=filters)
    return tasks,total

async def get_task(db,workspace_id,board_id,task_id):
    board = await _get_board(db,workspace_id,board_id)

    task = await task_repo.get_task(db=db,board_id=board.id,task_id=task_id)
    if task is None:
        raise TaskNotFoundError

    return task

async def update_task(db,workspace_id,board_id,task_id,data:TaskUpdate):
    task = await get_task(db,workspace_id,board_id,task_id)

    changes = data.model_dump(exclude_unset = True)
    if changes.get("assignee_id") is not None:
        membership = await workspace_repo.get_membership(db,workspace_id,changes.get("assignee_id"))
        
        if membership is None:
            raise AssigneeNotMemberError

    if "status" in changes and changes["status"] != task.status:
        if "position" not in changes or changes["position"] is None:
            changes["position"] = await task_repo.get_next_position(db, board_id, changes["status"])

    await task_repo.update_task(db=db,task=task,changes=changes)

    await db.commit()
    await db.refresh(task)
    return task

async def delete_task(db,workspace_id,board_id,task_id):
    task = await get_task(db,workspace_id,board_id,task_id)

    await task_repo.delete_task(db,task)
    await db.commit()

