import uuid
from app.Database.base import base
from sqlalchemy.orm import Mapped,mapped_column
from datetime import datetime,date
from sqlalchemy import String,ForeignKey,DateTime,func,Text,Enum,Date,Index
from app.models.enum import TaskPriority,TaskStatus

class Task (base):
    __tablename__ = "tasks"
    __table_args__ = (
        Index("ix_tasks_board_status", "board_id", "status"),
    )
    id:Mapped[uuid.UUID]=mapped_column(primary_key=True,default=uuid.uuid4)
    board_id:Mapped[uuid.UUID]=mapped_column(ForeignKey("boards.id",ondelete="CASCADE"),)
    title:Mapped[str]=mapped_column(String(255))
    description:Mapped[str|None]=mapped_column(Text)
    status:Mapped[TaskStatus]=mapped_column(Enum(TaskStatus,values_callable = lambda obj: [e.value for e in obj],native_enum=False,length = 20),default=TaskStatus.TODO,server_default="todo")
    priority:Mapped[TaskPriority]=mapped_column(Enum(TaskPriority,values_callable = lambda obj: [e.value for e in obj],native_enum=False,length = 20),default=TaskPriority.MEDIUM,server_default="medium")
    assignee_id:Mapped[uuid.UUID|None]=mapped_column(ForeignKey("users.id",ondelete="SET NULL"),index=True)
    due_date:Mapped[date | None]=mapped_column(Date)
    position:Mapped[int]=mapped_column(default=0, server_default="0")
    created_by:Mapped[uuid.UUID | None]=mapped_column(ForeignKey("users.id",ondelete="SET NULL"))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())
    updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now(),onupdate=func.now())
    # __table_args__ = (board_id,status).index()