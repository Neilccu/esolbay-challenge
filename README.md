# Esolbay - AI Procurement Operations Challenge

Este repositorio contiene la solución técnica para el desafío de **Procesamiento y Conciliación de Ofertas con IA**. El objetivo principal es procesar documentos de ofertas (PDF/XLSX), extraer sus datos no estructurados mediante Inteligencia Artificial y conciliarlos semánticamente contra solicitudes de compra almacenadas en una base de datos.

## 🏗️ Arquitectura del Proyecto

El proyecto está diseñado bajo una arquitectura de monorepo, separando claramente las responsabilidades lógicas y aplicando el principio de Responsabilidad Única (SOLID).

### Backend (Python / FastAPI)
- **Framework:** FastAPI (Elegido por su alto rendimiento, validación nativa y generación de documentación OpenAPI automática).
- **IA Engine:** OpenAI (`gpt-4.1-mini`). Se utiliza el patrón de **Structured Outputs** vía Pydantic para forzar a la IA a devolver esquemas de datos deterministas, eliminando el riesgo de alucinaciones en la estructura del JSON.
- **Base de Datos:** SQLite con **SQLAlchemy** (ORM). Se optó por SQLite para este challenge por su naturaleza *Zero-Config*, permitiendo a los evaluadores ejecutar el proyecto inmediatamente sin instalar motores transaccionales pesados, pero manteniendo el código 100% compatible con migraciones futuras a SQL Server o PostgreSQL.
- **Data Ingestion:** `PyMuPDF` para extraer la capa de texto de los PDFs y `pandas` para transformar las hojas de cálculo XLSX.

### Frontend (Next.js / React)
- **Framework:** Next.js (App Router).
- **Estilos:** Tailwind CSS para una interfaz minimalista y responsiva.
- **Tipado:** TypeScript con interfaces estrictas que espejean los DTOs (Data Transfer Objects) del backend para garantizar un *End-to-End Type Safety*.
- **Renderizado:** Componentes de cliente (*Client Components*) para gestionar el estado asíncrono y la carga *multipart/form-data*. Uso de `react-markdown` para presentar la síntesis generada por el motor de razonamiento de la IA.

## ⚙️ Configuración Inicial y Escenarios

El sistema soporta múltiples escenarios de evaluación, aislando los contextos de datos para no corromper las pruebas.

### 1. Variables de Entorno
Copia el archivo `.env.example` ubicado en la carpeta `backend/`, renómbralo a `.env` y configura tu llave de OpenAI:

```env
ACTIVE_SCENARIO=case-simple
OPENAI_API_KEY=tu_api_key_real_aqui
```

### 2. Manejo de Escenarios
Para alternar entre el escenario simple y el complejo, modifica el valor de `ACTIVE_SCENARIO` en tu archivo `.env`:
- `ACTIVE_SCENARIO=case-simple` (Carga la solicitud de 6 ítems).
- `ACTIVE_SCENARIO=case-complex` (Carga la solicitud anual de 220 ítems).

> **Nota Arquitectónica:** Al cambiar este valor, el backend generará y consumirá automáticamente una base de datos SQLite aislada (ej. `esolbay_case_simple.db`) para evitar el cruce de información semántica entre pruebas.

## 🚀 Guía de Ejecución Rápida

### 1. Despliegue del Backend
Abre una terminal, navega a la carpeta `backend/` y ejecuta los siguientes comandos:

```bash
# Crear y activar entorno virtual
python -m venv venv

# Windows:
.\venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# Instalar dependencias
pip install -r requirements.txt

# Inicializar y poblar la base de datos con los CSV del escenario activo
python app/db/seed.py

# Levantar el servidor de la API REST
uvicorn main:app --app-dir app --reload
```
La API estará disponible en `http://127.0.0.1:8000`.
Swagger UI (Documentación): `http://127.0.0.1:8000/docs`.

### 2. Despliegue del Frontend
Abre una nueva terminal, navega a la carpeta `frontend/` y ejecuta:

```bash
npm install
npm run dev
```
La aplicación web estará disponible en `http://localhost:3000`.

## 🧪 Herramientas de Testing y Trazabilidad

Se desarrollaron scripts internos de pruebas (TDD) para validar componentes de forma aislada. Deben ejecutarse desde la carpeta `backend/` con el entorno virtual activo:

- **Test de Semilla de Datos (`verify_db.py`):**
  Valida que los CSV se insertaron correctamente. Imprime una tabla estructurada en la terminal leyendo directamente desde SQLite usando pandas.
  ```bash
  python app/db/verify_db.py
  ```

- **Test del Parser de Documentos e IA (`test_ai.py`):**
  Simula la extracción cruda de un PDF/XLSX y su posterior mapeo mediante OpenAI Structured Outputs, sin interactuar con la base de datos.
  ```bash
  python app/services/test_ai.py
  ```

- **Test del Motor de Conciliación (`test_reconciliation.py`):**
  Ejecuta el flujo End-to-End por consola. Cruza la oferta extraída contra el inventario solicitado en la BD, exponiendo el motor de razonamiento (status y justificación de match).
  ```bash
  python app/services/test_reconciliation.py
  ```

- **Test Unitarios de API (`pytest`):**
  Garantiza el correcto manejo de errores HTTP y caídas de base de datos sobrescribiendo las dependencias de FastAPI (Mocking).
  ```bash
  pytest app/tests/
  ```
