from fastapi import FastAPI

app = FastAPI(title="PayLink API", version="1.0.0")

@app.get("/")
def read_root():
    return {"status": "ok", "message": "PayLink Backend Service is Running"}

@app.get("/health")
def health_check():
    return {"status": "healthy"}