import { ProgressProvider } from '../progress/ProgressContext'
import { ProgressWorkspace } from '../progress/ProgressWorkspace'
import { surfaces } from '../theme/theme'
import { useEffect, useState } from 'react'
import { AppBar, Avatar, Box, Divider, Drawer, IconButton, List, ListItemButton,
  ListItemIcon, ListItemText, Skeleton, CircularProgress, Stack, Toolbar, Typography, useMediaQuery, useTheme } from '@mui/material'
import MenuOutlined from '@mui/icons-material/MenuOutlined'
import CloseOutlined from '@mui/icons-material/CloseOutlined'
import SyncAltOutlined from '@mui/icons-material/SyncAltOutlined'
import { NavLink, Outlet, useLocation, useOutletContext } from 'react-router'
import { OrganizationSelector, SignOutButton, type WorkspaceAccess } from '../session/SessionBoundary'
import { useAppSelector } from '../session/store'
import { workspaceRoutes } from '../app/routes'

const drawerWidth = 224
const navigationRowSx = { borderRadius: 1, mb: .75, color: '#c6d2d5', py: 1.25, px: 2 }

function NavigationLabel({label,loading=false}:{label:string;loading?:boolean}) {
  // Use the same text metrics and ListItemText margins in both states. Only
  // public route labels reserve space; never keep account data for sizing.
  return <ListItemText primary={loading?<Box component="span" sx={{display:'block',position:'relative'}}>
    <Box component="span" sx={{visibility:'hidden'}}>{label}</Box>
    <Skeleton animation={false} variant="rounded" width={112} height={8} sx={{position:'absolute',left:0,top:'50%',transform:'translateY(-50%)',maxWidth:'100%',bgcolor:'#ffffff20'}}/>
  </Box>:label} slotProps={{primary:{sx:{fontSize:13}}}}/>
}

