from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import dashboard, detection, detection_results, evaluation, health, incidents, simulation, transactions, websocket
from app.config import get_settings
from app.database.session import Base, engine

settings = get_settings()

app = FastAPI(title="PulseGuard API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)


app.include_router(health.router)
app.include_router(dashboard.router)
app.include_router(transactions.router)
app.include_router(detection.router)
app.include_router(detection_results.router)
app.include_router(simulation.router)
app.include_router(incidents.router)
app.include_router(evaluation.router)
app.include_router(websocket.router)
