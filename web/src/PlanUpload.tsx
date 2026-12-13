import { useRef, useState } from 'react'
import { ArrowLeft, Check, FileText, Loader2, TriangleAlert } from 'lucide-react'
import { api, type PlanRead, type Pronoun, type Started } from './api'
import { Logo } from './Logo'
import { Sticker } from './Reply'
import { Working } from './Working'

/** "Have the discharge paper?" on the welcome page: one PDF, or a photo of each page. */
export function UploadPaper({ disabled, onRead }: { disabled: boolean; onRead: (r: PlanRead) => void }) {
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const send = async (list: FileList | null) => {
    // by type or by name: some browsers give no type; the server checks the file's first bytes either way
    const all = Array.from(list ?? [])
    const files = all.filter((f) => /^(application\/pdf|image\/(png|jpe?g))$/.test(f.type) || /\.(pdf|png|jpe?g)$/i.test(f.name))
    if (!files.length) {
      setError(all.some((f) => /\.zip$/i.test(f.name)) ? 'That is the zipped packet: double-click it to unzip, then choose discharge-sheet.pdf inside.'
        : 'Choose a PDF, or JPG or PNG photos of the pages.')
      return
    }
    if (files.length > 5) { setError('Up to 5 pages at a time.'); return }
    setBusy(true); setError('')
    try { onRead(await api.plan(files)) } catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }
  return (
    <section className="paper" aria-labelledby="paper-title">
      <input ref={input} type="file" accept="application/pdf,.pdf,image/png,image/jpeg,.png,.jpg,.jpeg" multiple hidden
        onChange={(e) => { send(e.target.files); e.target.value = '' }} />
      <FileText size={30} aria-hidden className="upload-icon" />
      <div>
        <h2 id="paper-title">Have the discharge paper?</h2>
        <p className="muted">Upload the hospital's discharge instructions: a PDF, or a photo of each page. HomeStretch reads
          the medicines, the warning signs and the phone numbers, and you check every line before it's used.</p>
      </div>
      {busy
        ? <Working steps={['Reading the paper', 'Finding the medicines and warning signs', 'Checking every line against the paper']} />
        : <button className="btn btn-primary" disabled={disabled} onClick={() => input.current?.click()}>Upload the discharge paper</button>}
      {error && <p className="form-error" role="alert">{error}</p>}
    </section>
  )
}

const TIERS = [
  { tier: 3, title: 'Call 911', tone: 'stop' },
  { tier: 2, title: 'Go now', tone: 'caution' },
  { tier: 1, title: 'Call the clinic today', tone: 'caution' },
] as const

/** Every line read from the paper, for the caregiver to check before HomeStretch uses it. */
export function PlanReview({ read, onBack, onStart }: { read: PlanRead; onBack: () => void; onStart: (s: Started) => void }) {
  const { plan, notes, upload } = read
  const [pronoun, setPronoun] = useState<Pronoun>('they')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const confirm = async () => {
    setBusy(true); setError('')
    try { onStart(await api.start({ upload, pronoun })) } catch (e) { setError((e as Error).message); setBusy(false) }
  }
  return (
    <div className="welcome review">
      <header className="welcome-top"><Logo /></header>
      <div className="page">
        <button className="link-btn" onClick={onBack}><ArrowLeft size={17} aria-hidden /> Upload a different paper</button>
        <div className="page-head">
          <h1>Check what we read</h1>
          <p className="muted">Hold the discharge paper next to this list. If a line is wrong or missing, don't use it: upload
            the paper again or ask the hospital for a clearer copy.</p>
        </div>

        {notes.length > 0 && (
          <div className="review-notes" role="status">
            <TriangleAlert size={18} aria-hidden />
            <ul>{notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
          </div>
        )}

        <section className="card">
          <h3>{plan.full_name}{plan.age ? `, ${plan.age}` : ''}</h3>
          <p className="muted">Home since {plan.discharged.replace(/, \d{4}$/, '')}: today is day {plan.day}.</p>
          <fieldset className="pronouns">
            <legend>How should HomeStretch refer to {plan.name}?</legend>
            {(['she', 'he', 'they'] as Pronoun[]).map((p) => (
              <label key={p}><input type="radio" name="pronoun" checked={pronoun === p} onChange={() => setPronoun(p)} /> {p}</label>
            ))}
          </fieldset>
        </section>

        <section className="card">
          <h3>Medicines to take ({plan.medications.length})</h3>
          <ul className="review-list">
            {plan.medications.map((m) => (
              <li key={m.id}>
                <strong>{m.name}</strong> {m.dose}, {m.when}
                {m.status !== 'unchanged' && <span className="badge-new">{m.status === 'new' ? 'NEW' : 'CHANGED'}</span>}
                {m.plain_name && m.plain_name !== m.name && <small className="muted"> {m.plain_name}</small>}
              </li>
            ))}
          </ul>
        </section>

        {plan.stopped.length > 0 && (
          <section className="card">
            <h3>Stop taking</h3>
            <ul className="review-list">{plan.stopped.map((s) => <li key={s.id}><strong>{s.name}</strong> {s.note}</li>)}</ul>
          </section>
        )}

        {plan.instructions.length > 0 && (
          <section className="card">
            <h3>At home</h3>
            <ul className="review-list">{plan.instructions.map((i) => <li key={i.id}>{i.text}</li>)}</ul>
          </section>
        )}

        <section className="card call-help">
          <h3>Warning signs</h3>
          <div className="signs">
            {TIERS.map((g) => {
              const signs = plan.warning_signs.filter((w) => w.tier === g.tier)
              if (!signs.length) return null
              return (
                <div key={g.tier} className={`sign-group sign-${g.tier}`}>
                  <Sticker tone={g.tone}>{g.title}</Sticker>
                  <ul>{signs.map((s) => <li key={s.id}>{s.sign}</li>)}</ul>
                </div>
              )
            })}
          </div>
        </section>

        <section className="card">
          <h3>Appointments and phone numbers</h3>
          <ul className="review-list">
            {plan.appointments.map((a) => <li key={a.id}><strong>{a.with}</strong> {a.when}{a.where ? `, ${a.where}` : ''}</li>)}
            {plan.contacts.map((c) => <li key={c.id}><strong>{c.name}</strong> {c.phone}</li>)}
          </ul>
        </section>

        <div className="actions">
          <button className="btn btn-primary btn-wide" disabled={busy} onClick={confirm}>
            {busy ? <Loader2 className="spin" size={18} aria-hidden /> : <Check size={18} aria-hidden />} This matches the paper
          </button>
          <button className="btn btn-secondary" disabled={busy} onClick={onBack}>Upload again</button>
        </div>
        {error && <p className="form-error" role="alert">{error}</p>}
        <p className="muted small-print">Read by AI from your paper. It only uses what you confirm here, and it never changes a dose.</p>
      </div>
    </div>
  )
}
