import { AlertTriangle } from 'lucide-react'
import Markdown from '@/components/Markdown'

export interface EmailPayload {
  to?: string
  subject?: string
  body: string
}

export const isEmail = (value: unknown): value is EmailPayload =>
  !!value && typeof (value as EmailPayload).body === 'string' && (value as EmailPayload).body !== ''
  && typeof (value as EmailPayload).to === 'string'

/** Markdown joins single line breaks; letters need them (address blocks). Table rows stay as they are. */
const keepLineBreaks = (body: string) => body.replace(/([^\n|])\n(?=[^\n|])/g, '$1  \n')

/** Unfilled placeholders such as "[Sender Name]". Markdown links, "[label](url)", do not count. */
const findBlanks = (body: string) => [...new Set(body.match(/\[[^[\]\n]{2,60}\](?!\()/g) ?? [])]

/** An email an agent wrote, shown as a letter. */
export default function EmailView({ email }: { email: EmailPayload }) {
  const { to, subject, body } = email
  const blanks = findBlanks(`${subject ?? ''}\n${body}`)
  return (
    <div className="space-y-4">
      <dl className="grid grid-cols-[4.5rem_1fr] gap-y-1.5 text-sm">
        <dt className="text-slate-500">To</dt>
        <dd className="text-slate-200 break-all">{to || '—'}</dd>
        <dt className="text-slate-500">Subject</dt>
        <dd className="text-white font-medium break-words">{subject || '—'}</dd>
      </dl>
      {blanks.length > 0 && (
        <p className="flex gap-2 text-xs text-warning-400 bg-warning-500/10 border border-warning-500/20 rounded-lg p-3">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>Fill in before sending: {blanks.join(', ')}</span>
        </p>
      )}
      <div className="rounded-lg border border-white/[0.06] bg-black/20 px-6 py-5">
        <Markdown>{keepLineBreaks(body)}</Markdown>
      </div>
    </div>
  )
}
