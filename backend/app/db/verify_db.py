import pandas as pd
from database import engine, SCENARIO

def verify_data():
    print(f"🔍 Conectando a la base de datos del escenario: [{SCENARIO}]...")
    
    try:
        # Configuramos Pandas para que formatee bien la salida en la terminal
        # Evitamos que trunque las columnas si la pantalla es estrecha
        pd.set_option('display.max_columns', None)
        pd.set_option('display.width', 1000)
        
        # Pandas tiene una función excelente para ejecutar queries SQL directas
        # Le pasamos nuestra query y el 'engine' de SQLAlchemy que ya configuramos
        df_requests = pd.read_sql("SELECT * FROM purchase_requests", engine)
        df_items = pd.read_sql("SELECT * FROM purchase_request_items", engine)
        
        print("\n=== CABECERAS DE SOLICITUD (purchase_requests) ===")
        if df_requests.empty:
            print("⚠️ La tabla está vacía.")
        else:
            print(df_requests)
        
        print("\n=== MUESTRA DE ÍTEMS (Primeros 10 de purchase_request_items) ===")
        if df_items.empty:
            print("⚠️ La tabla está vacía.")
        else:
            # Usamos head(10) para no saturar la terminal si hay cientos de registros
            print(df_items.head(10))
            
        print(f"\n📊 Verificación exitosa: Se encontraron {len(df_items)} ítems en total para la solicitud.")
        
    except Exception as e:
        # Manejo de errores en caso de que la BD no exista o la sintaxis falle
        print(f"❌ Error al consultar la base de datos: {e}")

if __name__ == "__main__":
    verify_data()