import { useState } from 'react'
import { api, errorText, MODELS } from './api'
import { Rating } from './ui'

export default function Compare() {
  const [input, setInput] = useState('How are you?')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function run(e) {
    e.preventDefault()
    if (!input.trim()) return
    setLoading(true)
    setError('')
    try {
      const { data } = await api.post('/compare', { message: input })
      setResult({ question: input, ...data })
    } catch (err) {
      setError(errorText(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="h-full overflow-y-auto px-4 py-6 md:px-8">
      <div className="mx-auto max-w-4xl">
        <h2 className="text-xl font-semibold text-slate-900">Model comparison</h2>
        <p className="mt-1 text-sm text-slate-600">
          Send the same input to both models. Your 1–5 ratings are saved as human relevance scores.
        </p>
        <form onSubmit={run} className="mt-5 flex gap-2">
          <label htmlFor="cmp" className="sr-only">Input</label>
          <input id="cmp" value={input} onChange={(e) => setInput(e.target.value)} maxLength={1000}
            className="flex-1 rounded-xl border border-slate-300 bg-white px-4 py-3 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20" />
          <button disabled={loading} className="rounded-xl bg-blue-700 px-5 font-medium text-white hover:bg-blue-800 disabled:opacity-50">
            {loading ? 'Comparing…' : 'Compare'}
          </button>
        </form>
        {error && <p role="alert" className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}

        {result && (
          <>
            <p className="mt-6 text-sm text-slate-500">Input: <span className="text-slate-900">“{result.question}”</span></p>
            <div className="mt-3 grid gap-4 md:grid-cols-2">
              {Object.entries(MODELS).filter(([k]) => result.results[k]).map(([k, label]) => {
                const r = result.results[k]
                return (
                  <section key={`${result.session_id}-${k}`} className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
                    <h3 className="text-sm font-semibold text-slate-900">{label}</h3>
                    <p className="mt-3 text-slate-800">{r.response}</p>
                    <p className="mt-3 text-xs text-slate-500">
                      {Math.round(r.latency_ms)} ms{r.score != null && ` · similarity ${r.score.toFixed(2)}`}
                    </p>
                    <Rating messageId={r.message_id} label={`Relevance of ${label}`} />
                  </section>
                )
              })}
            </div>
          </>
        )}
        <p className="mt-8 text-xs text-slate-500">
          Corpus-level BLEU on the held-out test set is computed offline with <code>python -m campusassist.evaluate</code>.
        </p>
      </div>
    </div>
  )
}