export function WorkspaceLayout() {
  const desktop = useMediaQuery(useTheme().breakpoints.up('md'))
  const [menuOpen, setMenuOpen] = useState(false)
  const location = useLocation()
  const session = useAppSelector(s => s.session)
  const access = useOutletContext<WorkspaceAccess | undefined>()
  const checked = access?.checked === true && session.status === 'ready' && session.path === location.pathname
  const profile = checked ? session.profile : null
  const selected = useAppSelector(s => s.workspace.selectedOrganization)
  const membership = profile?.memberships.find(m => m.organization_id === selected)
  const allowed = checked && !!membership
  const initials = allowed && profile ? profile.user.display_name.trim().split(/\s+/).slice(0, 2).map(n => n[0]).join('').toUpperCase() : ''

  useEffect(() => {
    document.title = `xSyncrAI · ${workspaceRoutes.find(route => (route.path === location.pathname || location.pathname.startsWith(route.path + '/')))?.label ?? 'Workspace'}`
    if(allowed)document.querySelector<HTMLElement>('main h1')?.focus()
  }, [location.pathname,allowed])

  const navigation = (
    <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column', p: 2 }}>
      <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', px: 1.5, py: 2.5 }}>
        <SyncAltOutlined sx={{ color: surfaces.brand, border: '1px solid #70838b', borderRadius: 1, p: .5, fontSize: 36 }} />
        <Typography component="span" sx={{ color: '#fff', fontWeight: 700, fontSize: 25, letterSpacing: '-1px' }}>xSyncrAI</Typography>
        {!desktop && <IconButton aria-label="Close navigation menu" onClick={() => setMenuOpen(false)} sx={{ color: '#c6d2d5', position: 'absolute', top: 0, right: 0 }}><CloseOutlined /></IconButton>}
      </Stack>
      <Box sx={{ mx:1, px:1.5, py:1.75, mb:2.5, border:'1px solid #ffffff20', borderRadius:1, overflowWrap: 'anywhere', color: '#fff' }}><Typography variant="caption" sx={{ color: '#b4c6ce' }}>Organization</Typography>{allowed?<><Typography sx={{ fontWeight:500,fontSize:12 }}>{membership.organization_name}</Typography><Typography variant="caption" sx={{ textTransform: 'capitalize' }}>{membership.role}</Typography></>:<Box aria-hidden="true"><Skeleton animation={false} width="85%" sx={{bgcolor:'#ffffff20'}}/><Skeleton animation={false} width="40%" sx={{bgcolor:'#ffffff20'}}/></Box>}</Box>
      <Typography variant="overline" sx={{ px: 2, mt: 2, color: '#b4c6ce', letterSpacing: '.16em', fontSize: 10 }}>Workspace</Typography>
      {allowed?<List component="nav" aria-label="Workspace navigation" id="workspace-navigation" sx={{ mt: .5 }}>
        {workspaceRoutes.map(({ path, label, icon: Icon }) => (
          <ListItemButton key={path} component={NavLink} to={path} onClick={() => setMenuOpen(false)}
            sx={{ ...navigationRowSx,
              '&:hover': { bgcolor: '#ffffff0c' },
              '&[aria-current="page"]': { bgcolor: '#ffffff12', color: '#fff', boxShadow: `inset 3px 0 ${surfaces.navigationEdge}` } }}>
            <ListItemIcon sx={{ minWidth: 36, color: 'inherit' }}><Icon fontSize="small" /></ListItemIcon>
            <NavigationLabel label={label}/>
          </ListItemButton>
        ))}
      </List>:<List component="div" aria-hidden="true" sx={{mt:.5}}>{workspaceRoutes.map(route=><Box key={route.path} sx={{...navigationRowSx,display:'flex',alignItems:'center',minWidth:0}}>
        <ListItemIcon sx={{minWidth:36}}><Skeleton animation={false} variant="circular" width={20} height={20} sx={{bgcolor:'#ffffff20'}}/></ListItemIcon>
        <NavigationLabel label={route.label} loading/>
      </Box>)}</List>}
      <Box sx={{ mt: 'auto', px: 2, pb: 2, pt: 5 }}>
        <Divider sx={{ borderColor: '#ffffff25', mb: 2 }} />
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center', minWidth: 0 }}>
          <Avatar sx={{ bgcolor: surfaces.primary, width: 32, height: 32, fontSize: 13 }}>{initials}</Avatar>
          <Box sx={{ minWidth: 0, overflowWrap: 'anywhere' }}>{allowed&&profile?<><Typography variant="body2" sx={{ color: '#fff' }}>{profile.user.display_name}</Typography><Typography variant="caption" sx={{ color: '#c6d2d5' }}>{profile.user.email}</Typography></>:<Box aria-hidden="true"><Skeleton animation={false} width={100} sx={{bgcolor:'#ffffff20'}}/><Skeleton animation={false} width={112} sx={{bgcolor:'#ffffff20'}}/></Box>}</Box>
        </Stack>
        {allowed?<SignOutButton />:<Box aria-hidden="true" sx={{height:36}}/>}
      </Box>
    </Box>
  )

  return (
    <ProgressProvider key={`${session.profile?.user.id??"none"}:${selected??"none"}`} org={selected} enabled={allowed}>
    <Box sx={{ minHeight: '100vh' }}>
      <Box component="a" href="#main-content" sx={{ position: 'fixed', left: 12, top: -100, zIndex: 2000,
        bgcolor: 'background.paper', p: 2, '&:focus': { top: 12 } }}>Skip to content</Box>
      <AppBar position="fixed" elevation={0} sx={{ bgcolor: surfaces.topbar, color: 'text.primary', borderBottom: `1px solid ${surfaces.border}`,
        ml: desktop ? `${drawerWidth}px` : 0, width: desktop ? `calc(100% - ${drawerWidth}px)` : '100%' }}>
        <Toolbar sx={{ gap: 1.5, minHeight: { xs: 64, md: 76 } }}>
          {!desktop && <IconButton edge="start" aria-label="Open navigation menu" aria-expanded={menuOpen}
            aria-controls={menuOpen ? 'workspace-navigation' : undefined} onClick={() => setMenuOpen(true)}><MenuOutlined /></IconButton>}
          <Box sx={{ flexGrow: 1, minWidth: 0, display:'flex',gap:1.5,alignItems:'center' }}>{allowed?<Typography variant="body2" noWrap title={membership.organization_name} sx={{ fontWeight:500,fontSize:12 }}>{membership.organization_name}</Typography>:<Skeleton animation={false} width={160}/>}<Typography variant="caption" color="text.secondary" sx={{display:{xs:'none',md:'block'}}}>/　Procure-to-pay</Typography></Box>
          {allowed && profile && profile.memberships.length > 1 && <Box sx={{ width: { xs: 160, md: 260 }, minWidth: 0 }}><OrganizationSelector /></Box>}
        </Toolbar>
      </AppBar>
      <Drawer variant={desktop ? 'permanent' : 'temporary'} open={desktop || menuOpen} onClose={() => setMenuOpen(false)} slotProps={{ paper: { 'aria-label': 'Workspace menu' } }}
        sx={{ '& .MuiDrawer-paper': { width: drawerWidth, maxWidth: '100vw', bgcolor: surfaces.navy, color: '#fff', border: 0, '& :focus-visible': { outlineColor: surfaces.brand } } }}>
        {navigation}
      </Drawer>
      <Box component="main" id="main-content" tabIndex={-1} aria-busy={!allowed} sx={{ ml: desktop ? `${drawerWidth}px` : 0,
        pt: { xs: '88px', md: '110px' }, px: { xs: '18px', md: '38px' }, pb: '20px', minWidth: 0 }}>
        <Box sx={{ maxWidth: 1660, mx: 'auto' }}>
          <Box aria-live="polite" sx={{ position: 'absolute', width: '1px', height: '1px', overflow: 'hidden', clipPath: 'inset(50%)', whiteSpace: 'nowrap' }}>{workspaceRoutes.find(r => (r.path === location.pathname || location.pathname.startsWith(r.path + '/')))?.label}</Box>
          {allowed&&<ProgressWorkspace/>}
          {allowed?<Outlet />:<Box role="status" sx={{minHeight:360}}><Stack direction="row" spacing={1.5} sx={{alignItems:'center',mb:4}}><CircularProgress size={20} aria-label="Checking account access"/><Typography color="text.secondary">Checking account access…</Typography></Stack><Box aria-hidden="true"><Skeleton animation={false} width="45%" height={48}/><Skeleton animation={false} width="70%"/><Skeleton animation={false} variant="rounded" height={220} sx={{mt:3}}/></Box></Box>}
          <Box component="footer" sx={{ borderTop: `1px solid ${surfaces.border}`, mt: 5, pt: 2 }}>
            <Typography variant="caption" color="text.secondary">Intake readiness means evidence is finalized. Owners can start analysis from supported finalized batches. Owner review actions require explicit confirmation. Clearance never authorizes payment.</Typography>
          </Box>
        </Box>
      </Box>
    </Box>
    </ProgressProvider>
  )
}
