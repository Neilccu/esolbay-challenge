import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# Cargamos las variables del archivo .env
load_dotenv()

# Obtenemos el escenario activo, por defecto 'case-simple' si no existe
SCENARIO = os.getenv("ACTIVE_SCENARIO", "case-simple")

# Generamos un nombre de archivo dinámico basado en el escenario
db_filename = SCENARIO.replace("-", "_")
DATABASE_URL = f"sqlite:///./esolbay_{db_filename}.db"

# Inicializamos el motor. check_same_thread=False es vital para SQLite + FastAPI
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    """
    Dependency generator para FastAPI. 
    Asegura que la conexión se abra y cierre correctamente en cada petición.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()