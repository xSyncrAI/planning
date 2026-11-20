import { useEffect } from 'react'
import { Alert, Box, Button, CircularProgress, MenuItem, Stack, TextField, Typography } from '@mui/material'
import { Link, Navigate, Outlet, useLocation } from 'react-router'
import { useSessionRuntime, safeReturnTarget } from './context'
import { useAppSelector } from './store'
export interface WorkspaceAccess { checked: boolean }
export function PublicPage({ title, children }: { title: string; children: React.ReactNode }) {
  const location = useLocation()
  useEffect(() => { document.title = `xSyncrAI · ${title}`; document.querySelector<HTMLElement>('h1')?.focus() }, [title, location.pathname])
  return <Box component="main" sx={{ maxWidth: 640, mx: 'auto', p: { xs: 3, sm: 6 }, overflowWrap: 'anywhere' }}>
    <Typography color="primary" sx={{ mb: 5, fontWeight: 700 }}>xSyncrAI</Typography>
    <Stack spacing={3}><Typography component="h1" variant="h1" tabIndex={-1}>{title}</Typography>{children}</Stack>
  </Box>
}
export function SignOutButton() {
  const runtime = useSessionRuntime(); const status = useAppSelector(s => s.session.status)
  return <Button onClick={() => void runtime.logout()} disabled={status === 'signingOut'} color="inherit">{status === 'signingOut' ? 'Signing out…' : status === 'logoutError' ? 'Retry sign out' : 'Sign out'}</Button>
}
export function OrganizationSelector() {
  const runtime = useSessionRuntime()
  const profile = useAppSelector(s => s.session.profile)
  const selected = useAppSelector(s => s.workspace.selectedOrganization)
  if (!profile) return null
  return <TextField select fullWidth label="Organization" value={selected ?? ''} onChange={e => runtime.selectOrganization(e.target.value)}>
    <MenuItem value="" disabled>Select an organization</MenuItem>
    {profile.memberships.map(m => <MenuItem key={m.organization_id} value={m.organization_id} sx={{ whiteSpace: 'normal', overflowWrap: 'anywhere' }}>{m.organization_name}</MenuItem>)}
  </TextField>
}
export function SessionBoundary() {
  const runtime = useSessionRuntime(); const location = useLocation()
  const session = useAppSelector(s => s.session)
  const selected = useAppSelector(s => s.workspace.selectedOrganization)
  useEffect(() => runtime.attach(), [runtime])
  useEffect(() => { void runtime.check(location.pathname) }, [runtime, location.pathname])
  if (session.status === 'anonymous') return <Navigate to="/login" replace state={{ returnTo: safeReturnTarget(location.pathname + location.search + location.hash), ended: session.ended }} />
  if (session.status === 'error' || session.status === 'logoutError') return <PublicPage title={session.status === 'logoutError' ? 'Sign out not confirmed' : 'Account service unavailable'}>
    <Alert severity="error">{session.error}</Alert>{session.correlation && <Typography variant="caption">Reference: {session.correlation}</Typography>}
    {session.status === 'logoutError' ? <SignOutButton /> : <Button variant="contained" onClick={() => void runtime.check(location.pathname)}>Retry</Button>}
    <Button component={Link} to="/diagnostics">Development diagnostics</Button>
  </PublicPage>
  if (session.status !== 'ready' || session.path !== location.pathname) {
    // Keep only the inert frame during a warm recheck. The layout must not
    // mount its private Outlet or display cached identity/navigation yet.
    if (['ready','checking'].includes(session.status) && session.profile?.memberships.some(m=>m.organization_id===selected)) return <Outlet context={{checked:false} satisfies WorkspaceAccess}/>
    return <PublicPage title={session.status === 'signingOut' ? 'Signing out' : 'Checking your session'}><Box role="status"><CircularProgress size={24} aria-label="Checking account access" /><Typography>Please wait while we confirm your account access.</Typography></Box></PublicPage>
  }
  if (!session.profile?.memberships.length) return <PublicPage title="No workspace access"><Typography>Your account has no active organization membership. Contact your organization administrator.</Typography><SignOutButton /></PublicPage>
  if (!selected) return <PublicPage title="Select an organization"><Typography>Your previous organization is no longer available. Choose an active organization to continue.</Typography><OrganizationSelector /><SignOutButton /></PublicPage>
  return <Outlet context={{checked:true} satisfies WorkspaceAccess}/>
}
