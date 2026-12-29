// Replays recording.json as if it were the Foreman API. Reads work normally; anything that would
// change state (submit, decide, delete, replay) is refused with a message the screens already show.
import { AxiosError, type AxiosAdapter, type InternalAxiosRequestConfig } from 'axios'
import recording from './recording.json'

type Json = Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any
const rec = recording as unknown as {
  recorded_at: string
  tasks: Json[]
  task: Record<string, Json>
  trace: Record<string, Json>
  checkpoints: Record<string, Json[]>
  approvals: Json[]
  outbox: Json[]
  memory_users: Json[]
  memories: Record<string, Json[]>
  stats: Record<string, Json>
}

const LATENCY_MS = 120
const READ_ONLY = 'This is a recorded demo, so submitting, deciding and deleting are turned off.'

function fail(config: InternalAxiosRequestConfig, status: number, detail: string): never {
  throw new AxiosError(detail, status === 404 ? 'ERR_BAD_REQUEST' : 'ERR_BAD_RESPONSE', config, {}, {
    status,
    statusText: detail,
    headers: {},
    config,
    data: { status, detail },
  })
}

function nearestStats(days: number): Json {
  const keys = Object.keys(rec.stats).map(Number).sort((a, b) => a - b)
  const pick = keys.find((k) => k >= days) ?? keys[keys.length - 1]
  return rec.stats[String(pick)]
}

function route(config: InternalAxiosRequestConfig): unknown {
  const method = (config.method ?? 'get').toLowerCase()
  const path = (config.url ?? '').split('?')[0].replace(/\/+$/, '')
  const params = (config.params ?? {}) as Record<string, string | number>

  if (method !== 'get') fail(config, 403, READ_ONLY)

  if (path === '/health') return { status: 'ok' }
  if (path === '/v1/tasks') return rec.tasks
  if (path === '/v1/outbox') return rec.outbox
  if (path === '/v1/stats') return nearestStats(Number(params.days) || 7)
  if (path === '/v1/memory/users') return rec.memory_users
  if (path === '/v1/approvals') {
    const status = String(params.status ?? '')
    return status ? rec.approvals.filter((a) => a.status === status) : rec.approvals
  }

  let m = path.match(/^\/v1\/memory\/users\/(.+)$/)
  if (m) return rec.memories[decodeURIComponent(m[1])] ?? []

  m = path.match(/^\/v1\/tasks\/([^/]+)(?:\/(trace|checkpoints|diff))?$/)
  if (m) {
    const [, id, part] = m
    if (part === 'trace') return rec.trace[id] ?? fail(config, 404, `no recorded trace for ${id}`)
    if (part === 'checkpoints') return rec.checkpoints[id] ?? []
    if (part === 'diff') fail(config, 404, 'replays are not part of the recorded demo')
    return rec.task[id] ?? fail(config, 404, `task ${id} is not in the recording`)
  }
  return fail(config, 404, `no recorded response for ${path}`)
}

export const demoAdapter: AxiosAdapter = async (config) => {
  await new Promise((r) => setTimeout(r, LATENCY_MS))
  const data = structuredClone(route(config))
  return { data, status: 200, statusText: 'OK', headers: {}, config, request: {} }
}
