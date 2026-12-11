from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import admin, auth, conversaciones, metricas, servicios, tickets

app = FastAPI(
    title="API - Sistema de Solicitudes UDI ESCOM",
    description="Trabajo Terminal 27-1-0015. Prototipo funcional 1.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origenes,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(servicios.router)
app.include_router(tickets.router)
app.include_router(conversaciones.router)
app.include_router(admin.router)
app.include_router(metricas.router)


@app.get("/salud", tags=["Sistema"])
def salud():
    return {"estado": "ok"}
