import { Link, Route, Routes } from 'react-router'
import Dashboard from './pages/Dashboard.jsx'
import MonitorDetail from './pages/MonitorDetail.jsx'

function NotFound() {
  return (
    <>
      <h1>Page not found</h1>
      <Link to="/">← All monitors</Link>
    </>
  )
}

function App() {
  // Each URL shows one page. ":monitorId" is a placeholder: for
  // /monitors/5, the detail page receives monitorId = "5".
  return (
    <main className="container">
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/monitors/:monitorId" element={<MonitorDetail />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </main>
  )
}

export default App
