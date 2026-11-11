import { useState } from 'react'
import { useAppContext } from '../context/AppContext'
import { classify } from '../services/classifier.js'
import { saveAlbaran, updateAlbaran } from '../services/albaranCrud.js'

const FIELDS = [
  { key: 'fecha', label: 'Fecha', type: 'date', required: true },
  { key: 'remitente', label: 'Remitente', type: 'text', required: true },
  { key: 'departamento_remitente', label: 'Departamento remitente', type: 'text', required: false },
  { key: 'destinatario', label: 'Destinatario', type: 'text', required: true },
  { key: 'mercancia', label: 'Mercancia', type: 'text', required: false },
  { key: 'bultos', label: 'Bultos', type: 'number', required: false },
  { key: 'kilos', label: 'Kilos', type: 'number', required: false },
  { key: 'tipo_envio', label: 'Tipo de envio', type: 'text', required: false },
  { key: 'expedicion', label: 'Expedición', type: 'text', required: false },
]

const CONFIANZA_COLORS = {
  alta: 'bg-green-100 text-green-800',
  media: 'bg-yellow-100 text-yellow-800',
  baja: 'bg-red-100 text-red-800',
}

export default function ReviewForm({
  initialData = {},
  confianza = null,
  onDiscard,
  onSaved,
  editMode = false,
  editId = null,
}) {
  const { setActiveTab, setAlbaranes, albaranes } = useAppContext()
  const [formData, setFormData] = useState(() => {
    try {
      return {
        fecha: initialData.fecha || '',
        remitente: initialData.remitente || '',
        departamento_remitente: initialData.departamento_remitente || '',
        destinatario: initialData.destinatario || '',
        mercancia: initialData.mercancia || '',
        bultos: initialData.bultos != null ? initialData.bultos : '',
        kilos: initialData.kilos != null ? initialData.kilos : '',
        tipo_envio: initialData.tipo_envio || '',
        expedicion: initialData.expedicion || '',
      }
    } catch (e) {
      console.error('ReviewForm init error:', e, initialData)
      return { fecha: '', remitente: '', departamento_remitente: '', destinatario: '', mercancia: '', bultos: '', kilos: '', tipo_envio: '', expedicion: '' }
    }
  })

  const [classification, setClassification] = useState(() => classify(formData))
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)
  const [validationErrors, setValidationErrors] = useState({})

  function handleChange(key, value) {
    const updated = { ...formData, [key]: value }
    setFormData(updated)
    setClassification(classify(updated))
    // Clear validation error for this field
    if (validationErrors[key]) {
      setValidationErrors((prev) => {
        const next = { ...prev }
        delete next[key]
        return next
      })
    }
  }

  function validate() {
    const errors = {}
    for (const field of FIELDS) {
      if (field.required && !formData[field.key]?.toString().trim()) {
        errors[field.key] = 'Campo obligatorio'
      }
    }
    setValidationErrors(errors)
    return Object.keys(errors).length === 0
  }

  async function handleSave() {
    if (!validate()) return

    setSaving(true)
    setError(null)

    const payload = {
      ...formData,
      bultos: formData.bultos ? Number(formData.bultos) : null,
      kilos: formData.kilos ? Number(formData.kilos) : null,
      hospital: 'Alicante',
      hoja: classification.hoja,
      codigo_tipo: classification.codigo,
      confianza_ocr: confianza || 'alta',
    }

    try {
      let result
      if (editMode && editId) {
        result = await updateAlbaran(editId, payload)
      } else {
        result = await saveAlbaran(payload)
      }

      if (result.error) {
        setError(result.error)
      } else {
        // Update local state
        if (editMode && editId) {
          setAlbaranes(
            albaranes.map((a) => (a.id === editId ? result.data : a))
          )
        } else {
          setAlbaranes([result.data, ...albaranes])
        }
        if (onSaved) {
          onSaved()
        }
        setActiveTab('albaranes')
      }
    } catch (err) {
      setError('Error al guardar. Intenta de nuevo.', err)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="px-4 py-6 pb-20 max-w-lg mx-auto">
      <h2 className="text-xl font-semibold text-gray-800 mb-4">
        {editMode ? 'Editar albaran' : 'Revisar datos'}
      </h2>

      {/* Confidence indicator */}
      {confianza && !editMode && (
        <div className="mb-4">
          <span
            className={`inline-block px-3 py-1 rounded-full text-sm font-medium ${
              CONFIANZA_COLORS[confianza] || CONFIANZA_COLORS.media
            }`}
          >
            Confianza OCR: {confianza}
          </span>
        </div>
      )}

      {/* Classification badge */}
      <div className="mb-5 p-3 bg-blue-50 rounded-xl border border-blue-200">
        <p className="text-sm text-gray-600">Clasificacion automatica:</p>
        <p className="font-semibold text-blue-700">
          {classification.hoja || 'Sin clasificar'}
          {classification.codigo && (
            <span className="text-blue-500 font-normal ml-2">
              (Tipo {classification.codigo})
            </span>
          )}
        </p>
      </div>

      {/* Form fields */}
      <div className="space-y-4">
        {FIELDS.map((field) => (
          <div key={field.key}>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              {field.label}
              {field.required && <span className="text-red-500 ml-1">*</span>}
            </label>
            <input
              type={field.type}
              value={formData[field.key]}
              onChange={(e) => handleChange(field.key, e.target.value)}
              className={`w-full px-3 py-2.5 border rounded-lg text-gray-800 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent ${
                validationErrors[field.key]
                  ? 'border-red-400 bg-red-50'
                  : 'border-gray-300'
              }`}
              inputMode={field.type === 'number' ? 'decimal' : undefined}
            />
            {validationErrors[field.key] && (
              <p className="text-red-500 text-xs mt-1">
                {validationErrors[field.key]}
              </p>
            )}
          </div>
        ))}
      </div>

      {/* Error message */}
      {error && (
        <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-lg">
          <p className="text-red-700 text-sm">{error}</p>
        </div>
      )}

      {/* Actions */}
      <div className="flex gap-3 mt-6">
        <button
          onClick={onDiscard}
          disabled={saving}
          className="flex-1 py-3 border border-gray-300 rounded-xl text-gray-700 font-medium hover:bg-gray-50 transition-colors disabled:opacity-50"
        >
          {editMode ? 'Cancelar' : 'Descartar'}
        </button>
        <button
          onClick={handleSave}
          disabled={saving}
          className="flex-1 py-3 bg-blue-600 text-white rounded-xl font-medium hover:bg-blue-700 transition-colors disabled:opacity-50 flex items-center justify-center"
        >
          {saving ? (
            <div className="animate-spin rounded-full h-5 w-5 border-2 border-white border-t-transparent" />
          ) : (
            'Guardar'
          )}
        </button>
      </div>
    </div>
  )
}
