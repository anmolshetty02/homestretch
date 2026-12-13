import { useEffect, useState, type ReactNode } from 'react'
import { AlertTriangle, BookOpen, CloudOff, ExternalLink, FileText, Hourglass, Phone, PhoneCall, Siren, ThumbsDown, ThumbsUp, X } from 'lucide-react'
import { api, type Citation, type Problem, type Reply } from './api'
import { ListenButton } from './voice'

/** Model text as React text nodes: paragraphs, lists and **bold** only. Never HTML, so nothing in a reply can run. */
export function RichText({ text }: { text: string }) {
  const blocks: ReactNode[] = []
  const lines = text.split('\n')
  let i = 0
  const inline = (s: string) =>
    s.split(/(\*\*[^*]+\*\*)/g).map((part, k) =>
      part.startsWith('**') && part.endsWith('**') ? <strong key={k}>{part.slice(2, -2)}</strong> : part,
    )
  while (i < lines.length) {
    const line = lines[i].trim()
    if (!line) { i++; continue }
    const ordered = /^\d+[.)]\s+/
    const bullet = /^[-*•]\s+/
    if (ordered.test(line) || bullet.test(line)) {
      const re = ordered.test(line) ? ordered : bullet
      const items: string[] = []
      while (i < lines.length && re.test(lines[i].trim())) items.push(lines[i++].trim().replace(re, ''))
      const List = re === ordered ? 'ol' : 'ul'
      blocks.push(<List key={i}>{items.map((t, k) => <li key={k}>{inline(t)}</li>)}</List>)
      continue
    }
    const para: string[] = []
    while (i < lines.length && lines[i].trim() && !ordered.test(lines[i].trim()) && !bullet.test(lines[i].trim()))
      para.push(lines[i++].trim())
    blocks.push(<p key={i}>{inline(para.join(' '))}</p>)
  }
  return <div className="rich">{blocks}</div>
}

const typedOnce = new Set<string>()  // replies already typed out: switching tabs shows them whole, not again

/** Types out a reply that has already passed every check (the API answers once, at the end), so nothing unchecked
 *  ever shows. About 2 seconds whatever the length; whole at once with reduced motion. */
function useTyped(id: string, text: string): [string, boolean] {
  const still = typedOnce.has(id) || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  const words = text.split(/(\s+)/)
  const [n, setN] = useState(still ? words.length : 0)
  useEffect(() => {
    if (n >= words.length) { typedOnce.add(id); return }
    const step = Math.max(2, Math.ceil(words.length / 60))
    const t = window.setTimeout(() => setN((k) => Math.min(words.length, k + step)), 32)
    return () => window.clearTimeout(t)
  }, [n, words.length, id])
  let shown = words.slice(0, n).join('')
  if ((shown.match(/\*\*/g) || []).length % 2) shown += '**'  // close a bold word cut in half
  return [shown, n >= words.length]
}

/** A pharmacy auxiliary sticker: the colored warning labels pharmacists put on bottles. */
export function Sticker({ tone, children, tilt = 0 }: { tone: Problem['tone']; children: ReactNode; tilt?: number }) {
  return (
    <span className={`sticker sticker-${tone}`} style={{ '--tilt': `${tilt}deg` } as React.CSSProperties}>
      {children}
    </span>
  )
}

export function ProblemList({ problems, slap = false }: { problems: Problem[]; slap?: boolean }) {
  return (
    <ul className={`problems ${slap ? 'slap-in' : ''}`}>
      {problems.map((p, i) => (
        <li key={i} className={`problem problem-${p.tone}`} style={{ '--i': i } as React.CSSProperties}>
          <Sticker tone={p.tone} tilt={i % 2 ? 1.5 : -1.5}>{p.title}</Sticker>
          <span className="problem-detail">{p.detail}</span>
        </li>
      ))}
    </ul>
  )
}

function Rate({ session, id }: { session: string; id: string }) {
  const [thumbs, setThumbs] = useState<'up' | 'down' | null>(null)
  const pick = (t: 'up' | 'down') => {
    const next = thumbs === t ? null : t
    setThumbs(next)
    api.rate(session, id, next).catch(() => {})
  }
  return (
    <div className="rate" role="group" aria-label="Was this helpful?">
      <span>{thumbs ? 'Thanks for telling us' : 'Was this helpful?'}</span>
      <button type="button" className="icon-btn" aria-pressed={thumbs === 'up'} aria-label="Helpful" onClick={() => pick('up')}>
        <ThumbsUp size={17} />
      </button>
      <button type="button" className="icon-btn" aria-pressed={thumbs === 'down'} aria-label="Not helpful" onClick={() => pick('down')}>
        <ThumbsDown size={17} />
      </button>
    </div>
  )
}

