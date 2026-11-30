import { useEffect, useRef, useState } from 'react'
import { api, errorText, MODELS } from './api'
import { Rating, Typing } from './ui'

const SUGGESTIONS = [
  'What is the minimum attendance required for exams?',
  'How many days are required to get DMC?',
  'What is degree fee?',
  'Hostel timings for boys and girls hostels?',
  'What is least CGPA requirement to pursue studies at UET?',
  'Is university transportation facility available?',
]

export default function Chat({ user, sessionId, onSessionCreated }) {
  const [model, setModel] = useState('dialogpt')
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const endRef = useRef(null)
  const inputRef = useRef(null)
  const createdHere = useRef(null) // session we just created: messages are already on screen

  useEffect(() => {
    setError('')
    if (!sessionId) { setMessages([]); return }
    if (sessionId === createdHere.current) return
    let cancelled = false
    api.get(`/sessions/${sessionId}/messages`)
      .then(({ data }) => { if (!cancelled) setMessages(data) })
      .catch((e) => !cancelled && setError(errorText(e)))
    return () => { cancelled = true }
  }, [sessionId])

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, loading])

  async function send(text) {
    text = text.trim()
    if (!text || loading) return
    setInput('')
    setError('')
    setMessages((m) => [...m, { message_id: `tmp-${Date.now()}`, sender: 'user', text }])
    setLoading(true)
    try {
      const { data } = await api.post('/chat', { message: text, model, session_id: sessionId })
      setMessages((m) => [...m, { message_id: data.message_id, sender: 'bot', text: data.response,
        model: data.model, source: data.source, latency_ms: data.latency_ms }])
      if (!sessionId) { createdHere.current = data.session_id; onSessionCreated(data.session_id) }
    } catch (e) {
      setError(errorText(e))
    } finally {
      setLoading(false)
      inputRef.current?.focus()
    }
  }

  const firstName = user.name.split(' ')[0]

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-3 md:px-8">
        <label htmlFor="model" className="text-sm text-slate-600">Model</label>
        <select id="model" value={model} onChange={(e) => setModel(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900">
          {Object.entries(MODELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-6 md:px-8" aria-live="polite">
        <div className="mx-auto max-w-3xl space-y-5">
          {messages.length === 0 && !loading && (
            <div className="pt-10 text-center">
              <h2 className="text-2xl font-semibold text-slate-900">Hi {firstName}, how can I help?</h2>
              <p className="mt-2 text-slate-600">Ask about the library, fees, exams, hostel, or anything on campus.</p>
              <div className="mt-8 grid gap-2 sm:grid-cols-2">
                {SUGGESTIONS.map((s) => (
                  <button key={s} onClick={() => send(s)}
                    className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-left text-sm text-slate-700 hover:border-blue-300 hover:bg-blue-50">
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m) => m.sender === 'user' ? (
            <div key={m.message_id} className="flex justify-end">
              <p className="max-w-[80%] whitespace-pre-wrap rounded-2xl rounded-br-sm bg-blue-700 px-4 py-2.5 text-white">{m.text}</p>
            </div>
          ) : (
            <div key={m.message_id} className="flex justify-start">
              <div className="max-w-[80%]">
                <div className="rounded-2xl rounded-bl-sm bg-white px-4 py-2.5 text-slate-900 shadow-sm ring-1 ring-slate-200">
                  <p className="whitespace-pre-wrap">{m.text}</p>
                </div>
                <div className="mt-1 flex items-center gap-2 px-1 text-xs text-slate-500">
                  {m.source === 'faq'
                    ? <span className="rounded bg-emerald-50 px-1.5 py-0.5 font-medium text-emerald-800">Campus FAQ</span>
                    : <span>{MODELS[m.model]}</span>}
                  {m.latency_ms != null && <span>· {Math.round(m.latency_ms)} ms</span>}
                </div>
                <div className="px-1">
                  <Rating messageId={m.message_id} initialRating={m.rating} initialComment={m.feedback} />
                </div>
              </div>
            </div>
          ))}
          {loading && <div className="flex"><Typing /></div>}
          {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
          <div ref={endRef} />
        </div>
      </div>

      <form onSubmit={(e) => { e.preventDefault(); send(input) }} className="border-t border-slate-200 bg-white px-4 py-3 md:px-8">
        <div className="mx-auto flex max-w-3xl gap-2">
          <label htmlFor="msg" className="sr-only">Message</label>
          <input id="msg" ref={inputRef} value={input} onChange={(e) => setInput(e.target.value)} maxLength={1000}
            placeholder="Type your message…" autoComplete="off"
            className="flex-1 rounded-xl border border-slate-300 px-4 py-3 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20" />
          <button disabled={loading || !input.trim()}
            className="rounded-xl bg-blue-700 px-5 font-medium text-white hover:bg-blue-800 disabled:opacity-50">Send</button>
        </div>
      </form>
    </div>
  )
}
