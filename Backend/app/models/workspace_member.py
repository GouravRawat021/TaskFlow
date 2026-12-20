import uuid
from datetime import datetime
from sqlalchemy import func,DateTime,String,Enum,ForeignKey
from sqlalchemy.orm import Mapped,mapped_column
from app.db.base import Base
from app.models.enums import Role

class WorkspaceMember(Base):
    __tablename__ = "workspace_members"
    workspace_id: Mapped[uuid.UUID] = mapped_column( ForeignKey("workspaces.id",ondelete="CASCADE"),primary_key=True) 
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id",ondelete="CASCADE"),primary_key=True,index=True) 
    role: Mapped[Role] = mapped_column(Enum(Role,values_callable = lambda obj: [e.value for e in obj],native_enum=False,nullable=False,length = 20)) 
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now()) 
