from typing import Annotated
from fastapi import HTTPException,APIRouter,status,Depends
from fastapi.security import OAuth2PasswordRequestForm
from app.api.dependencies import DbSession
from app.core.security import create_access_token
from app.schemas.tokens import Token,RefreshRequest
from app.schemas.user import UserCreate,UserRead
from app.services import auth_service,token_service


router = APIRouter(prefix="/auth",tags=["auth"])

@router.post("/register",response_model=UserRead,status_code=status.HTTP_201_CREATED)
async def register(data : UserCreate,db : DbSession):
    try:
       return await auth_service.register_user(db,data)
    except auth_service.EmailAlreadyRegisteredError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered") from None

@router.post("/login",response_model=Token)
async def login(form_data: Annotated[OAuth2PasswordRequestForm, Depends()], db : DbSession) :
    try :
        user = await auth_service.authenticate(db,form_data.username,form_data.password)
    except auth_service.InvalidCredentialsError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail="Incorrect email or password",headers={"WWW-Authenticate":"Bearer"}) from None

    access_token,raw = await token_service.login_token(db,user)
    return Token(
        access_token=access_token,
        refresh_token=raw,
        token_type="bearer"
    )

@router.post("/refresh",response_model=Token)
async def refreshRequest(data:RefreshRequest,db:DbSession) :
    try:
        access_token,raw = await token_service.rotate(db,raw_token = data.refresh_token)
    except token_service.InvalidRefreshTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail="Invalid Refresh Token",headers={"WWW-Authenticate": "Bearer"}) from None

    return Token(
            access_token=access_token,
            refresh_token=raw,
        )

    
@router.post("/logout",status_code=status.HTTP_204_NO_CONTENT)
async def logout(data:RefreshRequest,db:DbSession):
    await token_service.revoke(db,data.refresh_token)

    