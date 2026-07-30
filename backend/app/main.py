from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.endpoints import router as procurement_router
from db.database import SCENARIO

app = FastAPI(
    title="Esolbay AI Procurement API",
    description="Backend service for automated RFx processing and semantic reconciliation.",
    version="1.0.0"
)

# Configuración de CORS estricta pero abierta para desarrollo local
# Permite que el frontend en Next.js consuma la API desde localhost:3000
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Registramos el router principal de compras
app.include_router(procurement_router)

@app.get("/health", tags=["System"])
def health_check():
    """Endpoint de verificación de estado y entorno activo"""
    return {
        "status": "healthy",
        "active_scenario": SCENARIO,
        "message": "FastAPI procurement engine is running smoothly."
    }