import { createContext, useContext, useState, useCallback } from 'react'

const AppContext = createContext(null)

const INITIAL_FILTERS = {
  hospital: 'Alicante',
  hoja: '',
  fechaDesde: '',
  fechaHasta: '',
}

export function AppProvider({ children }) {
  const [albaranes, setAlbaranes] = useState([])
  const [activeTab, setActiveTab] = useState('escanear')
  const [loading, setLoading] = useState(false)
  const [filters, setFilters] = useState(INITIAL_FILTERS)

  const updateFilters = useCallback((patch) => {
    setFilters((prev) => ({ ...prev, ...patch }))
  }, [])

  const resetFilters = useCallback(() => {
    setFilters(INITIAL_FILTERS)
  }, [])

  const value = {
    albaranes,
    setAlbaranes,
    activeTab,
    setActiveTab,
    loading,
    setLoading,
    filters,
    updateFilters,
    resetFilters,
  }

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}

export function useAppContext() {
  const ctx = useContext(AppContext)
  if (!ctx) {
    throw new Error('useAppContext must be used within an AppProvider')
  }
  return ctx
}
