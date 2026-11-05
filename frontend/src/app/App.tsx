import { useState } from 'react'
import { CssBaseline, ThemeProvider, Typography, Button } from '@mui/material'
import { Provider } from 'react-redux'
import { Link, Navigate, Route, Routes, useLocation } from 'react-router'
import { WorkspaceLayout } from '../components/WorkspaceLayout'
import { ConnectivityPanel } from '../components/ConnectivityPanel'
import { PlaceholderPage } from '../components/PlaceholderPage'
import { theme } from '../theme/theme'
import { workspaceRoutes } from './routes'
import { RuntimeContext, safeReturnTarget } from '../session/context'
import { createSessionRuntime, type SessionRuntime } from '../session/runtime'
import { PublicPage, SessionBoundary } from '../session/SessionBoundary'
function LoginHandoff() {
  const location = useLocation()
  const state = location.state as { ended?: boolean; returnTo?: unknown } | null
  return <PublicPage title="Sign in">
    {state?.ended && <Typography role="status">Your session has ended. Sign in again to continue.</Typography>}
    <Typography>Account sign-in and registration pages are coming in xSyncrAI-052. This workspace requires a real account session.</Typography>
    <Typography color="text.secondary">After sign-in, continue to {safeReturnTarget(state?.returnTo)}.</Typography>
    <Button component={Link} to="/diagnostics">Development diagnostics</Button>
  </PublicPage>
}
export function App({ runtime: supplied }: { runtime?: SessionRuntime }) {
  const [runtime] = useState(() => supplied ?? createSessionRuntime())
  return <Provider store={runtime.store}><RuntimeContext.Provider value={runtime}><ThemeProvider theme={theme}>
    <CssBaseline />
    <Routes>
      <Route path="/login" element={<LoginHandoff />} />
      <Route path="/diagnostics" element={<PublicPage title="Development diagnostics"><Typography>Credential-free service connectivity. This does not run business reconciliation.</Typography><ConnectivityPanel /></PublicPage>} />
      <Route index element={<Navigate to="/overview" replace />} />
      <Route element={<SessionBoundary />}><Route element={<WorkspaceLayout />}>
        {workspaceRoutes.map(route => <Route key={route.path} path={route.path} element={<><PlaceholderPage route={route} />{route.path === '/overview' && <ConnectivityPanel />}</>} />)}
      </Route></Route>
      <Route path="*" element={<PublicPage title="Page not found"><Typography>This destination is not part of the workspace.</Typography><Button component={Link} to="/overview" variant="outlined">Return to Overview</Button></PublicPage>} />
    </Routes>
  </ThemeProvider></RuntimeContext.Provider></Provider>
}
