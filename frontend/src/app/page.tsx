"use client"; // Obligatorio: Necesitamos manejar el DOM (archivos) y el estado (useState)

import { useState, useEffect } from "react";
import ReactMarkdown from "react-markdown";

// ==========================================
// 1. END-TO-END TYPE SAFETY (Contratos)
// Reflejan exactamente nuestros esquemas Pydantic
// ==========================================
interface OfferItem {
  provider_code: string | null;
  description: string;
  quantity: number;
  price: number | null;
  observations: string | null;
}

interface ProcessedOffer {
  provider_name: string;
  items: OfferItem[];
}

interface ReconciliationMatch {
  request_item_id: number | null;
  offer_line_index: number | null;
  status: string;
  reason: string;
}

interface ReconciliationResult {
  offer_summary: ProcessedOffer;
  matches: ReconciliationMatch[];
  markdown_summary: string;
}

export default function Home() {
// ==========================================
  // 2. MANEJO DE ESTADO REACTIVO
  // ==========================================
  const [file, setFile] = useState<File | null>(null);
  const [requestId, setRequestId] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [result, setResult] = useState<ReconciliationResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [availableRequests, setAvailableRequests] = useState<{request_id: string, title: string}[]>([]);

// ==========================================
  // 3. COMUNICACIÓN CON FASTAPI
  // ==========================================
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !requestId) return;

    setLoading(true);
    setError(null);
    setResult(null);

    // Utilizamos FormData para enviar archivos binarios (multipart/form-data)
    const formData = new FormData();
    formData.append("file", file);
    formData.append("request_id", requestId);

    try {
      const response = await fetch("http://127.0.0.1:8000/api/v1/reconcile", {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Error procesando la oferta");
      }

      const data: ReconciliationResult = await response.json();
      setResult(data);
    } catch (err: unknown) { // <-- MEJORA TÉCNICA AQUÍ
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("Ocurrió un error inesperado al procesar la solicitud.");
      }
    } finally {
      setLoading(false);
    }
  };

  // Cargar las solicitudes de compra disponibles al iniciar
  useEffect(() => {
    const fetchRequests = async () => {
      try {
        const res = await fetch("http://127.0.0.1:8000/api/v1/requests");
        if (res.ok) {
          const data = await res.json();
          setAvailableRequests(data);
        }
      } catch (error) {
        console.error("Error al cargar las solicitudes:", error);
      }
    };
    fetchRequests();
  }, []);

  // ==========================================
  // 4. RENDERIZADO (Tailwind CSS)
  // ==========================================
  return (
    <main className="min-h-screen bg-gray-50 p-8 text-gray-800">
      <div className="max-w-5xl mx-auto space-y-8">
        {/* Cabecera */}
        <header className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
          <h1 className="text-3xl font-bold text-blue-900">
            Esolbay Procurement AI
          </h1>
          <p className="text-gray-500 mt-2">
            Motor de extracción y conciliación semántica de ofertas.
          </p>
        </header>

        {/* Formulario de Carga */}
        <section className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
          <form
            onSubmit={handleSubmit}
            className="flex flex-col md:flex-row gap-4 items-end"
          >
            <div className="flex-1 w-full">
              <label className="block text-sm font-medium text-gray-700 mb-1">
                ID de Solicitud (ERP)
              </label>
              <select
                value={requestId}
                onChange={(e) => setRequestId(e.target.value)}
                className="border border-gray-300 rounded-md p-2 flex-grow bg-white text-gray-800"
                required
              >
                <option value="" disabled>
                  Seleccione la solicitud de compra...
                </option>
                {availableRequests.map((req) => (
                  <option key={req.request_id} value={req.request_id}>
                    {req.request_id} - {req.title}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex-1 w-full">
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Oferta (PDF o XLSX)
              </label>
              <input
                type="file"
                accept=".pdf, .xlsx"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="w-full p-2 border border-gray-300 rounded-md bg-gray-50"
                required
              />
            </div>

            <button
              type="submit"
              disabled={loading || !file}
              className="w-full md:w-auto px-6 py-2 bg-blue-600 text-white font-semibold rounded-md hover:bg-blue-700 disabled:bg-blue-300 transition-colors"
            >
              {loading ? "Conciliando..." : "Procesar Oferta"}
            </button>
          </form>

          {error && (
            <div className="mt-4 p-4 bg-red-50 text-red-700 border border-red-200 rounded-md">
              ❌ {error}
            </div>
          )}
        </section>

        {/* Resultados */}
        {result && (
          <div className="space-y-8 animate-fade-in-up">
            {/* Trazabilidad: Resumen Ejecutivo en Markdown */}
            <section className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
              <h2 className="text-xl font-semibold text-gray-800 border-b pb-2 mb-4">
                Resumen Ejecutivo (AI)
              </h2>
              <div className="prose prose-blue max-w-none">
                <ReactMarkdown>{result.markdown_summary}</ReactMarkdown>
              </div>
            </section>

            {/* Trazabilidad: Tabla de Conciliación */}
            <section className="bg-white p-6 rounded-xl shadow-sm border border-gray-100 overflow-x-auto">
              <h2 className="text-xl font-semibold text-gray-800 border-b pb-2 mb-4">
                Detalle de Conciliación - Proveedor:{" "}
                <span className="text-blue-600">
                  {result.offer_summary.provider_name}
                </span>
              </h2>
              <table className="min-w-full divide-y divide-gray-200 text-sm">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-left font-medium text-gray-500">
                      ID Solicitud
                    </th>
                    <th className="px-4 py-3 text-left font-medium text-gray-500">
                      Línea Oferta
                    </th>
                    <th className="px-4 py-3 text-left font-medium text-gray-500">
                      Status
                    </th>
                    <th className="px-4 py-3 text-left font-medium text-gray-500">
                      Justificación Técnica
                    </th>
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-gray-200">
                  {result.matches.map((match, idx) => (
                    <tr
                      key={idx}
                      className="hover:bg-gray-50 transition-colors"
                    >
                      <td className="px-4 py-3 text-gray-900 font-mono">
                        {match.request_item_id || "N/A"}
                      </td>
                      <td className="px-4 py-3 text-gray-900 font-mono">
                        {match.offer_line_index !== null
                          ? match.offer_line_index + 1
                          : "N/A"}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`px-2 py-1 rounded-full text-xs font-semibold
                          ${
                            match.status === "match"
                              ? "bg-green-100 text-green-800"
                              : match.status === "partial_quantity"
                                ? "bg-yellow-100 text-yellow-800"
                                : match.status === "missing_from_offer"
                                  ? "bg-red-100 text-red-800"
                                  : "bg-blue-100 text-blue-800"
                          }`}
                        >
                          {match.status.replace("_", " ").toUpperCase()}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-gray-600">
                        {match.reason}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </div>
        )}
      </div>
    </main>
  );
}
