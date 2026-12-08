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