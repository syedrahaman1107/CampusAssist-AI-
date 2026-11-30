import { useState } from 'react'
import { api, errorText } from './api'

export function Logo({ dark }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="grid h-9 w-9 place-items-center rounded-lg bg-blue-700 text-sm font-bold text-white" aria-hidden>CA</div>
      <span className={`whitespace-nowrap text-lg font-semibold ${dark ? 'text-white' : 'text-slate-900'}`}>CampusAssist AI</span>
    </div>
  )
}

/** 1–5 rating with optional comment, saved to /feedback. */
export function Rating({ messageId, initialRating, initialComment, label = 'Rate this reply' }) {
  const [rating, setRating] = useState(initialRating || 0)
  const [hover, setHover] = useState(0)
  const [comment, setComment] = useState(initialComment || '')
  const [showComment, setShowComment] = useState(false)
  const [status, setStatus] = useState('')

  async function save(value, text = comment) {
    setRating(value)
    setStatus('Saving…')
    try {
      await api.post('/feedback', { message_id: messageId, rating: value, comment: text || null })
      setStatus('Thanks for the feedback')
    } catch (e) {
      setStatus(errorText(e))
    }
  }

  return (
    <div className="mt-2 text-xs text-slate-500">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex" role="radiogroup" aria-label={label} onMouseLeave={() => setHover(0)}>
          {[1, 2, 3, 4, 5].map((n) => (
            <button key={n} role="radio" aria-checked={rating === n} aria-label={`${n} star${n > 1 ? 's' : ''}`}
              onMouseEnter={() => setHover(n)} onClick={() => save(n)}
              className={`px-0.5 text-lg leading-none ${(hover || rating) >= n ? 'text-amber-500' : 'text-slate-300'} hover:scale-110`}>
              ★
            </button>
          ))}
        </div>
        {rating > 0 && !showComment && (
          <button onClick={() => setShowComment(true)} className="text-blue-700 hover:underline">
            {comment ? 'Edit comment' : 'Add comment'}
          </button>
        )}
        {status && <span aria-live="polite">{status}</span>}
      </div>
      {showComment && (
        <form className="mt-2 flex gap-2" onSubmit={(e) => { e.preventDefault(); save(rating); setShowComment(false) }}>
          <label className="sr-only" htmlFor={`c-${messageId}`}>Comment</label>
          <input id={`c-${messageId}`} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={1000}
            placeholder="What was good or wrong?" autoFocus
            className="flex-1 rounded-md border border-slate-300 px-2 py-1 text-sm text-slate-900" />
          <button className="rounded-md bg-slate-900 px-3 py-1 text-white">Save</button>
        </form>
      )}
    </div>
  )
}

export function Typing() {
  return (
    <div className="flex gap-1 rounded-2xl rounded-bl-sm bg-white px-4 py-3 shadow-sm ring-1 ring-slate-200" aria-label="CampusAssist is typing">
      {[0, 150, 300].map((d) => (
        <span key={d} className="h-2 w-2 animate-bounce rounded-full bg-slate-400" style={{ animationDelay: `${d}ms` }} />
      ))}
    </div>
  )
}
