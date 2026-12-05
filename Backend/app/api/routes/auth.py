from typing import Annotated
from fastapi import HTTPException,APIRouter,status,Depends
from fastapi.security import OAuth2PasswordRequestForm
from app.api.dependencies import dbsession
from app.core.security import create_access_token
from app.schemas.tokens import Token
from app.schemas.user import UserCreate,UserRead
from app.services import auth_service


router = APIRouter(prefix="/auth",tags=["auth"])

@router.post("/register",response_model=UserRead,status_code=status.HTTP_201_CREATED)
async def register(data : UserCreate,db : dbsession):
    try:
       return await auth_service.register_user(db,data)
    except auth_service.EmailAlreadyRegisteredError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered") from None

@router.post("/login",response_model=Token)
async def login(form_data: Annotated[OAuth2PasswordRequestForm, Depends()], db : dbsession):
    try :
        user = await auth_service.authenticate(db,form_data.username,form_data.password)
    except auth_service.InvalidCredentialsError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail="Incorrect email or password",headers={"WWW-Authenticate":"Bearer"}) from None
    token = Token(access_token=create_access_token(str(user.id)))
    return token
