import uuid
from datetime import datetime
from pydantic import BaseModel, EmailStr,ConfigDict,Field


class UserCreate(BaseModel):
    fullname : str = Field(min_length=1, max_length=255)
    password : str = Field(min_length=8, max_length=100)
    email : EmailStr

class UserRead(BaseModel):
    id : uuid.UUID
    fullname : str
    email : EmailStr
    is_active : bool
    created_at : datetime

    model_config = ConfigDict(from_attributes=True)