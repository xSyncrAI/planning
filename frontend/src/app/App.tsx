import { CssBaseline, ThemeProvider, Typography, Button, Stack } from '@mui/material'
import { Link, Navigate, Route, Routes } from 'react-router'
import { WorkspaceLayout } from '../components/WorkspaceLayout'
import { ConnectivityPanel } from '../components/ConnectivityPanel'
import { PlaceholderPage } from '../components/PlaceholderPage'
import { theme } from '../theme/theme'
import { workspaceRoutes } from './routes'

export function App() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Routes>
        <Route element={<WorkspaceLayout />}>
          <Route index element={<Navigate to="/overview" replace />} />
          {workspaceRoutes.map(route => <Route key={route.path} path={route.path} element={<><PlaceholderPage route={route} />{route.path === '/overview' && <ConnectivityPanel />}</>} />)}
          <Route path="*" element={<Stack spacing={3} sx={{ alignItems: 'flex-start' }}>
            <Typography component="h1" variant="h1" tabIndex={-1}>Page not found</Typography>
            <Typography color="text.secondary">This destination is not part of the workspace.</Typography>
            <Button component={Link} to="/overview" variant="outlined">Return to Overview</Button>
          </Stack>} />
        </Route>
      </Routes>
    </ThemeProvider>
  )
}
