import { createContext, useContext } from 'react'
import type { SessionRuntime } from './runtime'
import { workspaceRoutes } from '../app/routes'
export const RuntimeContext = createContext<SessionRuntime | null>(null)
export function useSessionRuntime() { const runtime = useContext(RuntimeContext); if (!runtime) throw new Error('Session runtime missing'); return runtime }
export function safeReturnTarget(value: unknown) { return workspaceRoutes.some(r => r.path === value) ? String(value) : '/overview' }
