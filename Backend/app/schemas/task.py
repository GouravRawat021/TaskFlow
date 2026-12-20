import uuid
from pydantic import BaseModel, EmailStr,ConfigDict,Field,field_validator
from datetime import datetime,date
from app.models.enums import TaskStatus,TaskPriority

class TaskCreate(BaseModel):
    title : str = Field(min_length=1,max_length=255)
    description : str | None = Field(default=None)
    status: TaskStatus  = Field(default=TaskStatus.TODO)
    priority: TaskPriority  = Field(default=TaskPriority.MEDIUM)
    due_date:date | None = Field(default=None)
    assignee_id:uuid.UUID | None = Field(default=None)
     
    model_config = ConfigDict(str_strip_whitespace=True)

class TaskUpdate(BaseModel):
    title : str | None= Field(default=None,min_length=1,max_length=255)
    description : str | None = Field(default=None, max_length=5000)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    due_date:date | None = None
    assignee_id:uuid.UUID | None = Field(default=None)
    position : int = Field(default= None,ge=0)

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @field_validator("title","status","priority","position")
    @classmethod
    def reject_null(cls,value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class TaskRead(BaseModel):
    id : uuid.UUID
    title : str
    board_id : uuid.UUID
    description : str | None
    status : TaskStatus
    priority : TaskPriority
    due_date : date | None
    assignee_id : uuid.UUID | None
    position : int
    created_by : uuid.UUID | None
    created_at : datetime
    updated_at : datetime

    model_config = ConfigDict(from_attributes=True)

class TaskFilters(BaseModel):
    status : TaskStatus | None = Field(default=None)
    priority : TaskPriority | None = Field(default=None)
    assignee_id : uuid.UUID | None = Field(default=None)
    limit : int = Field(default=50,ge=1,le=100)
    offset : int = Field(default=0,ge=0)

class TaskPage(BaseModel):
    items : list[TaskRead]
    total : int
    limit : int
    offset : int 