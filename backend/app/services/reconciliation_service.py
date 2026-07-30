import os
import json
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from openai import OpenAI
from pydantic import BaseModel, Field
from typing import List

from db.models import PurchaseRequestItem
from models.schemas import ProcessedOffer, ReconciliationMatch

# ==========================================
# 1. ESQUEMA DTO EXCLUSIVO PARA EL LLM
# ==========================================
# Le pedimos al LLM estrictamente los mapeos y el resumen Markdown. 
# No le pedimos que repita la oferta para ahorrar tokens y latencia.
class LLMReconciliationOutput(BaseModel):
    matches: List[ReconciliationMatch]
    markdown_summary: str = Field(..., description="Síntesis ejecutiva y clara para el comprador, en formato Markdown.")

def reconcile_semantic_offer(db: Session, request_id: str, offer: ProcessedOffer) -> LLMReconciliationOutput:
    """
    Cruza los ítems de la base de datos con los extraídos de la oferta
    utilizando razonamiento semántico mediante OpenAI.
    """
    
    # 2. PROTECCIÓN DE BASE DE DATOS Y MANEJO DE ERRORES
    try:
        # Obtenemos los ítems solicitados desde SQLite (compatible con SQL Server)
        requested_items = db.query(PurchaseRequestItem).filter(
            PurchaseRequestItem.request_id == request_id
        ).all()
        
        if not requested_items:
            raise ValueError(f"No se encontraron ítems para la solicitud: {request_id}")
            
    except SQLAlchemyError as e:
        # Aquí capturaríamos bloqueos (deadlocks) si estuviéramos conectando a las 
        # tablas transaccionales de un ERP en producción.
        raise RuntimeError(f"Error de base de datos al consultar la solicitud: {str(e)}")

    # 3. FORMATEO EFICIENTE DE TOKENS PARA EL PROMPT
    # Convertimos los registros de la BD a un string ligero
    db_items_str = "\n".join([
        f"[ID: {item.item_id}] {item.description} (Cant: {item.quantity} {item.unit})"
        for item in requested_items
    ])
    
    # Convertimos los ítems de la oferta extraída a un string ligero
    offer_items_str = "\n".join([
        f"[LINEA: {idx}] {item.description} (Cant: {item.quantity})"
        for idx, item in enumerate(offer.items)
    ])

    # 4. INGENIERÍA DEL PROMPT (Reasoning Rules)
    prompt = f"""
    Eres un Analista de Abastecimiento (Procurement) experto. Tu trabajo es conciliar una Solicitud de Compra (lo que necesita la empresa) con una Oferta Comercial (lo que cotizó el proveedor).
    
    REGLAS DE NEGOCIO ESTRICTAS:
    1. Analiza semánticamente cada ítem. Los proveedores usan diferentes palabras (ej. "Rotulador indeleble" = "Marcador permanente").
    2. Compara las cantidades. 
    3. Asigna a cada cruce un 'status': 
       - 'match': Es el mismo producto y cumple la cantidad.
       - 'partial_quantity': Es el mismo producto pero la cantidad ofrecida es menor o difiere por empaque comercial.
       - 'semantic_match': Son equivalentes técnicos (misma necesidad, distinta marca o descripción técnica).
       - 'missing_from_offer': El ítem fue solicitado pero el proveedor no lo incluyó.
       - 'extra': El proveedor incluyó un producto adicional o sugerido que no se pidió.
       - 'needs_review': Tienes dudas legítimas sobre si son compatibles.
    4. Provee un 'reason' (justificación corta de tu decisión).

    --- ÍTEMS SOLICITADOS (Desde ERP/Base de Datos) ---
    {db_items_str}

    --- ÍTEMS OFERTADOS (Desde PDF/XLSX) ---
    {offer_items_str}
    
    Genera el JSON exacto con los mapeos y redacta un 'markdown_summary' profesional resumiendo el resultado de la conciliación.
    """

    # 5. INICIALIZACIÓN PEREZOSA DEL LLM
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("Falta OPENAI_API_KEY en entorno.")
    client = OpenAI(api_key=api_key)

    try:
        # Llamada estructurada al modelo
        response = client.beta.chat.completions.parse(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Eres un conciliador de abastecimiento b2b. Genera solo la estructura JSON solicitada."},
                {"role": "user", "content": prompt}
            ],
            response_format=LLMReconciliationOutput,
            temperature=0.1 # Determinismo máximo
        )
        
        return response.choices[0].message.parsed
        
    except Exception as e:
        raise RuntimeError(f"Error en el motor de razonamiento LLM: {str(e)}")