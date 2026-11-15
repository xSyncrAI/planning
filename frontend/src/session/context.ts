import { createContext, useContext } from 'react'
import type { SessionRuntime } from './runtime'
import { workspaceRoutes } from '../app/routes'
export const RuntimeContext = createContext<SessionRuntime | null>(null)
export function useSessionRuntime() { const runtime = useContext(RuntimeContext); if (!runtime) throw new Error('Session runtime missing'); return runtime }
export function safeReturnTarget(value: unknown) {
  if (typeof value !== 'string') return '/overview'
  if (workspaceRoutes.some(r => r.path === value)) return value
  const id = '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
  return new RegExp(`^/review/${id}$|^/batches/${id}$|^/evidence[?]batch_id=${id}$`).test(value) ? value : '/overview'
}
