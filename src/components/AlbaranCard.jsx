const HOJA_COLORS = {
  VALENCIA: 'bg-purple-100 text-purple-700',
  'Paqueteria': 'bg-orange-100 text-orange-700',
  'CTA-SAN JUAN ORDINARIOS': 'bg-teal-100 text-teal-700',
  NACIONAL: 'bg-indigo-100 text-indigo-700',
  Provincial: 'bg-cyan-100 text-cyan-700',
  'C.S.PUBLICA': 'bg-emerald-100 text-emerald-700',
  'Almacen': 'bg-amber-100 text-amber-700',
  Farmacia: 'bg-pink-100 text-pink-700',
  'sin clasificar': 'bg-gray-100 text-gray-600',
}

function formatDate(fecha) {
  if (!fecha) return ''
  const d = new Date(fecha)
  if (isNaN(d.getTime())) return String(fecha)
  return d.toLocaleDateString('es-ES', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  })
}

export default function AlbaranCard({ albaran, onEdit, onDelete }) {
  const hojaColor = HOJA_COLORS[albaran.hoja] || HOJA_COLORS['sin clasificar']

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-4 shadow-sm">
      <div className="flex justify-between items-start mb-2">
        <span className="text-sm text-gray-500">{formatDate(albaran.fecha)}</span>
        <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${hojaColor}`}>
          {albaran.hoja || 'Sin clasificar'}
        </span>
      </div>

      <p className="font-medium text-gray-800 truncate">{albaran.remitente}</p>
      <p className="text-sm text-gray-500 truncate">
        <span className="text-gray-400">a </span>
        {albaran.destinatario}
      </p>

      {albaran.mercancia && (
        <p className="text-sm text-gray-600 mt-1 truncate">{albaran.mercancia}</p>
      )}

      {albaran.expedicion && (
        <p className="text-sm text-gray-500 mt-1 truncate">
          <span className="text-gray-400">Exp. </span>
          {albaran.expedicion}
        </p>
      )}

      {(albaran.bultos || albaran.kilos) && (
        <div className="flex gap-3 mt-1 text-xs text-gray-500">
          {albaran.bultos && <span>{albaran.bultos} bultos</span>}
          {albaran.kilos && <span>{albaran.kilos} kg</span>}
        </div>
      )}

      <div className="flex gap-2 mt-3 pt-3 border-t border-gray-100">
        <button
          onClick={() => onEdit(albaran)}
          className="flex-1 text-sm text-blue-600 font-medium py-1.5 rounded-lg hover:bg-blue-50 transition-colors"
        >
          Editar
        </button>
        <button
          onClick={() => onDelete(albaran)}
          className="flex-1 text-sm text-red-600 font-medium py-1.5 rounded-lg hover:bg-red-50 transition-colors"
        >
          Eliminar
        </button>
      </div>
    </div>
  )
}
