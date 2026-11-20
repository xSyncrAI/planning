import { useEffect, useState } from 'react'
import { AppBar, Avatar, Box, Divider, Drawer, IconButton, List, ListItemButton,
  ListItemIcon, ListItemText, Stack, Toolbar, Typography, useMediaQuery, useTheme } from '@mui/material'
import MenuOutlined from '@mui/icons-material/MenuOutlined'
import CloseOutlined from '@mui/icons-material/CloseOutlined'
import SyncAltOutlined from '@mui/icons-material/SyncAltOutlined'
import { NavLink, Outlet, useLocation } from 'react-router'
import { OrganizationSelector, SignOutButton } from '../session/SessionBoundary'
import { useAppSelector } from '../session/store'
import { workspaceRoutes } from '../app/routes'

const drawerWidth = 224

export function WorkspaceLayout() {
  const desktop = useMediaQuery(useTheme().breakpoints.up('md'))
  const [menuOpen, setMenuOpen] = useState(false)
  const location = useLocation()
  const profile = useAppSelector(s => s.session.profile)!
  const selected = useAppSelector(s => s.workspace.selectedOrganization)
  const membership = profile.memberships.find(m => m.organization_id === selected)!
  const initials = profile.user.display_name.trim().split(/\s+/).slice(0, 2).map(n => n[0]).join('').toUpperCase()

  useEffect(() => {
    document.title = `xSyncrAI · ${workspaceRoutes.find(route => (route.path === location.pathname || location.pathname.startsWith(route.path + '/')))?.label ?? 'Workspace'}`
    document.querySelector<HTMLElement>('main h1')?.focus()
  }, [location.pathname])

  const navigation = (
    <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column', p: 2 }}>
      <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', px: 1.5, py: 2.5 }}>
        <SyncAltOutlined sx={{ color: '#edab8c', border: '1px solid #70838b', borderRadius: 1, p: .5, fontSize: 36 }} />
        <Typography component="span" sx={{ color: '#fff', fontWeight: 700, fontSize: 25, letterSpacing: '-1px' }}>xSyncrAI</Typography>
        {!desktop && <IconButton aria-label="Close navigation menu" onClick={() => setMenuOpen(false)} sx={{ color: '#c6d2d5', position: 'absolute', top: 0, right: 0 }}><CloseOutlined /></IconButton>}
      </Stack>
      <Box sx={{ px: 1, py: 2, overflowWrap: 'anywhere', color: '#fff' }}><Typography variant="caption" sx={{ color: '#b4c6ce' }}>Organization</Typography><Typography sx={{ fontWeight: 600 }}>{membership.organization_name}</Typography><Typography variant="caption" sx={{ textTransform: 'capitalize' }}>{membership.role}</Typography></Box>
      <Typography variant="overline" sx={{ px: 2, mt: 2, color: '#b4c6ce', letterSpacing: '.16em', fontSize: 10 }}>Workspace</Typography>
      <List component="nav" aria-label="Workspace navigation" id="workspace-navigation" sx={{ mt: .5 }}>
        {workspaceRoutes.map(({ path, label, icon: Icon }) => (
          <ListItemButton key={path} component={NavLink} to={path} onClick={() => setMenuOpen(false)}
            sx={{ borderRadius: 1, mb: .75, color: '#c6d2d5', py: 1.25,
              '&:hover': { bgcolor: '#ffffff0c' },
              '&[aria-current="page"]': { bgcolor: '#ffffff12', color: '#fff', boxShadow: 'inset 3px 0 #e5a184' } }}>
            <ListItemIcon sx={{ minWidth: 36, color: 'inherit' }}><Icon fontSize="small" /></ListItemIcon>
            <ListItemText primary={label} slotProps={{ primary: { sx: { fontSize: 13 } } }} />
          </ListItemButton>
        ))}
      </List>
      <Box sx={{ mt: 'auto', px: 2, pb: 2, pt: 5 }}>
        <Divider sx={{ borderColor: '#ffffff25', mb: 2 }} />
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center', minWidth: 0 }}>
          <Avatar sx={{ bgcolor: '#a9442d', width: 32, height: 32, fontSize: 13 }}>{initials}</Avatar>
          <Box sx={{ minWidth: 0, overflowWrap: 'anywhere' }}><Typography variant="body2" sx={{ color: '#fff' }}>{profile.user.display_name}</Typography><Typography variant="caption" sx={{ color: '#c6d2d5' }}>{profile.user.email}</Typography></Box>
        </Stack>
        <SignOutButton />
      </Box>
    </Box>
  )

  return (
    <Box sx={{ minHeight: '100vh' }}>
      <Box component="a" href="#main-content" sx={{ position: 'fixed', left: 12, top: -100, zIndex: 2000,
        bgcolor: 'background.paper', p: 2, '&:focus': { top: 12 } }}>Skip to content</Box>
      <AppBar position="fixed" elevation={0} sx={{ bgcolor: '#fff', color: 'text.primary', borderBottom: '1px solid #e1e7e3',
        ml: desktop ? `${drawerWidth}px` : 0, width: desktop ? `calc(100% - ${drawerWidth}px)` : '100%' }}>
        <Toolbar sx={{ gap: 1.5, minHeight: { xs: 64, md: 76 } }}>
          {!desktop && <IconButton edge="start" aria-label="Open navigation menu" aria-expanded={menuOpen}
            aria-controls={menuOpen ? 'workspace-navigation' : undefined} onClick={() => setMenuOpen(true)}><MenuOutlined /></IconButton>}
          <Box sx={{ flexGrow: 1, minWidth: 0 }}><Typography variant="body2" noWrap title={membership.organization_name} sx={{ fontWeight: 600 }}>{membership.organization_name}</Typography><Typography variant="caption" color="text.secondary">Procure-to-pay workspace</Typography></Box>
          {profile.memberships.length > 1 && <Box sx={{ width: { xs: 160, md: 260 }, minWidth: 0 }}><OrganizationSelector /></Box>}
        </Toolbar>
      </AppBar>
      <Drawer variant={desktop ? 'permanent' : 'temporary'} open={desktop || menuOpen} onClose={() => setMenuOpen(false)} slotProps={{ paper: { 'aria-label': 'Workspace menu' } }}
        sx={{ '& .MuiDrawer-paper': { width: drawerWidth, maxWidth: '100vw', bgcolor: '#152934', color: '#fff', border: 0 } }}>
        {navigation}
      </Drawer>
      <Box component="main" id="main-content" tabIndex={-1} sx={{ ml: desktop ? `${drawerWidth}px` : 0,
        pt: { xs: '96px', md: '112px' }, px: { xs: 3, md: 5 }, pb: 4, minWidth: 0 }}>
        <Box sx={{ maxWidth: 1160, mx: 'auto' }}>
          <Box aria-live="polite" sx={{ position: 'absolute', width: '1px', height: '1px', overflow: 'hidden', clipPath: 'inset(50%)', whiteSpace: 'nowrap' }}>{workspaceRoutes.find(r => (r.path === location.pathname || location.pathname.startsWith(r.path + '/')))?.label}</Box><Outlet />
          <Box component="footer" sx={{ borderTop: '1px solid #dfe6e2', mt: 5, pt: 2 }}>
            <Typography variant="caption" color="text.secondary">Intake readiness means evidence is finalized. Owners can start analysis from supported finalized batches. Case browsing is read-only. Clearance never authorizes payment.</Typography>
          </Box>
        </Box>
      </Box>
    </Box>
  )
}
