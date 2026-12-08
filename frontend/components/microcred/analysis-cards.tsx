import { Fragment, type ReactNode } from 'react'

type CardKey = 'theory' | 'essay' | 'profile'

interface ParsedAnalysis {
  theory: string
  essay: string
  profile: string
  readiness: string
}

const MARKERS: { key: CardKey; pattern: RegExp }[] = [
  { key: 'theory', pattern: /\*\*\s*(Theory|Teori)\s*:?\s*\*\*\s*:?/i },
  { key: 'essay', pattern: /\*\*\s*(Essay Quality|Kualitas Esai)\s*:?\s*\*\*\s*:?/i },
  { key: 'profile', pattern: /\*\*\s*(Profile Alignment|Kesesuaian Profil)\s*:?\s*\*\*\s*:?/i },
]
const READINESS_PATTERN = /\*\*\s*(Readiness Assessment|Penilaian Kesiapan)\s*:?\s*\*\*\s*:?/i
const RECOMMENDATION_ONLY_PATTERN = /\*\*\s*(Recommendation|Rekomendasi)\s*:?\s*\*\*/i
const SECTION_END_PATTERN = /^(#{1,4}\s|-{3,}\s*$|\d+\.\s|\*\*\s*(Recommended|Rekomendasi (Kursus|Jalur)|Personalized|Personal|Learning Path|Jalur|Mandatory Foundation|Target Path|Foundation|Course|Kursus)\b)/i
const PTS_PATTERN = /^\s*[\d.,]+\s*(pts|poin|points)?\s*/i

function stripLeading(value: string): string {
  return value.replace(PTS_PATTERN, '').trim()
}

function cleanLine(line: string): string {
  return line.replace(/^[\s\u2022\u00e2\u20ac\u00a2\-*]+(?=\*\*)/, '').trim()
}

/** Pecah teks ringkasan backend menjadi empat bagian. Mengembalikan null bila format tidak dikenali. */
export function parseAnalysis(summary: string): ParsedAnalysis | null {
  const lines = summary.replace(/\r\n/g, '\n').split('\n').map(cleanLine)
  const buckets: Record<CardKey, string[]> = { theory: [], essay: [], profile: [] }
  let current: CardKey | null = null
  let ended = false

  for (const line of lines) {
    const marker = MARKERS.find((m) => m.pattern.test(line))
    if (marker) {
      current = marker.key
      ended = false
      const rest = line.replace(marker.pattern, '')
      const text = stripLeading(rest)
      if (text) buckets[marker.key].push(text)
      continue
    }
    if (!current || ended) continue
    if (SECTION_END_PATTERN.test(line) && !READINESS_PATTERN.test(line) && !RECOMMENDATION_ONLY_PATTERN.test(line)) {
      ended = true
      continue
    }
    buckets[current].push(line)
  }

  if (!buckets.theory.length && !buckets.essay.length && !buckets.profile.length) return null

  const profileFull = buckets.profile.join('\n').trim()
  const match = profileFull.match(READINESS_PATTERN) ?? profileFull.match(RECOMMENDATION_ONLY_PATTERN)
  let profile = profileFull
  let readiness = ''
  if (match && match.index !== undefined) {
    profile = profileFull.slice(0, match.index).trim()
    readiness = profileFull.slice(match.index).replace(READINESS_PATTERN, '').trim()
  }
  return {
    theory: buckets.theory.join('\n').trim(),
    essay: buckets.essay.join('\n').trim(),
    profile,
    readiness,
  }
}

function boldItems(text: string): string[] {
  const items = new Set<string>()
  for (const m of text.matchAll(/\*\*([^*]+)\*\*/g)) {
    const value = m[1].trim()
    if (value && value.length <= 40 && !/^(pts|poin|\d)/i.test(value) && !/(Q7|projects?|proyek|Recommendation|Rekomendasi|Action Priority|Readiness|Note)/i.test(value)) {
      items.add(value)
    }
  }
  return Array.from(items)
}

function profileTags(text: string): string[] {
  const m = text.match(/(?:interest in learning|tertarik (?:belajar|mempelajari))\s+(.+?)\.(?:\s|$)/i)
  return m ? boldItems(m[1]) : []
}

function readinessTags(text: string): string[] {
  const m = text.match(/target(?:\s+Anda)?\s+\*\*([^*]+)\*\*/i)
  if (!m) return []
  return m[1].split(/,|\band\b|\bdan\b/i).map((t) => t.trim()).filter(Boolean)
}

function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, idx) =>
    part.startsWith('**') && part.endsWith('**') && part.length > 4
      ? <strong key={idx}>{part.slice(2, -2)}</strong>
      : <Fragment key={idx}>{part}</Fragment>,
  )
}

function paragraphs(text: string): ReactNode[] {
  return text
    .split(/\n+/)
    .map((p) => p.trim())
    .filter(Boolean)
    .map((p, idx) => <p key={idx}>{inline(p)}</p>)
}

function readinessStatus(text: string): { label: string; tone: 'warn' | 'good' | 'neutral' } {
  const lower = text.toLowerCase()
  if (/not ready|belum siap|terlebih dahulu|fondasi wajib|strengthen fundamentals|mandatory foundation/.test(lower)) {
    return { label: 'Perlu ditingkatkan', tone: 'warn' }
  }
  if (/ready to pursue|perfect match|siap mempelajari|sangat cocok/.test(lower)) {
    return { label: 'Siap melanjutkan', tone: 'good' }
  }
  return { label: 'Sedang berkembang', tone: 'neutral' }
}

function formatPoints(value: number): string {
  return `${value.toLocaleString('id-ID', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} poin`
}

function Tags({ items }: { items: string[] }) {
  if (!items.length) return null
  return (
    <div className="analysis-card-tags">
      {items.map((item) => <span key={item}>{item}</span>)}
    </div>
  )
}

export function AnalysisCards({
  parsed,
  theoryScore,
  essayScore,
  profileScore,
}: {
  parsed: ParsedAnalysis
  theoryScore: number
  essayScore: number
  profileScore: number
}) {
  const status = readinessStatus(parsed.readiness)
  return (
    <div className="analysis-cards">
      {parsed.theory && (
        <article className="analysis-card">
          <header><h3>Teori</h3><span className="analysis-badge">{formatPoints(theoryScore)}</span></header>
          <div className="analysis-card-body">{paragraphs(parsed.theory)}</div>
        </article>
      )}
      {parsed.essay && (
        <article className="analysis-card">
          <header><h3>Kualitas esai</h3><span className="analysis-badge">{formatPoints(essayScore)}</span></header>
          <div className="analysis-card-body">{paragraphs(parsed.essay)}</div>
          <Tags items={boldItems(parsed.essay)} />
        </article>
      )}
      {parsed.profile && (
        <article className="analysis-card">
          <header><h3>Kesesuaian profil</h3><span className="analysis-badge">{formatPoints(profileScore)}</span></header>
          <div className="analysis-card-body">{paragraphs(parsed.profile)}</div>
          <Tags items={profileTags(parsed.profile)} />
        </article>
      )}
      {parsed.readiness && (
        <article className={`analysis-card analysis-card-${status.tone}`}>
          <header><h3>Penilaian kesiapan</h3><span className={`analysis-badge analysis-badge-${status.tone}`}>{status.label}</span></header>
          <div className="analysis-card-body">{paragraphs(parsed.readiness)}</div>
          <Tags items={readinessTags(parsed.readiness)} />
        </article>
      )}
    </div>
  )
}
