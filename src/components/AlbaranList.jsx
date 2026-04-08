import { useState, useEffect, useCallback, useRef } from 'react'
import { useAppContext } from '../context/AppContext'
import { getAlbaranes, deleteAlbaran } from '../services/albaranCrud.js'
import { SHEET_COLUMNS } from '../services/classifier.js'
import AlbaranCard from './AlbaranCard'
import ReviewForm from './ReviewForm'

const HOJAS = ['', ...Object.keys(SHEET_COLUMNS), 'sin clasificar']
const HOJA_LABELS = { '': 'Todas las hojas' }

export default function AlbaranList() {
  const {
    albaranes,
    setAlbaranes,
    filters,
    updateFilters,
    loading,
    setLoading,
  } = useAppContext()

  const [editingAlbaran, setEditingAlbaran] = useState(null)
  const [deleteConfirm, setDeleteConfirm] = useState(null)
  const [error, setError] = useState(null)

  const fetchData = useCallback(async () => {
    setLoading(true)
    setError(null)

    const queryFilters = { hospital: filters.hospital || undefined }
    if (filters.hoja) queryFilters.hoja = filters.hoja

    // Parse month/year from fechaDesde if set
    if (filters.fechaDesde) {
      const d = new Date(filters.fechaDesde)
      queryFilters.mes = d.getMonth() + 1
      queryFilters.año = d.getFullYear()
    }

    const result = await getAlbaranes(queryFilters)
    if (result.error) {
      setError(result.error)
    } else {
      setAlbaranes(result.data)
    }
    setLoading(false)
  }, [filters, setAlbaranes, setLoading])

  useEffect(() => {
    fetchData()
  }, [fetchData])

  async function handleDelete(albaran) {
    setDeleteConfirm(albaran)
  }

  async function confirmDelete() {
    if (!deleteConfirm) return
    setLoading(true)
    const result = await deleteAlbaran(deleteConfirm.id)
    if (result.error) {
      setError(result.error)
    } else {
      setAlbaranes(albaranes.filter((a) => a.id !== deleteConfirm.id))
    }
    setDeleteConfirm(null)
    setLoading(false)
  }

  function handleEdit(albaran) {
    setEditingAlbaran(albaran)
  }

  function handleEditDone() {
    setEditingAlbaran(null)
    fetchData()
  }

  // Show edit form
  if (editingAlbaran) {
    return (
      <ReviewForm
        initialData={editingAlbaran}
        editMode={true}
        editId={editingAlbaran.id}
        onDiscard={() => setEditingAlbaran(null)}
        onSaved={handleEditDone}
      />
    )
  }

  // Count per hoja
  const hojaCounts = {}
  for (const a of albaranes) {
    const h = a.hoja || 'sin clasificar'
    hojaCounts[h] = (hojaCounts[h] || 0) + 1
  }

  const listRef = useRef(null)
  const [showScrollTop, setShowScrollTop] = useState(false)

  useEffect(() => {
    const el = listRef.current
    if (!el) return
    const onScroll = () => setShowScrollTop(el.scrollTop > 300)
    el.addEventListener('scroll', onScroll, { passive: true })
    return () => el.removeEventListener('scroll', onScroll)
  }, [])

  function scrollToTop() {
    listRef.current?.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <div className="flex flex-col h-full">
      {/* Sticky filters */}
      <div className="shrink-0 px-4 pt-6 pb-3 bg-white border-b border-gray-100">
        <h2 className="text-xl font-semibold text-gray-800 mb-4">Albaranes</h2>

        <div className="space-y-3">
          <select
            value={filters.hoja}
            onChange={(e) => updateFilters({ hoja: e.target.value })}
            className="w-full px-3 py-2.5 border border-gray-300 rounded-lg text-gray-800 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            {HOJAS.map((h) => (
              <option key={h} value={h}>
                {HOJA_LABELS[h] || h}
                {h && hojaCounts[h] ? ` (${hojaCounts[h]})` : ''}
              </option>
            ))}
          </select>

          <input
            type="month"
            value={filters.fechaDesde}
            onChange={(e) => updateFilters({ fechaDesde: e.target.value })}
            placeholder="Filtrar por mes"
            className="w-full px-3 py-2.5 border border-gray-300 rounded-lg text-gray-800 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <p className="text-sm text-gray-500 mt-3">
          {albaranes.length} albaran{albaranes.length !== 1 ? 'es' : ''}
        </p>
      </div>

      {/* Scrollable list */}
      <div ref={listRef} className="flex-1 overflow-y-auto px-4 py-3">
        {/* Error */}
        {error && (
          <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg">
            <p className="text-red-700 text-sm">{error}</p>
          </div>
        )}

        {/* Loading */}
        {loading && (
          <div className="flex justify-center py-8">
            <div className="animate-spin rounded-full h-8 w-8 border-4 border-blue-500 border-t-transparent" />
          </div>
        )}

        {/* Empty state */}
        {!loading && albaranes.length === 0 && (
          <div className="text-center py-12">
            <svg xmlns="http://www.w3.org/2000/svg" className="h-16 w-16 text-gray-300 mx-auto mb-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
            </svg>
            <p className="text-gray-500">No hay albaranes</p>
            <p className="text-gray-400 text-sm mt-1">Escanea tu primer albaran</p>
          </div>
        )}

        {/* Albaran list */}
        {!loading && albaranes.length > 0 && (
          <div className="space-y-3 pb-4">
            {albaranes.map((albaran) => (
              <AlbaranCard
                key={albaran.id}
                albaran={albaran}
                onEdit={handleEdit}
                onDelete={handleDelete}
              />
            ))}
          </div>
        )}
      </div>

      {/* Scroll to top button */}
      {showScrollTop && (
        <button
          onClick={scrollToTop}
          className="fixed bottom-20 right-4 w-10 h-10 bg-blue-600 text-white rounded-full shadow-lg flex items-center justify-center hover:bg-blue-700 transition-colors z-40"
        >
          <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M5 15l7-7 7 7" />
          </svg>
        </button>
      )}

      {/* Delete confirmation modal */}
      {deleteConfirm && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 px-4">
          <div className="bg-white rounded-2xl p-6 max-w-sm w-full shadow-xl">
            <h3 className="text-lg font-semibold text-gray-800 mb-2">
              Eliminar albaran
            </h3>
            <p className="text-gray-600 text-sm mb-5">
              Se eliminara el albaran de{' '}
              <strong>{deleteConfirm.remitente}</strong> a{' '}
              <strong>{deleteConfirm.destinatario}</strong>. Esta accion no se
              puede deshacer.
            </p>
            <div className="flex gap-3">
              <button
                onClick={() => setDeleteConfirm(null)}
                className="flex-1 py-2.5 border border-gray-300 rounded-xl text-gray-700 font-medium hover:bg-gray-50 transition-colors"
              >
                Cancelar
              </button>
              <button
                onClick={confirmDelete}
                className="flex-1 py-2.5 bg-red-600 text-white rounded-xl font-medium hover:bg-red-700 transition-colors"
              >
                Eliminar
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
