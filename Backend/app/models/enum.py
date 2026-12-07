from enum import Enum

class Role (str,Enum):
    OWNER = "owner",
    ADMIN = "admin",
    VIEWER = "viewer",
    MEMBER = "member"