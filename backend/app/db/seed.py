import os
import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from models import Base, PurchaseRequest, PurchaseRequestItem

# Usaremos SQLite en la raíz de la carpeta backend para máxima portabilidad
DATABASE_URL = "sqlite:///./esolbay_procurement.db"

# check_same_thread=False es necesario para SQLite en entornos multihilo como FastAPI
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def seed_database():
    print("Iniciando el seeding de la base de datos...")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    try:
        # Aseguramos la ruta correcta a los CSV
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        requests_csv = os.path.join(base_dir, "data", "purchase_requests.csv")
        items_csv = os.path.join(base_dir, "data", "purchase_request_items.csv")
        
        if not os.path.exists(requests_csv) or not os.path.exists(items_csv):
            print(f"❌ Error: CSVs no encontrados en {os.path.join(base_dir, 'data')}")
            return

        df_requests = pd.read_csv(requests_csv)
        df_items = pd.read_csv(items_csv)
        
        # Insertamos Request Headers
        for _, row in df_requests.iterrows():
            if not db.query(PurchaseRequest).filter_by(request_id=row['request_id']).first():
                req = PurchaseRequest(request_id=row['request_id'], title=row['title'])
                db.add(req)
        
        # Insertamos Request Items
        for _, row in df_items.iterrows():
            if not db.query(PurchaseRequestItem).filter_by(request_id=row['request_id'], item_id=row['item_id']).first():
                item = PurchaseRequestItem(
                    request_id=row['request_id'],
                    item_id=row['item_id'],
                    description=row['description'],
                    quantity=row['quantity'],
                    unit=row['unit']
                )
                db.add(item)
                
        db.commit()
        print("✅ Seeding completado con éxito.")
    except Exception as e:
        db.rollback()
        print(f"❌ Error durante el seeding: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()