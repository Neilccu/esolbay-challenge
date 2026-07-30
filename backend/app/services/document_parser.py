import fitz  # PyMuPDF
import pandas as pd

def extract_text_from_file(file_path: str) -> str:
    """
    Punto de entrada único. Determina la estrategia de extracción
    basado en la extensión del archivo.
    """
    if file_path.lower().endswith('.pdf'):
        return _extract_from_pdf(file_path)
    elif file_path.lower().endswith('.xlsx'):
        return _extract_from_excel(file_path)
    else:
        raise ValueError("Formato no soportado. Use PDF o XLSX.")

def _extract_from_pdf(file_path: str) -> str:
    """Extrae texto de un PDF manteniendo un orden lógico de lectura."""
    try:
        doc = fitz.open(file_path)
        text_blocks = []
        for page in doc:
            # get_text("text") extrae el texto respetando los saltos de línea
            text_blocks.append(page.get_text("text"))
        return "\n--- Salto de Página ---\n".join(text_blocks)
    except Exception as e:
        raise RuntimeError(f"Error procesando el PDF: {str(e)}")

def _extract_from_excel(file_path: str) -> str:
    """
    Lee todas las hojas de un Excel y las convierte en una representación
    tabular en texto para que el LLM pueda interpretar filas y columnas.
    """
    try:
        # sheet_name=None carga todas las hojas en un diccionario
        df_dict = pd.read_excel(file_path, sheet_name=None)
        text_blocks = []
        for sheet_name, df in df_dict.items():
            # Eliminamos filas o columnas completamente vacías para ahorrar tokens
            df_cleaned = df.dropna(how='all').dropna(axis=1, how='all')
            if not df_cleaned.empty:
                text_blocks.append(f"--- HOJA: {sheet_name} ---\n{df_cleaned.to_string(index=False)}")
        return "\n\n".join(text_blocks)
    except Exception as e:
        raise RuntimeError(f"Error procesando el XLSX: {str(e)}")