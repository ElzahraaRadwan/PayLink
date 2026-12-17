from fastapi import FastAPI

from .database import create_database
from .accountswallet import models
from .accountswallet.router import router as accountswallet_router


app = FastAPI(
    title="PayLink API",
    version="1.0.0"
)


@app.on_event("startup")
def startup():
    create_database()


app.include_router(accountswallet_router)


@app.get("/")
def read_root():
    return {
        "status": "ok",
        "message": "PayLink Backend Service is Running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}
