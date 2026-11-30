import { Logo } from './ui'

const FEATURES = [
  ['Real university answers', 'Degrees, transcripts, fees, results, attendance, hostels and more, from the official answers of UET Lahore.'],
  ['Fine-tuned AI model', 'A DialoGPT-small model fine-tuned only on about 800 real student questions from a Kaggle university dataset.'],
  ['Saved conversations', 'Every chat is stored in your account. Pick up where you left off, or delete a conversation at any time.'],
  ['Feedback that counts', 'Rate any reply from 1 to 5 stars. Helpdesk staff see the ratings on a dashboard and use them to improve answers.'],
]

const STEPS = [
  ['Ask', 'Type a question in plain language, like “what is the minimum attendance for exams?”'],
  ['Get an answer', 'The AI model you choose replies: the fine-tuned DialoGPT writes an answer, or the retrieval model finds the closest one.'],
  ['Rate it', 'Give the reply a star rating so the helpdesk team knows what works.'],
]

const STATS = [
  ['24.6%', 'of unseen college questions answered exactly right by the fine-tuned model'],
  ['562', 'official answers learned'],
  ['786', 'real student questions used for fine-tuning'],
  ['2', 'AI approaches compared: generative and retrieval'],
]

const TOPICS = ['DMC & transcripts', 'Degrees', 'Fees & challans', 'Results & CGPA', 'Grades', 'Attendance', 'Summer semester',
  'Credit hours', 'Hostels & mess', 'Transport', 'Admissions & seats', 'Supervisors', 'Department contacts', 'Campus directions', 'Migration', 'Readmission']

