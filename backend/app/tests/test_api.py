from fastapi.testclient import TestClient
from sqlalchemy.exc import DBAPIError, OperationalError
import pytest
import os
import sys

# Agregamos la ruta base para encontrar nuestros módulos
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

from main import app
from db.database import get_db

# Inicializamos el cliente de pruebas nativo de FastAPI
client = TestClient(app)

def test_health_check():
    """Prueba que el servidor arranca y el endpoint de salud responde."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_reconcile_missing_file():
    """Prueba que la API rechaza peticiones sin el archivo adjunto (Validación Pydantic/FastAPI)."""
    response = client.post(
        "/api/v1/reconcile",
        data={"request_id": "REQ-OFI-2026-001"}
        # Omitimos el 'files=' intencionalmente
    )
    # 422 es el código HTTP estándar para 'Unprocessable Entity' (Faltan campos)
    assert response.status_code == 422 

def test_sql_server_connection_handling():
    """
    Test para garantizar que manejamos correctamente las caídas de base de datos
    (ej. cuando SQL Server rechaza conexiones por timeouts o bloqueos).
    """
    # Simulamos (Mock) un fallo grave de conexión simulando un error típico de SQL Server/ODBC
    def override_get_db():
        try:
            # OperationalError es el error base de SQLAlchemy cuando la BD rechaza la conexión
            raise OperationalError("SQL Server Connection Timeout", params={}, orig=Exception("Connection Refused"))
        except DBAPIError as e:
            # Manejo de error específico, asegurando que se capture antes de tumbar el servidor
            print(f"Error de base de datos capturado en test: {e}")
            raise
    
    # Sobrescribimos la inyección de dependencias de FastAPI solo para este test
    app.dependency_overrides[get_db] = override_get_db
    
    # Intentamos ejecutar el endpoint con la DB "caída"
    try:
        response = client.post(
            "/api/v1/reconcile",
            data={"request_id": "REQ-OFI-2026-001"},
            files={"file": ("dummy.pdf", b"dummy content", "application/pdf")}
        )
        # Nuestro endpoint debería capturar el RuntimeError/SQLAlchemyError y retornar un 500 elegante
        assert response.status_code == 500
    finally:
        # Limpiamos el override para no afectar a futuros tests
        app.dependency_overrides.clear()