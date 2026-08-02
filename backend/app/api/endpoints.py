import os
import shutil
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, Form
from sqlalchemy.orm import Session

# Importamos la inyección de base de datos y los servicios desarrollados
from db.database import get_db, SCENARIO
from services.document_parser import extract_text_from_file
from services.llm_extractor import parse_offer_with_ai
from services.reconciliation_service import reconcile_semantic_offer
from models.schemas import ReconciliationResult
from db.models import PurchaseRequest

router = APIRouter(prefix="/api/v1", tags=["Procurement Reconciliation"])

@router.post("/reconcile", response_model=ReconciliationResult)
def reconcile_offer_endpoint(
    file: UploadFile = File(..., description="Archivo PDF o XLSX de la oferta del proveedor"),
    request_id: str = Form(..., description="ID de la solicitud de compra en la base de datos (Ej: REQ-OFI-2026-001)"),
    db: Session = Depends(get_db)
):
    """
    Endpoint principal para procesar una oferta comercial y conciliarla semánticamente 
    contra las solicitudes de compra almacenadas.
    """
    # Creamos un directorio temporal para alojar el archivo recibido
    temp_dir = "temp_uploads"
    os.makedirs(temp_dir, exist_ok=True)
    file_path = os.path.join(temp_dir, file.filename)
    
    try:
        # 1. Guardamos el archivo subido de forma local y temporal
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # 2. Parseo de documento (Extrae texto plano sin importar si es PDF o Excel)
        raw_text = extract_text_from_file(file_path)
        if not raw_text:
            raise HTTPException(status_code=400, detail="El archivo está vacío o no se pudo extraer texto.")

        # 3. Extracción estructurada mediante IA (OpenAI Structured Outputs)
        processed_offer = parse_offer_with_ai(raw_text)

        # 4. Motor de Conciliación Semántica cruzando contra la BD SQLite/SQL Server
        reconciliation_output = reconcile_semantic_offer(db, request_id, processed_offer)

        # 5. Retornamos el resultado consolidado acorde al contrato Pydantic
        return ReconciliationResult(
            offer_summary=processed_offer,
            matches=reconciliation_output.matches,
            markdown_summary=reconciliation_output.markdown_summary
        )

    except ValueError as ve:
        # Errores de negocio (ej: ID de solicitud inexistente)
        raise HTTPException(status_code=404, detail=str(ve))
    except RuntimeError as re:
        # Errores en servicios externos o base de datos
        raise HTTPException(status_code=500, detail=str(re))
    except Exception as e:
        # Manejo de errores genéricos de seguridad
        raise HTTPException(status_code=500, detail=f"Error interno no controlado: {str(e)}")
    
    finally:
        # Limpieza obligatoria del archivo temporal para evitar fugas de almacenamiento en disco
        if os.path.exists(file_path):
            os.remove(file_path)
            
@router.get("/requests")
def get_purchase_requests(db: Session = Depends(get_db)):
    """
    Obtiene la lista de solicitudes de compra disponibles en la base de datos
    para mostrarlas en el selector del frontend.
    """
    requests = db.query(PurchaseRequest).all()
    # Devolvemos una lista de diccionarios con el ID y el título
    return [{"request_id": r.request_id, "title": r.title} for r in requests]