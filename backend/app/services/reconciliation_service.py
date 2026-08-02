import os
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
# Obligamos al LLM a devolver únicamente la estructura de mapeo y la justificación.
# NO le pedimos descripciones textuales para optimizar latencia, reducir costos (tokens) 
# y evitar alucinaciones. Las descripciones se inyectan en el post-procesamiento local.
class LLMReconciliationOutput(BaseModel):
    matches: List[ReconciliationMatch]
    markdown_summary: str = Field(..., description="Síntesis ejecutiva y clara para el analista de compras, en formato Markdown.")

def reconcile_semantic_offer(db: Session, request_id: str, offer: ProcessedOffer) -> LLMReconciliationOutput:
    """
    Orquesta el cruce semántico entre la solicitud de compra (ERP) y la oferta comercial.
    Utiliza OpenAI (Structured Outputs) para la toma de decisión y enriquece los datos (Hydration) localmente.
    """
    
    # 2. CAPA DE ACCESO A DATOS Y PROTECCIÓN
    try:
        requested_items = db.query(PurchaseRequestItem).filter(
            PurchaseRequestItem.request_id == request_id
        ).all()
        
        if not requested_items:
            raise ValueError(f"Inconsistencia de datos: No se encontraron ítems para la solicitud {request_id}.")
            
    except SQLAlchemyError as e:
        # Control de excepciones a nivel de base de datos (ej. pérdida de conexión o deadlocks)
        raise RuntimeError(f"Falla de infraestructura al consultar la base de datos: {str(e)}")

    # 3. PREPARACIÓN DE CONTEXTO (PROMPT ENGINEERING FINOPS)
    # Serializamos los datos a texto plano ligero para minimizar el payload enviado al LLM.
    db_items_str = "\n".join([
        f"[ID: {item.item_id}] {item.description} (Cant: {item.quantity} {item.unit})"
        for item in requested_items
    ])
    
    offer_items_str = "\n".join([
        f"[LINEA: {idx}] {item.description} (Cant: {item.quantity})"
        for idx, item in enumerate(offer.items)
    ])

    # 4. INGENIERÍA DE PROMPT (Reglas de Negocio)
    prompt = f"""
    Eres un agente experto en Abastecimiento (Procurement) B2B. 
    Tu objetivo es conciliar una Solicitud de Compra (necesidad interna) con una Oferta Comercial (cotización del proveedor).
    
    REGLAS DE CONCILIACIÓN SEMÁNTICA:
    1. Evalúa equivalencias técnicas (ej. "Rotulador" vs "Marcador").
    2. Compara cantidades y unidades de medida.
    3. Clasifica el cruce estrictamente en uno de estos 'status':
       - 'match': Producto idéntico y cantidad suficiente.
       - 'partial_quantity': Producto idéntico pero cantidad insuficiente o diferente empaque.
       - 'semantic_match': Equivalente funcional o técnico (misma necesidad, distinta marca).
       - 'missing_from_offer': Ítem solicitado que el proveedor omitió.
       - 'extra': Ítem cotizado que no fue solicitado.
       - 'needs_review': Ambigüedad que requiere supervisión humana.
    4. Redacta un 'reason' técnico y conciso para justificar la decisión.

    --- REQUERIMIENTO INTERNO (ERP) ---
    {db_items_str}

    --- OFERTA DEL PROVEEDOR ---
    {offer_items_str}
    
    Devuelve el mapeo en el JSON especificado y un 'markdown_summary' ejecutivo.
    """

    # 5. INVOCACIÓN DEL LLM Y PARSEO ESTRUCTURADO
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("Configuración de entorno incompleta: OPENAI_API_KEY no encontrada.")
        
    client = OpenAI(api_key=api_key)

    try:
        response = client.beta.chat.completions.parse(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Agente AI de Procurement. Genera respuestas estrictamente adheridas al JSON schema."},
                {"role": "user", "content": prompt}
            ],
            response_format=LLMReconciliationOutput,
            temperature=0.1 # Baja temperatura para maximizar determinismo y consistencia
        )
        
        llm_result = response.choices[0].message.parsed
        
        # 6. POST-PROCESAMIENTO: ENRIQUECIMIENTO DE DATOS (Data Hydration)
        # Cruzamos los IDs devueltos por la IA con los nombres reales en memoria. 
        # Esto evita pedirle a la IA que redacte strings largos, ahorrando tokens y previniendo alucinaciones.
        req_dict = {item.item_id: item.description for item in requested_items}
        off_dict = {idx: item.description for idx, item in enumerate(offer.items)}
        
        for match in llm_result.matches:
            if match.request_item_id is not None:
                match.request_item_description = req_dict.get(match.request_item_id)
            if match.offer_line_index is not None:
                match.offer_item_description = off_dict.get(match.offer_line_index)
                
        return llm_result
        
    except Exception as e:
        raise RuntimeError(f"Falla en el motor de inferencia LLM: {str(e)}")