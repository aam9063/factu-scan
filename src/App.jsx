import './index.css'
import { useAppContext } from './context/AppContext'
import TabBar from './components/TabBar'
import Scanner from './components/Scanner'
import AlbaranList from './components/AlbaranList'
import ExportPanel from './components/ExportPanel'
import LoginScreen from './components/LoginScreen'

function AppContent() {
  const { activeTab, authenticated, login } = useAppContext()

  if (!authenticated) {
    return <LoginScreen onLogin={login} />
  }

  return (
    <div className="h-dvh flex flex-col bg-gray-50">
      {/* Header */}
      <header className="shrink-0 bg-blue-600 text-white px-4 py-3 shadow-md">
        <img src="/icon-192.png" alt="FactuScan" className="h-9 w-auto" />
      </header>

      {/* Active tab content — pb-16 compensates fixed TabBar */}
      <main className="flex-1 min-h-0 pb-16 overflow-y-auto">
        {activeTab === 'escanear' && <Scanner />}
        {activeTab === 'albaranes' && <AlbaranList />}
        {activeTab === 'exportar' && <ExportPanel />}
      </main>

      {/* Bottom navigation */}
      <TabBar />
    </div>
  )
}

export default function App() {
  return <AppContent />
}
