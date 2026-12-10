import uuid
from app.Database.base import base
from sqlalchemy.orm import Mapped,mapped_column
from datetime import datetime
from sqlalchemy import String,ForeignKey,DateTime,func


class Board(base):
    __tablename__ = "boards"
    id : Mapped[uuid.UUID] = mapped_column(primary_key=True,default=uuid.uuid4)
    name : Mapped[str] = mapped_column(String(100))
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id",ondelete="CASCADE"),index=True)
    description: Mapped[str | None] = mapped_column(String(555))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now())