from fastapi import FastAPI  # type: ignore[import-not-found]

from src.payment_processing.routes import router as payment_router

app = FastAPI(title="PayLink API", version="1.0.0")
app.include_router(payment_router)

@app.get("/")
def read_root():
    return {"status": "ok", "message": "PayLink Backend Service is Running"}

@app.get("/health")
def health_check():
    return {"status": "healthy"}
