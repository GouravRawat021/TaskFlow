from enum import Enum

class Role (str,Enum):
    OWNER = "owner",
    ADMIN = "admin",
    VIEWER = "viewer",
    MEMBER = "member"

ROLE_RANK = {
    "viewer"  : 1,
    "member"  : 2,
    "admin"   : 3,
    "owner"   : 4,
}

class TaskStatus(str,Enum):
    TODO = "todo",
    IN_PROGRESS = "in_progress",
    REVIEW = "review",
    DONE = "done"


class TaskPriority(str,Enum):
    LOW = "low",
    MEDIUM = "medium",
    HIGH = "high"