/** The discharge plan as the caregiver got it, with the lines this answer used highlighted where they sit. */
function PlanSheet({ c, onClose }: { c: Citation; onClose: () => void }) {
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [onClose])
  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet plan-sheet" role="dialog" aria-modal="true" aria-label={c.title} onClick={(e) => e.stopPropagation()}>
        <header><h2>{c.title}</h2><button className="icon-btn" onClick={onClose} aria-label="Close"><X size={20} /></button></header>
        <p className="muted">Highlighted: the lines this answer used.</p>
        {c.plan?.map((sec) => (
          <section key={sec.title}>
            <h3>{sec.title}</h3>
            <ul>{sec.lines.map((l, k) => <li key={k} className={l.cited ? 'cited' : undefined}>{l.cited ? <mark>{l.text}</mark> : l.text}</li>)}</ul>
          </section>
        ))}
      </div>
    </div>
  )
}

/** Where this comes from: one numbered entry per source, each with the exact lines the answer rests on. */
function Sources({ citations }: { citations: Citation[] }) {
  const [plan, setPlan] = useState<Citation | null>(null)
  if (!citations.length) return null
  return (
    <details className="where">
      <summary><BookOpen size={16} aria-hidden /> Where this comes from ({citations.length})</summary>
      <ol>
        {citations.map((c) => (
          <li key={c.n} value={c.n}>
            <strong>{c.title}</strong>
            <ul>{c.lines.map((l, k) => <li key={k}>{l.section && <b>{l.section}: </b>}{l.text}</li>)}</ul>
            {c.plan && <button type="button" className="link-btn" onClick={() => setPlan(c)}><FileText size={16} aria-hidden /> Open the discharge plan</button>}
            {c.link && <a className="link-btn" href={c.link} target="_blank" rel="noopener noreferrer"><ExternalLink size={16} aria-hidden /> Read the full label on DailyMed</a>}
          </li>
        ))}
      </ol>
      {plan && <PlanSheet c={plan} onClose={() => setPlan(null)} />}
    </details>
  )
}

export function Emergency({ text }: { text: string }) {
  return (
    <div className="emergency" role="alert">
      <div className="emergency-head">
        <Siren size={28} aria-hidden />
        <strong>Call 911 now</strong>
      </div>
      {text && <RichText text={text} />}
      <a className="btn btn-911" href="tel:911">
        <PhoneCall size={20} aria-hidden /> Call 911
      </a>
      <div className="emergency-foot"><ListenButton text={`Call 911 now. ${text}`} /></div>
    </div>
  )
}

export function ReplyCard({ reply, session, them, showProblems = false }:
  { reply: Reply; session: string; them: string; showProblems?: boolean }) {
  if (reply.kind !== 'reply') {
    return (
      <div className="reply reply-note" role="status">
        {reply.kind === 'limit' ? <Hourglass size={20} aria-hidden /> : <AlertTriangle size={20} aria-hidden />}
        <p>{reply.text}</p>
      </div>
    )
  }
  if (reply.tier === 3) return <Emergency text={reply.text || `Stay with ${them} until help arrives.`} />
  if (reply.fallback) {
    return (
      <div className="reply reply-note reply-fallback" role="status">
        <CloudOff size={20} aria-hidden />
        <div>
          <strong>HomeStretch couldn't check this right now.</strong>
          <RichText text={reply.text} />
        </div>
      </div>
    )
  }
  return <TypedReply reply={reply} session={session} showProblems={showProblems} />
}

function TypedReply({ reply, session, showProblems }: { reply: Extract<Reply, { kind: 'reply' }>; session: string; showProblems: boolean }) {
  const [shown, done] = useTyped(reply.id, reply.text)
  const urgent = reply.tier === 1 || reply.tier === 2
  return (
    <div className={`reply ${urgent ? `reply-urgent reply-tier-${reply.tier}` : ''}`}>
      {urgent && (
        <div className="reply-flag">
          <Phone size={16} aria-hidden /> {reply.tier === 2 ? 'Call now' : 'Call today'}
        </div>
      )}
      {showProblems && reply.problems.length > 0 && <ProblemList problems={reply.problems} />}
      <p className="sr-only">{reply.text}</p>
      <div aria-hidden><RichText text={shown} /></div>
      {done && <div className="reply-foot">
        {!reply.citations && reply.sources.length > 0 && <span className="sources">Sources: {reply.sources.join(', ')}</span>}
        <span className="reply-tools">
          <ListenButton text={reply.text} />
          <Rate session={session} id={reply.id} />
        </span>
      </div>}
      {done && reply.citations && <Sources citations={reply.citations} />}
    </div>
  )
}
