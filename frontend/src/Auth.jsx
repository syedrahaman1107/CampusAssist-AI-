import { useState } from 'react'
import { api, errorText, setToken } from './api'
import { Logo } from './ui'

export default function Auth({ onLogin, initialMode = 'login', onBack }) {
  const [mode, setMode] = useState(initialMode)
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const isRegister = mode === 'register'
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  async function submit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const body = isRegister ? form : { email: form.email, password: form.password }
      const { data } = await api.post(`/auth/${mode}`, body)
      setToken(data.token)
      onLogin(data.user)
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  const input = 'mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20'

  return (
    <main className="grid min-h-screen lg:grid-cols-2">
      <section className="hidden flex-col justify-between bg-slate-900 p-12 text-white lg:flex">
        <button onClick={onBack} className="w-fit" aria-label="Back to home"><Logo dark /></button>
        <div>
          <h2 className="text-4xl font-semibold leading-tight">Answers to campus questions,<br />any time of day.</h2>
          <ul className="mt-8 space-y-3 text-slate-300">
            <li>Library, fees, exams, hostel and more</li>
            <li>Your conversations are saved to pick up later</li>
            <li>Rate replies to help the helpdesk improve</li>
          </ul>
        </div>
        <p className="text-sm text-slate-400">CampusAssist AI · Fine-tuned DialoGPT-small + retrieval baseline</p>
      </section>

      <section className="flex items-center justify-center bg-slate-50 p-6">
        <div className="w-full max-w-sm">
          <button onClick={onBack} className="mb-8 text-sm text-slate-600 hover:text-slate-900">← Back to home</button>
          <div className="mb-8 lg:hidden"><Logo /></div>
          <h1 className="text-2xl font-semibold text-slate-900">{isRegister ? 'Create your account' : 'Welcome back'}</h1>
          <p className="mt-1 text-slate-600">{isRegister ? 'Sign up with your college email.' : 'Log in to continue to CampusAssist.'}</p>

          <form onSubmit={submit} className="mt-8 space-y-4">
            {isRegister && (
              <label className="block text-sm font-medium text-slate-700">Full name
                <input required value={form.name} onChange={set('name')} autoComplete="name" className={input} />
              </label>
            )}
            <label className="block text-sm font-medium text-slate-700">Email
              <input required type="email" value={form.email} onChange={set('email')} autoComplete="email" className={input} />
            </label>
            <label className="block text-sm font-medium text-slate-700">Password
              <input required type="password" minLength={isRegister ? 8 : undefined} value={form.password} onChange={set('password')}
                autoComplete={isRegister ? 'new-password' : 'current-password'} className={input} />
              {isRegister && <span className="mt-1 block text-xs font-normal text-slate-500">At least 8 characters</span>}
            </label>
            {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
            <button disabled={busy} className="w-full rounded-lg bg-blue-700 py-2.5 font-medium text-white hover:bg-blue-800 disabled:opacity-60">
              {busy ? 'Please wait…' : isRegister ? 'Create account' : 'Log in'}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-600">
            {isRegister ? 'Already have an account?' : 'New to CampusAssist?'}{' '}
            <button onClick={() => { setMode(isRegister ? 'login' : 'register'); setError('') }}
              className="font-medium text-blue-700 hover:underline">
              {isRegister ? 'Log in' : 'Create an account'}
            </button>
          </p>
        </div>
      </section>
    </main>
  )
}
