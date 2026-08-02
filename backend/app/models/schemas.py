from pydantic import BaseModel, Field
from typing import List, Optional

class OfferItem(BaseModel):
    """Representa un único ítem extraído del PDF/XLSX del proveedor"""
    provider_code: Optional[str] = Field(None, description="Código del ítem según el proveedor")
    description: str = Field(..., description="Descripción literal del producto en la oferta")
    quantity: float = Field(..., description="Cantidad ofrecida")
    price: Optional[float] = Field(None, description="Precio unitario si está presente")
    observations: Optional[str] = Field(None, description="Notas relevantes o condiciones extraídas")

class ProcessedOffer(BaseModel):
    """Cabecera de la oferta extraída y parseada"""
    provider_name: str = Field(..., description="Nombre del proveedor identificado")
    items: List[OfferItem] = Field(..., description="Lista de ítems encontrados")

class ReconciliationMatch(BaseModel):
    """El núcleo del challenge: la relación semántica entre lo pedido y lo ofertado"""
    request_item_id: Optional[int] = Field(None, description="ID del ítem en la solicitud. Null si es ítem extra.")
    offer_line_index: Optional[int] = Field(None, description="Índice en la oferta. Null si faltó en la oferta.")
    status: str = Field(..., description="Valores permitidos: match, partial_quantity, missing_from_offer, extra, semantic_match")
    reason: str = Field(..., description="Justificación técnica corta (Ej: 'Misma necesidad, diferente vocabulario')")
    request_item_description: str | None = None
    offer_item_description: str | None = None

# ==========================================
# LO QUE FALTABA: EL DTO DE RESPUESTA (Response Model)
# ==========================================
class ReconciliationResult(BaseModel):
    """Resultado consolidado que la API devolverá al Frontend (Next.js)"""
    offer_summary: ProcessedOffer
    matches: List[ReconciliationMatch]
    markdown_summary: str = Field(..., description="Síntesis ejecutiva y clara para el comprador, en formato Markdown.")