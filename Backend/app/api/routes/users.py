from fastapi import APIRouter
from app.api.dependencies import currentUser
from app.schemas.user import UserRead

router = APIRouter(prefix="/users",tags=["users"])

@router.get("/me",response_model=UserRead)
async def currentuser(current_user : currentUser):
    return current_user

