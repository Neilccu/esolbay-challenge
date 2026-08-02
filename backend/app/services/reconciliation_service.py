import os
import math
from typing import List
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from openai import OpenAI
from pydantic import BaseModel, Field

from db.models import PurchaseRequestItem
from models.schemas import ProcessedOffer, ReconciliationMatch

# ==========================================
# 1. ESQUEMAS DTO PARA EL LLM
# ==========================================
class LLMReconciliationChunk(BaseModel):
    """Esquema para capturar las respuestas parciales por cada lote (chunk)."""
    matches: List[ReconciliationMatch]

class SummaryOutput(BaseModel):
    """Esquema para extraer únicamente el resumen al final del proceso."""
    markdown_summary: str = Field(..., description="Síntesis ejecutiva y clara para el analista de compras, en formato Markdown.")

class LLMReconciliationOutput(BaseModel):
    """El contrato final consolidado que tu API FastAPI enviará al frontend."""
    matches: List[ReconciliationMatch]
    markdown_summary: str = Field(..., description="Síntesis ejecutiva final en Markdown.")

# ==========================================
# 2. SERVICIO PRINCIPAL DE CONCILIACIÓN
# ==========================================
def reconcile_semantic_offer(db: Session, request_id: str, offer: ProcessedOffer) -> LLMReconciliationOutput:
    """
    Orquesta el cruce semántico implementando un Sistema Híbrido Local y 
    procesamiento por Lotes (Chunking) para superar los límites de tokens de OpenAI.
    """
    
    # --- A. OBTENER DATOS DE LA BASE DE DATOS ---
    try:
        requested_items = db.query(PurchaseRequestItem).filter(
            PurchaseRequestItem.request_id == request_id
        ).all()
        
        if not requested_items:
            raise ValueError(f"Inconsistencia de datos: No se encontraron ítems para la solicitud {request_id}.")
    except SQLAlchemyError as e:
        raise RuntimeError(f"Falla al consultar la base de datos: {str(e)}")

    # --- B. SISTEMA HÍBRIDO LOCAL (Pre-filtrado Exacto O(1)) ---
    local_matches = []
    unmatched_offer_items = []
    
    # 1. Creamos un diccionario (Hash map) para búsqueda ultrarrápida por descripción.
    # Limpiamos espacios y pasamos a minúsculas para perdonar leves diferencias.
    req_dict = {
        str(req.description).strip().lower(): req 
        for req in requested_items if req.description
    }
    
    matched_req_ids = set() # Track de ítems de BD ya vinculados
    
    for offer_item in offer.items:
        desc_lower = str(offer_item.description).strip().lower()
        
        if desc_lower in req_dict:
            req_item = req_dict[desc_lower]
            
            # Verificamos que este ítem solicitado no haya sido emparejado ya
            if req_item.id not in matched_req_ids:
                matched_req_ids.add(req_item.id)
                
                # Determinamos el estado localmente comparando cantidades
                req_qty = float(req_item.quantity) if req_item.quantity else 0.0
                off_qty = float(offer_item.quantity) if offer_item.quantity else 0.0
                
                if off_qty == req_qty:
                    status = "match"
                elif off_qty < req_qty:
                    status = "partial_quantity"
                else:
                    status = "extra" # (o 'needs_review', ajusta según tu app)
                    
                # ¡Ahorramos una llamada a la IA! Creamos el Match manualmente.
                # NOTA: Adapta las llaves aquí a los campos exactos de tu modelo ReconciliationMatch
                local_match = ReconciliationMatch(
                    request_item_id=str(req_item.id),
                    # offer_item_id=offer_item.provider_code, # Si tu modelo lo requiere
                    status=status,
                    reason="✅ Match exacto por descripción resuelto localmente (0 Tokens)."
                )
                local_matches.append(local_match)
                continue
                
        # Si no hubo match, el ítem se va a la lista de pendientes para la IA
        unmatched_offer_items.append(offer_item)

    # Identificamos qué ítems solicitados quedaron huérfanos para enviarlos como contexto
    unmatched_requested_items = [r for r in requested_items if r.id not in matched_req_ids]

    # --- C. PROCESAMIENTO POR LOTES (CHUNKING) CON OPENAI ---
    ai_matches = []
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("❌ No se encontró la variable OPENAI_API_KEY.")
    client = OpenAI(api_key=api_key)
    
    # Solo invocamos a OpenAI si quedaron ítems sin conciliar 
    if unmatched_offer_items:
        
        # Preparamos el contexto de la BD de los ítems huérfanos.
        # Esto NO se fracciona, ya que la IA siempre necesita la base completa contra la cual comparar.
        db_context = "\n".join([f"- ID: {r.id} | Desc: {r.description} | Cant: {r.quantity}" for r in unmatched_requested_items])
        
        # Parámetros del Batch
        CHUNK_SIZE = 30
        total_chunks = math.ceil(len(unmatched_offer_items) / CHUNK_SIZE)
        
        for i in range(total_chunks):
            # Extraemos el lote actual (Slice de la lista)
            chunk_items = unmatched_offer_items[i*CHUNK_SIZE : (i+1)*CHUNK_SIZE]
            offer_context = "\n".join([f"- Oferta: {item.description} | Cant: {item.quantity}" for item in chunk_items])
            
            prompt = f"""
            Eres un asistente de compras experto en conciliación semántica (Procurement).
            Aquí tienes los ítems SOLICITADOS PENDIENTES (Base de datos):
            {db_context}
            
            Aquí tienes un LOTE de {len(chunk_items)} ítems OFERTADOS (Pendientes de conciliar):
            {offer_context}
            
            Tu objetivo es conciliar de forma semántica EXCLUSIVAMENTE los {len(chunk_items)} ítems de este lote ofertado contra la lista de solicitados. 
            Busca similitudes y empareja (ej. 'Laptop 15' vs 'Ordenador Portátil 15 pulgadas').
            Asigna el estado adecuado y justifica brevemente en el campo 'reason'.
            """
            
            # Llamada al LLM
            response = client.beta.chat.completions.parse(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "Devuelve exclusivamente el mapeo estructurado del lote proporcionado."},
                    {"role": "user", "content": prompt}
                ],
                response_format=LLMReconciliationChunk
            )
            
            # Acumulamos los matches de este chunk
            ai_matches.extend(response.choices[0].message.parsed.matches)

    # --- D. CONSOLIDACIÓN DE RESULTADOS ---
    all_matches = local_matches + ai_matches

    # --- E. GENERACIÓN DE RESUMEN FINAL ---
    # Al estar particionado en lotes, dividimos la responsabilidad. Hacemos un LLM Call 
    # final muy ligero (sin inyectar los arrays completos) solo para redactar el resumen.
    summary_prompt = f"""
    Eres un analista de compras para la empresa Esolbay. Acabas de procesar una conciliación.
    Estadísticas:
    - Ítems solicitados originales en BD: {len(requested_items)}
    - Ítems ofertados en el documento: {len(offer.items)}
    - Ítems conciliados de forma exacta (Sistema Local): {len(local_matches)}
    - Ítems conciliados semánticamente por IA: {len(ai_matches)}
    
    Genera una breve 'Síntesis ejecutiva' en Markdown para el analista de compras humano evaluando el resultado general. 
    Destaca si quedaron grandes diferencias y la eficiencia del proceso híbrido. No inventes nombres de productos.
    """
    
    summary_response = client.beta.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": summary_prompt}],
        response_format=SummaryOutput
    )
    
    final_summary = summary_response.choices[0].message.parsed.markdown_summary

    # --- F. RETORNO DEL OBJETO CONSOLIDADO ---
    return LLMReconciliationOutput(
        matches=all_matches,
        markdown_summary=final_summary
    )