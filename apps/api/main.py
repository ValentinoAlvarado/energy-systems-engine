from fastapi import FastAPI
from apps.api.routers.health import router as health_router
from apps.api.routers.datasheets import router as datasheets_router

app = FastAPI(title="Energy Systems Engine API", version="0.1.0")
app.include_router(health_router, prefix="/api/v1")
app.include_router(datasheets_router, prefix="/api/v1")