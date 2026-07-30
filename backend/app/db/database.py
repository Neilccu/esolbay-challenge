import os
import sys
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# Truco Senior: Calculamos la ruta absoluta al directorio 'backend' 
# Esto garantiza que siempre encuentre el .env sin importar desde qué carpeta ejecutes el script.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENV_PATH = os.path.join(BASE_DIR, ".env")

# Aplicamos try/except para capturar errores de codificación o permisos
try:
    # Explicitamente le decimos que lea en utf-8
    load_dotenv(dotenv_path=ENV_PATH, encoding="utf-8")
except UnicodeDecodeError:
    print("❌ ERROR CRÍTICO: El archivo .env tiene una codificación incorrecta. Debe ser UTF-8.")
    sys.exit(1) # Detenemos la ejecución limpiamente
except Exception as e:
    print(f"⚠️ ADVERTENCIA: Error al cargar el archivo .env: {e}")

# Obtenemos el escenario (Fallback a 'case-simple' por seguridad)
SCENARIO = os.getenv("ACTIVE_SCENARIO", "case-simple")

# Construimos la base de datos dentro de la carpeta 'backend'
db_filename = SCENARIO.replace("-", "_")
db_path = os.path.join(BASE_DIR, f"esolbay_{db_filename}.db")
DATABASE_URL = f"sqlite:///{db_path}"

# Inicializamos el motor
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    """Generador de dependencias para inyectar la sesión en los endpoints de FastAPI"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()