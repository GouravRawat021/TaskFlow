import uuid
from datetime import datetime
from pydantic import BaseModel,ConfigDict,Field,EmailStr
from app.models.enum import Role

class WorkspaceCreate (BaseModel):
    name : str = Field(min_length=1,max_length=100)

    model_config = ConfigDict(str_strip_whitespace=True)

class MemberAdd(BaseModel):
    email : EmailStr
    role : Role = Field(default=Role.MEMBER)

class MemberRoleUpdate(BaseModel):
    role : Role

class WorkspaceRead(BaseModel):
    id : uuid.UUID
    name : str
    owner_id : uuid.UUID
    created_at : datetime

    model_config = ConfigDict(from_attributes=True)

class WorkspaceWithRole(WorkspaceRead):
    role : Role
    
    model_config = ConfigDict(from_attributes=True)

class MemberRead(BaseModel):
    user_id : uuid.UUID
    fullname : str
    email : EmailStr
    role : Role
    joined_at : datetime

    model_config = ConfigDict(from_attributes=True)