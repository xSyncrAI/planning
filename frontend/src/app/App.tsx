import { useEffect, useState } from 'react'
import { CssBaseline, ThemeProvider, Typography, Button } from '@mui/material'
import { Provider } from 'react-redux'
import { Link, Navigate, Route, Routes, useLocation } from 'react-router'
import { WorkspaceLayout } from '../components/WorkspaceLayout'
import { ConnectivityPanel } from '../components/ConnectivityPanel'
import { PlaceholderPage } from '../components/PlaceholderPage'
import { theme } from '../theme/theme'
import { workspaceRoutes } from './routes'
import { RuntimeContext } from '../session/context'
import { createSessionRuntime, type SessionRuntime } from '../session/runtime'
import { EvaluationWorkspace } from '../evaluation/Workspace'
import { OverviewWorkspace } from '../overview/Workspace'
import { CaseWorkspace } from '../cases/Workspace'
import { IntakeWorkspace } from '../intake/Workspace'
import { AccountPage } from '../account/AccountPage'
import { accountTokens } from '../account/tokens'
import { PublicPage, SessionBoundary } from '../session/SessionBoundary'
function AccountTokenLifecycle() {
  const location = useLocation()
  useEffect(() => { if (!['/verify-email', '/reset-password'].includes(location.pathname)) accountTokens.clear() }, [location.pathname])
  return null
}
export function App({ runtime: supplied }: { runtime?: SessionRuntime }) {
  const [runtime] = useState(() => supplied ?? createSessionRuntime())
  return <Provider store={runtime.store}><RuntimeContext.Provider value={runtime}><ThemeProvider theme={theme}>
    <CssBaseline />
    <AccountTokenLifecycle />
    <Routes>
      {['/login', '/register', '/verify-email/request', '/verify-email', '/forgot-password', '/reset-password'].map(path => <Route key={path} path={path} element={<AccountPage key={path} />} />)}
      <Route path="/diagnostics" element={<PublicPage title="Development diagnostics"><Typography>Credential-free service connectivity. This does not run business reconciliation.</Typography><ConnectivityPanel /></PublicPage>} />
      <Route index element={<Navigate to="/overview" replace />} />
      <Route element={<SessionBoundary />}><Route element={<WorkspaceLayout />}>
        {workspaceRoutes.map(route => <Route key={route.path} path={route.path} element={route.path === '/evaluation' ? <EvaluationWorkspace /> : route.path === '/overview' ? <OverviewWorkspace /> : route.path === '/review' ? <CaseWorkspace /> : route.path === '/batches' ? <IntakeWorkspace kind="batches" /> : route.path === '/evidence' ? <IntakeWorkspace kind="evidence" /> : <PlaceholderPage route={route} />} />)}
      <Route path="/review/:caseId" element={<CaseWorkspace />} />
      <Route path="/batches/:batchId" element={<IntakeWorkspace kind="detail" />} />
      </Route></Route>
      <Route path="*" element={<PublicPage title="Page not found"><Typography>This destination is not part of the workspace.</Typography><Button component={Link} to="/overview" variant="outlined">Return to Overview</Button></PublicPage>} />
    </Routes>
  </ThemeProvider></RuntimeContext.Provider></Provider>
}
