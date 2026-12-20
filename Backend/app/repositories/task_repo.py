import uuid
from sqlalchemy import select,func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.task import Task
from app.models.enums import TaskPriority,TaskStatus

async def create_task(db,*,board_id,created_by,title,description,status,priority,assignee_id,due_date,position):
    task = Task(board_id=board_id,created_by=created_by,title=title,description=description,status=status,priority=priority,assignee_id=assignee_id,due_date=due_date,position=position)
    db.add(task)
    await db.flush()
    return task

async def get_task(db:AsyncSession,board_id,task_id):
    task = await db.execute(select(
        Task
        ).where(
        Task.board_id == board_id,
        Task.id == task_id
    ))
    return task.scalar_one_or_none()

async def get_next_position(db:AsyncSession,board_id:uuid.UUID,status:TaskStatus) -> int:
    result = await db.execute(select(func.max(Task.position)).where(
            Task.board_id == board_id,
            Task.status == status
        )
    )
    highest = result.scalar_one()
    return 0 if highest is None else highest + 1

async def list_tasks(db:AsyncSession,board_id,filters):
    
    cond = [Task.board_id == board_id]
    if filters.status is not None : 
        cond.append(Task.status == filters.status)
    if filters.priority is not None : 
            cond.append(Task.priority == filters.priority)
    if filters.assignee_id is not None : 
            cond.append(Task.assignee_id == filters.assignee_id)

    tasks = (await db.execute(select(Task).where(
        *cond
        ).order_by(
            Task.position,
            Task.created_at,
            Task.id
        ).limit(
            filters.limit
        ).offset(
            filters.offset
        ))).scalars().all()

    total = ( await db.execute(select(
        func.count()
    ).select_from(
        Task
    ).where(
        *cond
    ))).scalar_one()

    return (tasks,total)

async def update_task(db:AsyncSession, task:Task, changes : dict):
    for field, value in changes.items() :
        setattr(task,field,value)

    await db.flush()
    await db.refresh(task)
    return task

async def delete_task(db,task):
    await db.delete(task)
    await db.flush()