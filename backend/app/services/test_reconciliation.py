import os
import sys
import json

# Resolución dinámica de rutas para poder ejecutar el script desde la terminal
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(BASE_DIR, "app"))

from db.database import SessionLocal, SCENARIO
from services.document_parser import extract_text_from_file
from services.llm_extractor import parse_offer_with_ai
from services.reconciliation_service import reconcile_semantic_offer

def run_reconciliation_test():
    print(f"🔄 Iniciando prueba END-TO-END de Conciliación para: [{SCENARIO}]\n")

    # 1. Configuración dinámica según el escenario activo
    if SCENARIO == "case-simple":
        request_id = "REQ-OFI-2026-001"
        file_name = "oferta_comercial_oficinas.pdf"
    else:
        request_id = "REQ-MOP-2026-001"
        file_name = "oferta_mantenimiento_integral.pdf"

    file_path = os.path.join(BASE_DIR, "data", SCENARIO, "offers", file_name)

    if not os.path.exists(file_path):
        print(f"❌ Error: Archivo de oferta no encontrado en {file_path}")
        return

    # 2. Inicializar conexión a Base de Datos (Simulando Inyección de Dependencias)
    db = SessionLocal()
    
    try:
        # FASE 1: Extracción de texto
        print("📄 1/3 - Leyendo el documento físico...")
        raw_text = extract_text_from_file(file_path)

        # FASE 2: Extracción Estructurada con IA
        print("🧠 2/3 - Extrayendo ítems de la oferta (OpenAI)...")
        offer = parse_offer_with_ai(raw_text)
        print(f"   -> Proveedor identificado: {offer.provider_name}")
        print(f"   -> Ítems encontrados: {len(offer.items)}")

        # FASE 3: Conciliación Semántica (El Core)
        print(f"⚖️ 3/3 - Conciliando contra la solicitud {request_id} en Base de Datos...")
        reconciliation_result = reconcile_semantic_offer(db, request_id, offer)

        # IMPRESIÓN DE RESULTADOS
        print("\n✅ ¡Conciliación Exitosa! Mostrando resumen en Markdown generado por IA:\n")
        print("="*60)
        print(reconciliation_result.markdown_summary)
        print("="*60)

        print("\n📊 Muestra de Mapeos (Primeros 3):")
        for match in reconciliation_result.matches[:3]:
            # Convertimos cada match a dict para imprimirlo bonito
            print(json.dumps(match.model_dump(), indent=2, ensure_ascii=False))

    except Exception as e:
        print(f"\n❌ Error Crítico durante la prueba: {e}")
    finally:
        # Siempre debemos cerrar la conexión a la base de datos
        db.close()

if __name__ == "__main__":
    run_reconciliation_test()