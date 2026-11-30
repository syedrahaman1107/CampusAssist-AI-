import { useEffect, useState } from 'react'
import { api, errorText, MODELS } from './api'

const LABELS = { ...MODELS, faq: 'Campus FAQ' }

export default function Dashboard() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.get('/feedback/summary').then((r) => setData(r.data)).catch((e) => setError(errorText(e)))
  }, [])

  if (error) return <p role="alert" className="m-8 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>
  if (!data) return <p className="m-8 text-slate-500">Loading…</p>

  const stats = [['Users', data.totals.users], ['Conversations', data.totals.conversations],
    ['Questions asked', data.totals.questions], ['Ratings', data.totals.ratings]]

  return (
    <div className="h-full overflow-y-auto px-4 py-6 md:px-8">
      <div className="mx-auto max-w-5xl">
        <h2 className="text-xl font-semibold text-slate-900">Feedback dashboard</h2>
        <p className="mt-1 text-sm text-slate-600">Human relevance ratings (1–5) from students and staff.</p>

        <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
          {stats.map(([label, value]) => (
            <div key={label} className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
              <p className="text-sm text-slate-500">{label}</p>
              <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">{value}</p>
            </div>
          ))}
        </div>

        <h3 className="mt-8 font-semibold text-slate-900">Average rating by answer source</h3>
        <div className="mt-3 space-y-3 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          {data.by_model.length === 0 && <p className="text-sm text-slate-500">No ratings yet.</p>}
          {data.by_model.map((r) => (
            <div key={r.answered_by} className="grid grid-cols-[10rem_1fr_6rem] items-center gap-3 text-sm sm:grid-cols-[14rem_1fr_7rem]">
              <span className="text-slate-700">{LABELS[r.answered_by] || r.answered_by}</span>
              <div className="h-2.5 rounded-full bg-slate-100" role="img" aria-label={`${r.avg_rating} out of 5`}>
                <div className="h-2.5 rounded-full bg-blue-700" style={{ width: `${(r.avg_rating / 5) * 100}%` }} />
              </div>
              <span className="text-right tabular-nums text-slate-900">
                {r.avg_rating.toFixed(2)} <span className="text-slate-500">({r.ratings})</span>
              </span>
            </div>
          ))}
        </div>

        <h3 className="mt-8 font-semibold text-slate-900">Recent feedback</h3>
        <div className="mt-3 overflow-x-auto rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-slate-500">
              <tr>
                <th className="px-4 py-3 font-medium">Question</th>
                <th className="px-4 py-3 font-medium">Reply</th>
                <th className="px-4 py-3 font-medium">Source</th>
                <th className="px-4 py-3 font-medium">Rating</th>
                <th className="px-4 py-3 font-medium">Comment</th>
                <th className="px-4 py-3 font-medium">By</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 align-top">
              {data.recent.length === 0 && <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-500">No feedback yet.</td></tr>}
              {data.recent.map((r, i) => (
                <tr key={i}>
                  <td className="min-w-40 max-w-56 px-4 py-3 text-slate-900">{r.question}</td>
                  <td className="min-w-56 max-w-72 px-4 py-3 text-slate-700">{r.response}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-600">{LABELS[r.source === 'faq' ? 'faq' : r.model]}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-amber-500" aria-label={`${r.rating} out of 5`}>
                    {'★'.repeat(r.rating)}<span className="text-slate-300">{'★'.repeat(5 - r.rating)}</span>
                  </td>
                  <td className="max-w-48 px-4 py-3 text-slate-700">{r.feedback || '—'}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-600">{r.user_name}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
