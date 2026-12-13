import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app.api import router
from app.model_service import ModelService


@asynccontextmanager
async def lifespan(app: FastAPI):
    model_dir = Path(os.getenv("MODEL_DIR", "models"))
    app.state.model_service = ModelService(model_dir)
    yield


app = FastAPI(title="Iris API", lifespan=lifespan)
app.include_router(router)
