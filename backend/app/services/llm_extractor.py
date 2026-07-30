import os
from openai import OpenAI
import sys

# Ajuste de path para que encuentre la carpeta models si lo corremos suelto
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models.schemas import ProcessedOffer

# OpenAI() buscará automáticamente la variable OPENAI_API_KEY en tu entorno (.env)
# Asumiremos que el endpoint principal ya cargó load_dotenv(), o lo hará FastAPI
client = OpenAI()

def parse_offer_with_ai(raw_text: str) -> ProcessedOffer:
    """
    Toma el texto extraído del documento y utiliza OpenAI Structured Outputs
    para devolver un objeto ProcessedOffer 100% tipado y predecible.
    """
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
        # Usamos .beta.chat.completions.parse para forzar el retorno a un esquema Pydantic
        # gpt-4o-mini es rápido, barato y perfecto para tareas de extracción estructurada
        response = client.beta.chat.completions.parse(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Eres un extractor de datos de compras. Debes responder estrictamente con el formato JSON requerido."},
                {"role": "user", "content": prompt}
            ],
            response_format=ProcessedOffer,
            temperature=0.1 # Temperatura baja = respuestas más deterministas y menos creativas
        )
        
        # El SDK ya nos devuelve una instancia validada de nuestro modelo ProcessedOffer
        return response.choices[0].message.parsed
        
    except Exception as e:
        # Aquí registraríamos el error en Sentry (parte de su stack) si estuviéramos en prod.
        raise RuntimeError(f"Fallo en la comunicación con la IA o el parseo: {str(e)}")