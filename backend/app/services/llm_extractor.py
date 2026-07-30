import os
import sys
from openai import OpenAI

# Ajuste de path para los modelos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models.schemas import ProcessedOffer

def parse_offer_with_ai(raw_text: str) -> ProcessedOffer:
    """
    Toma el texto extraído del documento y utiliza OpenAI Structured Outputs
    para devolver un objeto ProcessedOffer 100% tipado y predecible.
    """
    
    # INICIALIZACIÓN PEREZOSA (Lazy Initialization)
    # Al instanciar el cliente aquí adentro, nos aseguramos de que 
    # las variables de entorno ya hayan sido cargadas previamente por la aplicación.
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("❌ No se encontró la variable OPENAI_API_KEY en el entorno.")
    
    client = OpenAI(api_key=api_key)

    prompt = f"""
    Eres un agente experto en 'Procurement Operations'. 
    Tu tarea es leer el texto crudo extraído de la oferta comercial de un proveedor y estructurarlo.
    
    INSTRUCCIONES ESTRICTAS:
    1. Extrae el nombre del proveedor y el monto total (si aparece explícitamente).
    2. Identifica la lista de TODOS los ítems ofertados. 
    3. Para cada ítem, extrae: código del proveedor (si existe), descripción exacta tal cual aparece, cantidad ofrecida, precio unitario (si existe), y cualquier observación relevante.
    4. NO inventes datos. Si un campo no existe, déjalo como nulo o vacío.
    
    TEXTO CRUDO DE LA OFERTA:
    {raw_text}
    """
    
    try:
        response = client.beta.chat.completions.parse(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Eres un extractor de datos de compras. Debes responder estrictamente con el formato JSON requerido."},
                {"role": "user", "content": prompt}
            ],
            response_format=ProcessedOffer,
            temperature=0.1
        )
        
        return response.choices[0].message.parsed
        
    except Exception as e:
        raise RuntimeError(f"Fallo en la comunicación con la IA o el parseo: {str(e)}")