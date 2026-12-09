from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import health,users,auth,workspace
from app.core.config import get_settings


app = FastAPI(title="Taskflow API")

settings = get_settings()

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGIN.split(","),
    allow_credentials=True,
    allow_headers="*",
    allow_methods="*"
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(workspace.router)