export default function Landing({ onLogin, onRegister }) {
  return (
    <div className="min-h-screen bg-white text-slate-900">
      <header className="sticky top-0 z-10 border-b border-white/10 bg-slate-900/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center gap-6 px-5 py-4">
          <Logo dark />
          <nav className="ml-6 hidden gap-6 text-sm text-slate-300 md:flex" aria-label="Page sections">
            <a href="#features" className="hover:text-white">Features</a>
            <a href="#how" className="hover:text-white">How it works</a>
            <a href="#results" className="hover:text-white">Results</a>
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <button onClick={onLogin} className="hidden rounded-lg px-3 py-2 text-sm font-medium text-slate-200 hover:text-white sm:block">Log in</button>
            <button onClick={onRegister} className="whitespace-nowrap rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-500">Get started</button>
          </div>
        </div>
      </header>

      <section className="bg-slate-900 text-white">
        <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-20 pt-16 md:pt-24 lg:grid-cols-2">
          <div>
            <h1 className="text-4xl font-semibold leading-tight md:text-5xl">Your campus helpdesk, open around the clock.</h1>
            <p className="mt-5 max-w-xl text-lg text-slate-300">
              CampusAssist AI answers student questions about university rules and services instantly, from degree fees to attendance rules, and saves every conversation so you can come back to it.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <button onClick={onRegister} className="rounded-xl bg-blue-600 px-6 py-3 font-medium text-white hover:bg-blue-500">Create a free account</button>
              <button onClick={onLogin} className="rounded-xl border border-white/20 px-6 py-3 font-medium text-white hover:bg-white/10">Log in</button>
            </div>
          </div>

          <div className="rounded-2xl bg-slate-50 p-5 text-slate-900 shadow-2xl ring-1 ring-white/10" aria-label="Example conversation">
            <div className="flex items-center gap-2 border-b border-slate-200 pb-3 text-sm font-medium">
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" aria-hidden /> CampusAssist AI
            </div>
            <div className="space-y-3 pt-4 text-sm">
              <p className="ml-auto w-fit max-w-[80%] rounded-2xl rounded-br-sm bg-blue-700 px-4 py-2 text-white">What is the minimum attendance required for exams?</p>
              <div className="max-w-[85%]">
                <p className="rounded-2xl rounded-bl-sm bg-white px-4 py-2 shadow-sm ring-1 ring-slate-200">
                  Minimum 75% attendance is required in a subject to pass.
                </p>
                <span className="mt-1 inline-block text-xs text-slate-500">Fine-tuned DialoGPT-small</span>
              </div>
              <p className="ml-auto w-fit max-w-[80%] rounded-2xl rounded-br-sm bg-blue-700 px-4 py-2 text-white">What is degree fee?</p>
              <div className="max-w-[85%]">
                <p className="w-fit rounded-2xl rounded-bl-sm bg-white px-4 py-2 shadow-sm ring-1 ring-slate-200">Fee for degree is Rs. 1000/-.</p>
                <span className="mt-1 inline-block text-xs text-slate-500">Fine-tuned DialoGPT-small</span>
              </div>
              <div className="flex items-center gap-1 pt-1 text-base text-amber-500" aria-label="Rated 5 out of 5">★★★★★</div>
            </div>
          </div>
        </div>
      </section>

      <section id="features" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-20">
        <h2 className="text-3xl font-semibold">Everything a student helpdesk needs</h2>
        <p className="mt-3 max-w-2xl text-slate-600">Built as a full-stack project: a React interface, a FastAPI backend and two conversational AI approaches.</p>
        <div className="mt-10 grid gap-5 sm:grid-cols-2">
          {FEATURES.map(([title, body]) => (
            <div key={title} className="rounded-2xl border border-slate-200 p-6">
              <h3 className="text-lg font-semibold">{title}</h3>
              <p className="mt-2 text-slate-600">{body}</p>
            </div>
          ))}
        </div>
      </section>

      <section id="how" className="scroll-mt-20 bg-slate-50">
        <div className="mx-auto max-w-6xl px-5 py-20">
          <h2 className="text-3xl font-semibold">How it works</h2>
          <ol className="mt-10 grid gap-5 md:grid-cols-3">
            {STEPS.map(([title, body], i) => (
              <li key={title} className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
                <span className="grid h-9 w-9 place-items-center rounded-full bg-blue-700 font-semibold text-white">{i + 1}</span>
                <h3 className="mt-4 text-lg font-semibold">{title}</h3>
                <p className="mt-2 text-slate-600">{body}</p>
              </li>
            ))}
          </ol>
          <h3 className="mt-14 font-semibold">Topics it covers</h3>
          <ul className="mt-4 flex flex-wrap gap-2">
            {TOPICS.map((t) => <li key={t} className="rounded-full bg-white px-3 py-1.5 text-sm text-slate-700 ring-1 ring-slate-200">{t}</li>)}
          </ul>
        </div>
      </section>

      <section id="results" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-20">
        <h2 className="text-3xl font-semibold">Measured, not guessed</h2>
        <p className="mt-3 max-w-2xl text-slate-600">
          The project compares a fine-tuned generative model with a retrieval baseline, using BLEU scores and human relevance ratings on held-out questions.
        </p>
        <dl className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {STATS.map(([value, label]) => (
            <div key={label} className="rounded-2xl border border-slate-200 p-6">
              <dt className="sr-only">{label}</dt>
              <dd className="text-4xl font-semibold tabular-nums text-blue-700">{value}</dd>
              <dd className="mt-2 text-sm text-slate-600">{label}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="bg-blue-700 text-white">
        <div className="mx-auto flex max-w-6xl flex-col items-start gap-6 px-5 py-14 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-2xl font-semibold">Have a question about campus?</h2>
            <p className="mt-1 text-blue-100">Sign up with your college email and ask away.</p>
          </div>
          <button onClick={onRegister} className="rounded-xl bg-white px-6 py-3 font-medium text-blue-800 hover:bg-blue-50">Get started</button>
        </div>
      </section>

      <footer className="bg-slate-900 text-sm text-slate-400">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-5 py-8 md:flex-row md:justify-between">
          <span>CampusAssist AI · OJT semester project</span>
          <span>Fine-tuned DialoGPT-small + retrieval baseline · React, FastAPI, PyTorch</span>
        </div>
      </footer>
    </div>
  )
}
