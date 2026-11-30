import { useCallback, useEffect, useState } from 'react'
import { api, getToken, setToken } from './api'
import Auth from './Auth'
import Chat from './Chat'
import Compare from './Compare'
import Dashboard from './Dashboard'
import Landing from './Landing'
import { Logo } from './ui'

export default function App() {
  const [user, setUser] = useState(undefined) // undefined = checking stored token
  const [authMode, setAuthMode] = useState(null) // null = landing page, else 'login' | 'register'

  useEffect(() => {
    if (!getToken()) { setUser(null); return }
    api.get('/auth/me').then((r) => setUser(r.data)).catch(() => setUser(null))
    const onLogout = () => setUser(null)
    window.addEventListener('logout', onLogout)
    return () => window.removeEventListener('logout', onLogout)
  }, [])

  if (user === undefined) return <p className="p-8 text-slate-500">Loading…</p>
  if (!user) {
    if (!authMode) return <Landing onLogin={() => setAuthMode('login')} onRegister={() => setAuthMode('register')} />
    return <Auth key={authMode} initialMode={authMode} onLogin={setUser} onBack={() => setAuthMode(null)} />
  }
  return <Shell user={user} onLogout={() => { api.post('/auth/logout').catch(() => {}); setToken(null); setUser(null); setAuthMode(null) }} />
}

function Shell({ user, onLogout }) {
  const [view, setView] = useState('chat')
  const [sessions, setSessions] = useState([])
  const [sessionId, setSessionId] = useState(null)
  const [menuOpen, setMenuOpen] = useState(false)

  const loadSessions = useCallback(() => api.get('/sessions').then((r) => setSessions(r.data)).catch(() => {}), [])
  useEffect(() => { loadSessions() }, [loadSessions])

  function openChat(id) {
    setSessionId(id)
    setView('chat')
    setMenuOpen(false)
  }

  async function remove(id) {
    if (!window.confirm('Delete this conversation? This cannot be undone.')) return
    await api.delete(`/sessions/${id}`)
    if (id === sessionId) setSessionId(null)
    loadSessions()
  }

  const nav = [['chat', 'Chat'], ['compare', 'Model comparison'], ...(user.role === 'staff' ? [['dashboard', 'Feedback dashboard']] : [])]

  const sidebar = (
    <aside className="flex h-full w-72 flex-col border-r border-slate-200 bg-white">
      <div className="px-4 py-4"><Logo /></div>
      <div className="px-3">
        <button onClick={() => openChat(null)}
          className="w-full rounded-xl bg-blue-700 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-800">+ New chat</button>
      </div>
      <nav className="mt-4 space-y-0.5 px-3" aria-label="Sections">
        {nav.map(([k, label]) => (
          <button key={k} onClick={() => { setView(k); setMenuOpen(false) }} aria-current={view === k ? 'page' : undefined}
            className={`w-full rounded-lg px-3 py-2 text-left text-sm ${view === k ? 'bg-slate-100 font-medium text-slate-900' : 'text-slate-600 hover:bg-slate-50'}`}>
            {label}
          </button>
        ))}
      </nav>
      <h2 className="mt-6 px-6 text-xs font-medium text-slate-500">Recent conversations</h2>
      <ul className="mt-2 flex-1 space-y-0.5 overflow-y-auto px-3 pb-3">
        {sessions.length === 0 && <li className="px-3 py-2 text-sm text-slate-400">No conversations yet</li>}
        {sessions.map((s) => (
          <li key={s.session_id} className="group flex items-center rounded-lg hover:bg-slate-50">
            <button onClick={() => openChat(s.session_id)}
              className={`min-w-0 flex-1 truncate px-3 py-2 text-left text-sm ${s.session_id === sessionId && view === 'chat' ? 'font-medium text-slate-900' : 'text-slate-600'}`}>
              {s.title}
            </button>
            <button onClick={() => remove(s.session_id)} aria-label={`Delete conversation: ${s.title}`}
              className="mr-1 rounded px-2 py-1 text-slate-400 opacity-0 hover:bg-red-50 hover:text-red-700 focus:opacity-100 group-hover:opacity-100">
              ✕
            </button>
          </li>
        ))}
      </ul>
      <div className="flex items-center gap-3 border-t border-slate-200 px-4 py-3">
        <div className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-slate-200 text-sm font-semibold text-slate-700" aria-hidden>
          {user.name[0].toUpperCase()}
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium text-slate-900">{user.name}</p>
          <p className="text-xs capitalize text-slate-500">{user.role}</p>
        </div>
        <button onClick={onLogout} className="text-sm text-slate-600 hover:text-slate-900">Log out</button>
      </div>
    </aside>
  )

  return (
    <div className="flex h-screen bg-slate-50">
      <div className="hidden md:block">{sidebar}</div>
      {menuOpen && (
        <div className="fixed inset-0 z-20 flex md:hidden">
          {sidebar}
          <button className="flex-1 bg-slate-900/40" aria-label="Close menu" onClick={() => setMenuOpen(false)} />
        </div>
      )}
      <main className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-3 md:hidden">
          <button onClick={() => setMenuOpen(true)} aria-label="Open menu" className="rounded-lg px-2 py-1 text-xl text-slate-700">☰</button>
          <Logo />
        </div>
        <div className="min-h-0 flex-1">
          {view === 'chat' && <Chat user={user} sessionId={sessionId} onSessionCreated={(id) => { setSessionId(id); loadSessions() }} />}
          {view === 'compare' && <Compare />}
          {view === 'dashboard' && <Dashboard />}
        </div>
      </main>
    </div>
  )
}
