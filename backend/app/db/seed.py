import os
import pandas as pd
from database import engine, SessionLocal, SCENARIO
from models import Base, PurchaseRequest, PurchaseRequestItem

def seed_database():
    print(f"Iniciando el seeding para el escenario: [{SCENARIO}]...")
    
    # Crea las tablas en la BD dinámica correspondiente
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    try:
        # Construimos la ruta dinámica: backend/data/case-simple/ o backend/data/case-complex/
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        data_dir = os.path.join(base_dir, "data", SCENARIO)
        
        requests_csv = os.path.join(data_dir, "purchase_requests.csv")
        items_csv = os.path.join(data_dir, "purchase_request_items.csv")
        
        if not os.path.exists(requests_csv) or not os.path.exists(items_csv):
            print(f"❌ Error: CSVs no encontrados en la ruta: {data_dir}")
            return

        df_requests = pd.read_csv(requests_csv)
        df_items = pd.read_csv(items_csv)
        
        # Insertamos Cabeceras
        for _, row in df_requests.iterrows():
            if not db.query(PurchaseRequest).filter_by(request_id=row['request_id']).first():
                req = PurchaseRequest(request_id=row['request_id'], title=row['title'])
                db.add(req)
        
        # Insertamos Ítems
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
        print(f"✅ Seeding completado con éxito. Base de datos generada: esolbay_{SCENARIO.replace('-', '_')}.db")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Error crítico durante el seeding: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()