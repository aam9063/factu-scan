import { useState, useRef } from 'react'
import { useAppContext } from '../context/AppContext'
import { scanAlbaran } from '../services/scannerService.js'
import ReviewForm from './ReviewForm'

export default function Scanner() {
  const { setLoading, loading } = useAppContext()
  const [preview, setPreview] = useState(null)
  const [extractedData, setExtractedData] = useState(null)
  const [confianza, setConfianza] = useState(null)
  const [error, setError] = useState(null)
  const inputRef = useRef(null)

  function handleFileChange(e) {
    const file = e.target.files?.[0]
    if (!file) return

    setError(null)
    setExtractedData(null)

    const reader = new FileReader()
    reader.onload = async (ev) => {
      const base64 = ev.target.result
      setPreview(base64)
      setLoading(true)

      try {
        const result = await scanAlbaran(base64)
        if (result.success) {
          setExtractedData(result.data)
          setConfianza(result.confianza || 'alta')
        } else {
          setError(result.error || 'Error al procesar la imagen')
        }
      } catch (err) {
        setError('Error inesperado. Intenta de nuevo.')
      } finally {
        setLoading(false)
      }
    }
    reader.readAsDataURL(file)
  }

  function handleRetry() {
    setPreview(null)
    setExtractedData(null)
    setConfianza(null)
    setError(null)
    if (inputRef.current) {
      inputRef.current.value = ''
    }
  }

  function handleDiscard() {
    handleRetry()
  }

  function handleSaved() {
    handleRetry()
  }

  // Show review form when we have extracted data
  if (extractedData) {
    return (
      <ReviewForm
        initialData={extractedData}
        confianza={confianza}
        onDiscard={handleDiscard}
        onSaved={handleSaved}
      />
    )
  }

  return (
    <div className="flex flex-col items-center justify-center px-4 py-8 h-full overflow-y-auto">
      <h2 className="text-xl font-semibold text-gray-800 mb-6">Escanear albaran</h2>

      {/* Camera input */}
      <label className="w-full max-w-sm cursor-pointer">
        <div className="flex flex-col items-center justify-center border-2 border-dashed border-blue-300 rounded-2xl p-8 bg-blue-50 hover:bg-blue-100 transition-colors">
          <svg xmlns="http://www.w3.org/2000/svg" className="h-16 w-16 text-blue-500 mb-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M3 9a2 2 0 012-2h.93a2 2 0 001.664-.89l.812-1.22A2 2 0 0110.07 4h3.86a2 2 0 011.664.89l.812 1.22A2 2 0 0018.07 7H19a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9z" />
            <path strokeLinecap="round" strokeLinejoin="round" d="M15 13a3 3 0 11-6 0 3 3 0 016 0z" />
          </svg>
          <span className="text-blue-600 font-medium text-lg">Tomar foto del albaran</span>
          <span className="text-gray-500 text-sm mt-1">Pulsa para abrir la camara</span>
        </div>
        <input
          ref={inputRef}
          type="file"
          accept="image/*"
          capture="environment"
          onChange={handleFileChange}
          className="hidden"
        />
      </label>

      {/* Loading state */}
      {loading && (
        <div className="mt-8 flex flex-col items-center">
          {preview && (
            <img
              src={preview}
              alt="Vista previa"
              className="w-48 h-48 object-cover rounded-xl mb-4 shadow"
            />
          )}
          <div className="animate-spin rounded-full h-10 w-10 border-4 border-blue-500 border-t-transparent" />
          <p className="text-gray-600 mt-3">Procesando imagen...</p>
        </div>
      )}

      {/* Error state */}
      {error && !loading && (
        <div className="mt-8 w-full max-w-sm">
          {preview && (
            <img
              src={preview}
              alt="Vista previa"
              className="w-48 h-48 object-cover rounded-xl mb-4 mx-auto shadow"
            />
          )}
          <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-center">
            <p className="text-red-700 font-medium mb-3">{error}</p>
            <button
              onClick={handleRetry}
              className="bg-red-600 text-white px-6 py-2 rounded-lg font-medium hover:bg-red-700 transition-colors"
            >
              Reintentar
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
