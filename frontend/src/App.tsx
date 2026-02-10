import { BrowserRouter, NavLink, Route, Routes } from 'react-router-dom'
import AnalystDashboard from './pages/AnalystDashboard'
import UserTransactionPage from './pages/UserTransactionPage'

const App = () => {
  return (
    <BrowserRouter>
      <div className="app-shell">
        <header className="topbar">
          <div className="brand">
            <div className="brand-mark">GS</div>
            <div>
              <h1>GuardianShield</h1>
              <p>Pre-Transaction Fraud Prevention</p>
            </div>
          </div>
          <nav className="nav">
            <NavLink to="/" end>
              User Transaction
            </NavLink>
            <NavLink to="/analyst">Analyst Dashboard</NavLink>
          </nav>
        </header>
        <main className="content">
          <Routes>
            <Route path="/" element={<UserTransactionPage />} />
            <Route path="/analyst" element={<AnalystDashboard />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  )
}

export default App
