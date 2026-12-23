import uuid
from pydantic import BaseModel, EmailStr,ConfigDict,Field,field_validator
from datetime import datetime

class BoardCreate(BaseModel):
    name : str = Field(min_length=1,max_length=100)    
    description : str | None = Field(default=None,max_length=555)

    model_config = ConfigDict(str_strip_whitespace=True)

class BoardRead(BaseModel):
    id : uuid.UUID 
    name : str 
    workspace_id : uuid.UUID 
    description : str | None 
    created_at : datetime 

    model_config = ConfigDict(from_attributes=True)

class BoardUpdate(BaseModel):
    name: str | None  = Field(default=None,min_length=1,max_length=100)
    description:str | None = Field(default=None,max_length=555)

    model_config = ConfigDict(str_strip_whitespace=True,extra="forbid")

    @field_validator("name")
    @classmethod
    def reject_null(cls,value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value