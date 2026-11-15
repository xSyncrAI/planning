import { configureStore, createSlice, type PayloadAction } from '@reduxjs/toolkit'
import { useDispatch, useSelector } from 'react-redux'
import type { Profile } from '../api/session'
export type Status = 'idle' | 'checking' | 'ready' | 'anonymous' | 'error' | 'signingOut' | 'logoutError'
interface SessionState { status: Status; profile: Profile | null; path: string; generation: number; ended: boolean; error: string; correlation: string; deadline: number }
const initial: SessionState = { status: 'idle', profile: null, path: '', generation: 0, ended: false, error: '', correlation: '', deadline: 0 }
const session = createSlice({ name: 'session', initialState: initial, reducers: {
  checking(s, a: PayloadAction<string>) { s.status = 'checking'; s.path = a.payload; s.generation++; s.error = '' },
  accepted(s, a: PayloadAction<{ profile: Profile; deadline: number }>) { s.status = 'ready'; s.profile = a.payload.profile; s.deadline = a.payload.deadline; s.ended = false },
  failed(s, a: PayloadAction<{ error: string; correlation: string; logout: boolean }>) { s.status = a.payload.logout ? 'logoutError' : 'error'; s.error = a.payload.error; s.correlation = a.payload.correlation },
  signingOut(s) { s.status = 'signingOut'; s.generation++ },
  cleared(s, a: PayloadAction<boolean>) { return { ...initial, generation: s.generation + 1, status: 'anonymous', ended: a.payload } },
} })
const workspace = createSlice({ name: 'workspace', initialState: { selectedOrganization: null as string | null, requiresSelection: false, privateEpoch: 0 }, reducers: {
  select(s, a: PayloadAction<string | null>) { if (s.selectedOrganization !== a.payload) s.privateEpoch++; s.selectedOrganization = a.payload; s.requiresSelection = false },
  revoke(s) { s.privateEpoch++; s.selectedOrganization = null; s.requiresSelection = true },
  reset(s) { return { selectedOrganization: null, requiresSelection: false, privateEpoch: s.privateEpoch + 1 } },
} })
export const sessionActions = session.actions
export const workspaceActions = workspace.actions
export const createAppStore = () => configureStore({ reducer: { session: session.reducer, workspace: workspace.reducer }, devTools: import.meta.env.DEV })
export type AppStore = ReturnType<typeof createAppStore>
export type RootState = ReturnType<AppStore['getState']>
export const useAppSelector = useSelector.withTypes<RootState>()
export const useAppDispatch = useDispatch.withTypes<AppStore['dispatch']>()
