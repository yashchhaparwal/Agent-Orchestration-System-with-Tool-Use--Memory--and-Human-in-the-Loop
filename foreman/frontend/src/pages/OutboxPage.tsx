import { Mail } from 'lucide-react'
import { useOutbox } from '@/api/hooks'
import EmailView, { isEmail } from '@/components/EmailView'
import { Empty, ErrorBox, JsonBlock, Page, Pill, shortTime } from '@/components/ui'
import type { OutboxEntry } from '@/types'

function Entry({ entry, open }: { entry: OutboxEntry; open: boolean }) {
  const email = entry.kind === 'email' && isEmail(entry.payload) ? entry.payload : null
  return (
    <details open={open} className="glass p-5">
      <summary className="cursor-pointer flex flex-wrap items-center gap-3 text-sm">
        <Mail className="h-4 w-4 text-brand-300" />
        <span className="font-bold text-white">#{entry.id}</span>
        <span className="text-slate-200 truncate max-w-md">
          {email?.subject || entry.kind}
        </span>
        {entry.status === 'queued_for_human'
          ? <Pill value="approved, not sent" tone="warn" />
          : <Pill value={entry.status} />}
        <span className="ml-auto text-xs text-slate-500">
          {shortTime(entry.created_at)} UTC · task {entry.task_id?.slice(0, 8) ?? '—'}
        </span>
      </summary>
      <div className="mt-5 space-y-4">
        {email ? (
          <>
            <EmailView email={email} />
            <details className="text-xs text-slate-500">
              <summary className="cursor-pointer hover:text-slate-300">Show raw data</summary>
              <div className="mt-2"><JsonBlock value={entry.payload} /></div>
            </details>
          </>
        ) : (
          <JsonBlock value={entry.payload} />
        )}
      </div>
    </details>
  )
}

export default function OutboxPage() {
  const { data: rows = [], isLoading, error } = useOutbox()

  return (
    <Page
      title="Outbox"
      subtitle="Queued after human approval. Sending is a person's job — Foreman has no send path."
    >
      <ErrorBox error={error} prefix="Could not load the outbox" />
      {isLoading ? <Empty>Loading…</Empty> : !error && rows.length === 0 ? <Empty>Empty.</Empty> : (
        <div className="space-y-3">
          {rows.map((r, i) => <Entry key={r.id} entry={r} open={i === 0} />)}
        </div>
      )}
    </Page>
  )
}
