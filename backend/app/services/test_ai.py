import os
import sys
import json

# ==========================================
# TRUCO SENIOR: Resolución dinámica de rutas
# ==========================================
# Como ejecutaremos esto directo desde la consola y no a través de FastAPI,
# necesitamos agregar el directorio 'backend/app' al sys.path para que 
# Python reconozca nuestros módulos 'services', 'models' y 'db'.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP_DIR = os.path.join(BASE_DIR, "app")
sys.path.append(APP_DIR)

from services.document_parser import extract_text_from_file
from services.llm_extractor import parse_offer_with_ai
from db.database import SCENARIO

def run_ai_test():
    print(f"🤖 Iniciando prueba de IA para el escenario: [{SCENARIO}]...\n")

    # 1. Resolver el archivo a probar dinámicamente según el entorno
    file_name = "oferta_comercial_oficinas.pdf" if SCENARIO == "case-simple" else "oferta_mantenimiento_integral.pdf"
    file_path = os.path.join(BASE_DIR, "data", SCENARIO, "offers", file_name)

    if not os.path.exists(file_path):
        print(f"❌ Error Crítico: No se encontró el archivo de prueba en la ruta:\n{file_path}")
        print("Asegúrate de haber extraído la carpeta 'offers' del .zip en esa ubicación.")
        return

    try:
        # 2. Probar la fase de extracción (Lector PDF/XLSX)
        print(f"📄 1/2 - Extrayendo texto puro de: {file_name}")
        raw_text = extract_text_from_file(file_path)
        
        print(f"✅ Texto extraído exitosamente. Longitud: {len(raw_text)} caracteres.")
        print(f"--- Muestra del texto crudo (primeros 300 caracteres) ---")
        print(f"\n{raw_text[:300]}...\n")
        print("-" * 60)

        # 3. Probar la fase de Inteligencia Artificial (OpenAI)
        print("\n🧠 2/2 - Enviando texto a OpenAI (gpt-4o-mini)... esto puede tardar unos segundos.")
        structured_offer = parse_offer_with_ai(raw_text)

        # 4. Mostrar el resultado de la validación estricta de Pydantic
        print("\n✅ ¡ÉXITO! OpenAI ha devuelto un modelo estructurado y validado.")
        print("--- Resultado JSON (Mapeado por Pydantic) ---")
        
        # Convertimos el modelo Pydantic a diccionario y lo imprimimos formateado
        # ensure_ascii=False evita que los acentos o caracteres en español se rompan
        json_result = json.dumps(structured_offer.model_dump(), indent=2, ensure_ascii=False)
        print(json_result)
        
    except Exception as e:
        print(f"\n❌ Se produjo una excepción no controlada: {e}")

if __name__ == "__main__":
    run_ai_test()