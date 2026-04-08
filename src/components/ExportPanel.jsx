import { useState } from 'react'
import { getAlbaranesByMonth } from '../services/albaranCrud.js'
import { generateExcel } from '../services/excelExport.js'
import { SHEET_COLUMNS } from '../services/classifier.js'

const CURRENT_YEAR = new Date().getFullYear()
const MONTHS = [
  { value: 1, label: 'Enero' },
  { value: 2, label: 'Febrero' },
  { value: 3, label: 'Marzo' },
  { value: 4, label: 'Abril' },
  { value: 5, label: 'Mayo' },
  { value: 6, label: 'Junio' },
  { value: 7, label: 'Julio' },
  { value: 8, label: 'Agosto' },
  { value: 9, label: 'Septiembre' },
  { value: 10, label: 'Octubre' },
  { value: 11, label: 'Noviembre' },
  { value: 12, label: 'Diciembre' },
]

export default function ExportPanel() {
  const [hospital] = useState('Alicante')
  const [month, setMonth] = useState(new Date().getMonth() + 1)
  const [year, setYear] = useState(CURRENT_YEAR)
  const [preview, setPreview] = useState(null)
  const [loading, setLoading] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [error, setError] = useState(null)

  async function handlePreview() {
    setLoading(true)
    setError(null)
    setPreview(null)

    const result = await getAlbaranesByMonth(hospital, year, month)
    if (result.error) {
      setError(result.error)
      setLoading(false)
      return
    }

    // Count per hoja
    const counts = {}
    for (const a of result.data) {
      const h = a.hoja || 'sin clasificar'
      counts[h] = (counts[h] || 0) + 1
    }

    setPreview({ total: result.data.length, counts, data: result.data })
    setLoading(false)
  }

  async function handleExport() {
    if (!preview || preview.total === 0) return

    setExporting(true)
    setError(null)

    try {
      await generateExcel(preview.data, hospital, year, month)
    } catch (err) {
      setError('Error al generar el archivo Excel')
    } finally {
      setExporting(false)
    }
  }

  const years = []
  for (let y = CURRENT_YEAR; y >= CURRENT_YEAR - 2; y--) {
    years.push(y)
  }

  return (
    <div className="px-4 py-6 max-w-lg mx-auto h-full overflow-y-auto">
      <h2 className="text-xl font-semibold text-gray-800 mb-6">Exportar Excel</h2>

      {/* Hospital (fixed for MVP) */}
      <div className="mb-4">
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Hospital
        </label>
        <div className="px-3 py-2.5 border border-gray-200 rounded-lg bg-gray-50 text-gray-700">
          H. {hospital}
        </div>
      </div>

      {/* Month */}
      <div className="mb-4">
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Mes
        </label>
        <select
          value={month}
          onChange={(e) => {
            setMonth(Number(e.target.value))
            setPreview(null)
          }}
          className="w-full px-3 py-2.5 border border-gray-300 rounded-lg text-gray-800 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          {MONTHS.map((m) => (
            <option key={m.value} value={m.value}>
              {m.label}
            </option>
          ))}
        </select>
      </div>

      {/* Year */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Ano
        </label>
        <select
          value={year}
          onChange={(e) => {
            setYear(Number(e.target.value))
            setPreview(null)
          }}
          className="w-full px-3 py-2.5 border border-gray-300 rounded-lg text-gray-800 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          {years.map((y) => (
            <option key={y} value={y}>
              {y}
            </option>
          ))}
        </select>
      </div>

      {/* Preview button */}
      <button
        onClick={handlePreview}
        disabled={loading}
        className="w-full py-3 bg-gray-100 text-gray-700 rounded-xl font-medium hover:bg-gray-200 transition-colors disabled:opacity-50 mb-4"
      >
        {loading ? (
          <span className="flex items-center justify-center gap-2">
            <div className="animate-spin rounded-full h-4 w-4 border-2 border-gray-500 border-t-transparent" />
            Cargando...
          </span>
        ) : (
          'Ver resumen'
        )}
      </button>

      {/* Error */}
      {error && (
        <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg">
          <p className="text-red-700 text-sm">{error}</p>
        </div>
      )}

      {/* Preview results */}
      {preview && (
        <div className="mb-6">
          {preview.total === 0 ? (
            <div className="text-center py-8 bg-yellow-50 rounded-xl border border-yellow-200">
              <p className="text-yellow-700 font-medium">
                No hay albaranes para exportar
              </p>
              <p className="text-yellow-600 text-sm mt-1">
                {MONTHS.find((m) => m.value === month)?.label} {year} - H.{' '}
                {hospital}
              </p>
            </div>
          ) : (
            <>
              <div className="bg-blue-50 rounded-xl border border-blue-200 p-4">
                <p className="text-blue-800 font-semibold mb-3">
                  {preview.total} albaran{preview.total !== 1 ? 'es' : ''} encontrados
                </p>
                <div className="space-y-1.5">
                  {Object.keys(SHEET_COLUMNS).map((hoja) => {
                    const count = preview.counts[hoja]
                    if (!count) return null
                    return (
                      <div
                        key={hoja}
                        className="flex justify-between text-sm"
                      >
                        <span className="text-gray-700">{hoja}</span>
                        <span className="text-blue-700 font-medium">
                          {count}
                        </span>
                      </div>
                    )
                  })}
                  {preview.counts['sin clasificar'] > 0 && (
                    <div className="flex justify-between text-sm">
                      <span className="text-gray-500">Sin clasificar</span>
                      <span className="text-gray-500 font-medium">
                        {preview.counts['sin clasificar']}
                      </span>
                    </div>
                  )}
                </div>
              </div>

              {/* Export button */}
              <button
                onClick={handleExport}
                disabled={exporting}
                className="w-full mt-4 py-3 bg-blue-600 text-white rounded-xl font-medium hover:bg-blue-700 transition-colors disabled:opacity-50 flex items-center justify-center gap-2"
              >
                {exporting ? (
                  <>
                    <div className="animate-spin rounded-full h-5 w-5 border-2 border-white border-t-transparent" />
                    Generando...
                  </>
                ) : (
                  <>
                    <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                    </svg>
                    Exportar Excel
                  </>
                )}
              </button>
            </>
          )}
        </div>
      )}
    </div>
  )
}
