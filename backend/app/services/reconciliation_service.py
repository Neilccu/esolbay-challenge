import os
import math
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from openai import OpenAI
from pydantic import BaseModel, Field

from db.models import PurchaseRequestItem
from models.schemas import ProcessedOffer, ReconciliationMatch, ReconciliationResult


# ==========================================
# 1. ESQUEMAS DTO PARA EL LLM
# ==========================================
class LLMReconciliationChunk(BaseModel):
    matches: List[ReconciliationMatch]


class SummaryOutput(BaseModel):
    markdown_summary: str = Field(..., description="Síntesis ejecutiva en Markdown.")


# ==========================================
# 2. SERVICIO PRINCIPAL DE CONCILIACIÓN
# ==========================================
def reconcile_semantic_offer(db: Session, request_id: str, offer: ProcessedOffer) -> ReconciliationResult:

    # --- A. OBTENER DATOS DE LA BD ---
    try:
        requested_items = (
            db.query(PurchaseRequestItem)
            .filter(PurchaseRequestItem.request_id == request_id)
            .all()
        )
        if not requested_items:
            raise ValueError(f"No se encontraron ítems para {request_id}.")
    except SQLAlchemyError as e:
        raise RuntimeError(f"Error de BD: {str(e)}")

    # --- B. SISTEMA HÍBRIDO LOCAL (Pre-filtrado Exacto) ---
    local_matches = []
    req_dict = {
        str(r.description).strip().lower(): r for r in requested_items if r.description
    }
    matched_req_ids = set()
    matched_offer_indices = set()  # Usamos el índice, no el provider_code

    # Iteramos usando enumerate para obtener el offer_line_index real (0, 1, 2...)
    unmatched_offer_items_with_index = []

    for idx, offer_item in enumerate(offer.items):
        desc_lower = str(offer_item.description).strip().lower()
        if desc_lower in req_dict:
            req_item = req_dict[desc_lower]
            if req_item.id not in matched_req_ids:
                matched_req_ids.add(req_item.id)
                matched_offer_indices.add(idx)

                req_qty = float(req_item.quantity) if req_item.quantity else 0.0
                off_qty = float(offer_item.quantity) if offer_item.quantity else 0.0
                status = (
                    "match"
                    if off_qty == req_qty
                    else ("partial_quantity" if off_qty < req_qty else "extra")
                )

                local_matches.append(
                    ReconciliationMatch(
                        request_item_id=req_item.id,
                        offer_line_index=idx,
                        status=status,
                        reason="✅ Match exacto resuelto localmente (0 Tokens).",
                        request_item_description=req_item.description,
                        offer_item_description=offer_item.description,
                    )
                )
                continue

        # Si no hizo match, lo guardamos como tupla (indice, item) para la IA
        unmatched_offer_items_with_index.append((idx, offer_item))

    unmatched_requested_items = [
        r for r in requested_items if r.id not in matched_req_ids
    ]

    # --- C. PROCESAMIENTO IA AVANZADO CON GPT-4o ---
    ai_matches = []
    api_key = os.getenv("OPENAI_API_KEY")
    client = OpenAI(api_key=api_key)

    if unmatched_requested_items:
        # CONTEXTO: Catálogo de ofertas con su INDEX real
        offer_context = "\n".join(
            [
                f"- LÍNEA OFERTA: {idx} | Desc: {item.description} | Cant: {item.quantity}"
                for idx, item in unmatched_offer_items_with_index
            ]
        )

        CHUNK_SIZE = 40
        total_chunks = math.ceil(len(unmatched_requested_items) / CHUNK_SIZE)

        for i in range(total_chunks):
            chunk_reqs = unmatched_requested_items[
                i * CHUNK_SIZE : (i + 1) * CHUNK_SIZE
            ]
            req_context = "\n".join(
                [
                    f"- REQ ID: {r.id} | Desc: {r.description} | Cant: {r.quantity}"
                    for r in chunk_reqs
                ]
            )

            # PROMPT MEJORADO PARA GPT-4o
            prompt = f"""
Eres un Ingeniero de Compras (Procurement) senior, experto en comparar solicitudes internas con ofertas de proveedores en español.

Tu tarea es realizar un emparejamiento semántico y técnico entre cada REQ y una oferta del catálogo.

CATÁLOGO DE OFERTAS DISPONIBLES:
{offer_context}

LOTE DE SOLICITUDES A EVALUAR:
{req_context}

REGLAS DE DECISIÓN (OBLIGATORIAS):
1. Para cada REQ ID, identifica la oferta que sea equivalentes o la más claramente compatible.
2. Usa únicamente la información presente en la solicitud y en las ofertas. No inventes datos ni supongas equivalencias sin evidencia.
3. Prioriza coincidencia en este orden:
   a. Tipo de producto/servicio y función principal
   b. Especificaciones técnicas esenciales
   c. Unidad de medida y cantidad
   d. Dimensiones, capacidad, potencia, voltaje, material, norma, certificación, marca y modelo
   e. Condiciones relevantes de entrega o servicio, si forman parte del requerimiento
4. Considera equivalencia semántica solo cuando el contexto técnico haga evidente que se trata del mismo producto o uno intercambiable.
5. Si el término es ambiguo o regional, solo empareja si el contexto lo confirma claramente.
6. Si hay una discrepancia en un atributo esencial, NO hagas match.
7. Si no existe un equivalente lógico, evidente y único en el catálogo, usa:
   - status: "missing_from_offer"
   - offer_line_index: null
8. Si hay varias ofertas posibles y ninguna destaca claramente como correcta, usa:
   - status: "missing_from_offer"
   - offer_line_index: null
9. No fuerces emparejamientos por similitud superficial de palabras.
10. Responde exclusivamente en español y solo con JSON válido conforme al esquema.

CRITERIOS DE EXCLUSIÓN AUTOMÁTICA:
- Diferente tipo de producto o función principal
- Medidas/capacidad/potencia/voltaje incompatibles
- Unidad de medida incompatible
- Marca/modelo exigido y no coincidente, cuando sea obligatorio
- Norma/certificación requerida y no presente
- Oferta que no cubre el alcance solicitado

CRITERIO FINAL:
- Solo asigna "offer_line_index" si la correspondencia es clara y defendible.
- Si tienes dudas razonables, elige "missing_from_offer".
"""

            # ACTUALIZADO A gpt-4o para mayor capacidad de razonamiento semántico
            response = client.beta.chat.completions.parse(
                model="gpt-4.1",
                messages=[
                    {
                        "role": "system",
                        "content": "Eres un motor de reconciliación de compras. Debes responder exclusivamente con JSON válido y no agregar texto extra. Si no hay coincidencia segura, devuelve missing_from_offer y null.",
                    },
                    {"role": "user", "content": prompt},
                ],
                response_format=LLMReconciliationChunk,
                temperature=0,
            )

            for match in response.choices[0].message.parsed.matches:
                # Enriquecemos el match con las descripciones para el UI
                req_obj = next(
                    (r for r in chunk_reqs if r.id == match.request_item_id), None
                )
                if req_obj:
                    match.request_item_description = req_obj.description

                if match.offer_line_index is not None:
                    off_item = offer.items[match.offer_line_index]
                    match.offer_item_description = off_item.description
                    matched_offer_indices.add(match.offer_line_index)

                ai_matches.append(match)

    # --- D. DOBLE PASADA: DETECTAR OFERTAS EXTRA ---
    extra_matches = []
    for idx, offer_item in enumerate(offer.items):
        if idx not in matched_offer_indices:
            extra_matches.append(
                ReconciliationMatch(
                    request_item_id=None,
                    offer_line_index=idx,
                    status="extra",
                    reason="⚠️ Ítem ofertado que no corresponde a ninguna solicitud.",
                    request_item_description=None,
                    offer_item_description=offer_item.description,
                )
            )

    all_matches = local_matches + ai_matches + extra_matches

    # --- E. RESUMEN FINAL LIGERO ---
    summary_prompt = f"""
    Genera una breve síntesis ejecutiva para el comprador.
    Estadísticas: Solicitados: {len(requested_items)} | Ofertados: {len(offer.items)} | Matches Exactos: {len(local_matches)} | Matches IA: {len(ai_matches)} | Extras: {len(extra_matches)}
    """

    summary_response = client.beta.chat.completions.parse(
        model="gpt-4o-mini",  # Aquí sí dejamos mini porque es solo para redactar un resumen simple
        messages=[{"role": "user", "content": summary_prompt}],
        response_format=SummaryOutput,
    )

# --- F. RETORNO ESTRUCTURADO PARA EL FRONTEND ---
    return ReconciliationResult(
        offer_summary=offer,
        matches=all_matches,
        markdown_summary=summary_response.choices[0].message.parsed.markdown_summary
    )
