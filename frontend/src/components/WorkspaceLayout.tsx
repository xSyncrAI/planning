import { ProgressProvider } from '../progress/ProgressContext'
import { ProgressWorkspace } from '../progress/ProgressWorkspace'
import { surfaces } from '../theme/theme'
import { Component, useEffect, useRef, useState, type ReactNode } from 'react'
import { AppBar, Avatar, Box, Divider, Drawer, IconButton, List, ListItemButton,
  ListItemIcon, ListItemText, Skeleton, Stack, Toolbar, Typography, useMediaQuery, useTheme } from '@mui/material'
import MenuOutlined from '@mui/icons-material/MenuOutlined'
import CloseOutlined from '@mui/icons-material/CloseOutlined'
import SyncAltOutlined from '@mui/icons-material/SyncAltOutlined'
import { NavLink, Outlet, useLocation, useNavigate, useOutletContext } from 'react-router'
import { OrganizationSelector, SignOutButton, type WorkspaceAccess } from '../session/SessionBoundary'
import { useAppSelector } from '../session/store'
import { workspaceRoutes } from '../app/routes'
import { PendingPage } from './PageHeadings'
import { noteWorkspaceFocus } from './pageFocus'

const drawerWidth = 224
const navigationRowSx = { borderRadius: 1, mb: .75, color: '#c6d2d5', py: 1.25, px: 2 }
const currentRowSx = { bgcolor: '#ffffff12', color: '#fff', boxShadow: `inset 3px 0 ${surfaces.navigationEdge}` }
// One name line and up to two email lines in both states, so the avatar stays put.
const identityTextSx = { minWidth: 0, minHeight: 58, display: 'flex', flexDirection: 'column', justifyContent: 'center', overflowWrap: 'anywhere' } as const
interface Intent { route: string; key: string; authority: string | null }
// Same history entry, and (once known) the same confirmed user and organization.
const sameScope = (made: { key: string; authority: string | null }, key: string, authority: string | null) =>
  made.key === key && (made.authority === null || authority === null || made.authority === authority)
const routeOf = (target: EventTarget | null) => (target instanceof Element ? target.closest<HTMLElement>('[data-route]')?.dataset.route : undefined) ?? null
const isCurrent = (path: string, pathname: string) => pathname === path || pathname.startsWith(path + '/')

// Reads keyboard focus in the sidebar just before a check replaces the links, so the
// same link can take focus back when the check of the same route succeeds.
class NavigationFocus extends Component<{ held: boolean; onHeld: (href: string | null) => void; children: ReactNode }> {
  getSnapshotBeforeUpdate(previous: { held: boolean }) {
    if (previous.held || !this.props.held) return null
    const active = document.activeElement
    return active instanceof HTMLAnchorElement && active.closest('#workspace-navigation') ? active.getAttribute('href') : null
  }
  componentDidUpdate(_props: unknown, _state: unknown, href: string | null) { if (this.props.held) this.props.onHeld(href) }
  render() { return this.props.children }
}

export function WorkspaceLayout() {
  const desktop = useMediaQuery(useTheme().breakpoints.up('md'))
  const [menuOpen, setMenuOpen] = useState(false)
  const location = useLocation()
  const navigate = useNavigate()
  const session = useAppSelector(s => s.session)
  const access = useOutletContext<WorkspaceAccess | undefined>()
  const checked = access?.checked === true && session.status === 'ready' && session.path === location.pathname
  const profile = checked ? session.profile : null
  const selected = useAppSelector(s => s.workspace.selectedOrganization)
  const membership = profile?.memberships.find(m => m.organization_id === selected)
  const confirmed = checked && !!membership

  // A press on a sidebar row is kept as navigation intent. Nothing navigates while
  // access is being checked: the intent is replayed through the router only after
  // this tab's check succeeds, and is discarded with the layout if the check fails.
  // This keeps the click whose mousedown refocused the window: the focus event starts
  // a check that replaces the links before the press is delivered, and if the check
  // ends before release Chrome sends no click at all (the pressed node is gone), so
  // the press is completed on pointerup. While a replay is pending the held view
  // stays, so the page being left is not remounted.
  // An intent belongs to the history entry and the authority (user and organization)
  // it was made under. It is discarded if the user moves in history (for example
  // Back) or if the check confirms a different user or organization. Before the
  // first confirmed check of this layout there is no earlier authority to compare.
  const authority = confirmed && profile ? `${profile.user.id}:${selected}` : null
  const lastAuthority = useRef<string | null>(null)
  const [intent, setIntent] = useState<Intent | null>(null)
  if (intent !== null && (intent.route === location.pathname || !sameScope(intent, location.key, authority))) setIntent(null)
  const replaying = confirmed && intent !== null
  const allowed = confirmed && !replaying
  useEffect(() => { if (allowed) lastAuthority.current = authority }, [allowed, authority])
  const initials = allowed && profile ? profile.user.display_name.trim().split(/\s+/).slice(0, 2).map(n => n[0]).join('').toUpperCase() : ''
  useEffect(() => { if (replaying && intent) navigate(intent.route) }, [replaying, intent, navigate])
  const queue = (route: string) => setIntent({ route, key: location.key, authority: lastAuthority.current })
  const press = useRef<{ route: string; held: boolean; key: string; authority: string | null } | null>(null)
  const handled = useRef(false)
  const navFocus = useRef<string | null>(null)
  const focusedPath = useRef<string | null>(null)
  const onRowsPointerDown = (e: React.PointerEvent) => {
    handled.current = false
    const route = e.button === 0 ? routeOf(e.target) : null
    press.current = route ? { route, held: !allowed, key: location.key, authority: lastAuthority.current } : null
  }
  const onRowsPointerUp = (e: React.PointerEvent) => {
    const started = press.current
    press.current = null
    if (!started || routeOf(e.target) !== started.route) return
    if (allowed && !started.held) return // an ordinary link press; the link handles it
    // The press belongs to the history entry and authority where it began. If either has
    // changed by release (for example Back during the check), it is discarded, and its
    // follow-up click is suppressed so it cannot be queued again under the new entry.
    handled.current = true
    if (!sameScope(started, location.key, authority)) return
    setMenuOpen(false)
    if (!allowed) setIntent({ route: started.route, key: started.key, authority: started.authority })
    else if (started.route !== location.pathname) navigate(started.route)
  }
  // A press completed above must not also activate the restored link.
  const onRowsClickCapture = (e: React.MouseEvent) => { if (handled.current) { handled.current = false; e.preventDefault() } }
  const onRowsClick = (e: React.MouseEvent) => {
    // Activation without a pointer press (for example assistive or synthetic clicks).
    const route = routeOf(e.target)
    if (!route || e.defaultPrevented || allowed) return
    queue(route); setMenuOpen(false)
  }
  useEffect(() => {
    document.title = `xSyncrAI · ${workspaceRoutes.find(route => isCurrent(route.path, location.pathname))?.label ?? 'Workspace'}`
    if (!allowed) return
    const changed = focusedPath.current !== location.pathname
    focusedPath.current = location.pathname
    const restore = navFocus.current
    navFocus.current = null
    const link = !changed && restore ? document.querySelector<HTMLElement>(`#workspace-navigation a[href="${restore}"]`) : null
    noteWorkspaceFocus({ kept: link, recheck: !changed })
    if (link) { link.focus(); return }
    // Focus the heading of a new destination, or when a recheck disposed the focused
    // element; otherwise leave the user's focus where it is.
    const active = document.activeElement
    if (changed || !active || active === document.body) document.querySelector<HTMLElement>('main h1')?.focus({ preventScroll: !changed })
  }, [location.pathname, allowed])

  // Only geometry (never content) is remembered while access is confirmed. A held check
  // keeps the progress slot and, for the same route, the page height; after the check
  // the height stays reserved until the remounted page has grown back, so the scroll
  // position and the footer do not collapse and spring back while it reloads.
  const bannerBox = useRef<HTMLDivElement>(null)
  const pageBox = useRef<HTMLDivElement>(null)
  const [geometry, setGeometry] = useState({ banner: 0, path: '', height: 0 })
  const [reserve, setReserve] = useState<{ path: string; height: number } | null>(null)
  useEffect(() => {
    if (!allowed || typeof ResizeObserver === 'undefined') return
    const path = location.pathname
    const observer = new ResizeObserver(() => {
      const height = pageBox.current?.offsetHeight ?? 0
      setGeometry({ banner: bannerBox.current?.offsetHeight ?? 0, path, height })
      setReserve(current => current && (current.path !== path || height >= current.height) ? null : current)
    })
    if (bannerBox.current) observer.observe(bannerBox.current)
    if (pageBox.current) observer.observe(pageBox.current)
    return () => observer.disconnect()
  }, [allowed, location.pathname])
  useEffect(() => {
    if (!reserve || !allowed) return
    const timer = setTimeout(() => setReserve(null), 4000)
    return () => clearTimeout(timer)
  }, [reserve, allowed])
  const sameRoute = geometry.path === location.pathname && geometry.height > 0
  if (!allowed && sameRoute && reserve?.height !== geometry.height) setReserve({ path: location.pathname, height: geometry.height })
  const minHeight = !allowed && sameRoute ? geometry.height : reserve?.path === location.pathname ? reserve.height : 0

  const rows = workspaceRoutes.map(({ path, label, icon: Icon }) => allowed
    ? <ListItemButton key={path} component={NavLink} to={path} data-route={path} onClick={() => setMenuOpen(false)}
      sx={{ ...navigationRowSx, '&:hover': { bgcolor: '#ffffff0c' }, '&[aria-current="page"]': currentRowSx }}>
      <ListItemIcon sx={{ minWidth: 36, color: 'inherit' }}><Icon fontSize="small" /></ListItemIcon>
      <ListItemText primary={label} slotProps={{ primary: { sx: { fontSize: 13 } } }} />
    </ListItemButton>
    // Same public route label and geometry while held, but not a link and not navigation.
    : <Box key={path} data-route={path} sx={{ ...navigationRowSx, display: 'flex', alignItems: 'center', minWidth: 0, cursor: 'pointer', ...(isCurrent(path, location.pathname) ? currentRowSx : {}) }}>
      <ListItemIcon sx={{ minWidth: 36, color: 'inherit' }}><Icon fontSize="small" /></ListItemIcon>
      <ListItemText primary={label} slotProps={{ primary: { sx: { fontSize: 13 } } }} />
    </Box>)

  const navigation = (
    <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column', p: 2 }}>
      <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', px: 1.5, py: 2.5 }}>
        <SyncAltOutlined sx={{ color: surfaces.brand, border: '1px solid #70838b', borderRadius: 1, p: .5, fontSize: 36 }} />
        <Typography component="span" sx={{ color: '#fff', fontWeight: 700, fontSize: 25, letterSpacing: '-1px' }}>xSyncrAI</Typography>
        {!desktop && <IconButton aria-label="Close navigation menu" onClick={() => setMenuOpen(false)} sx={{ color: '#c6d2d5', position: 'absolute', top: 0, right: 0 }}><CloseOutlined /></IconButton>}
      </Stack>
      <Box sx={{ mx: 1, px: 1.5, py: 1.75, mb: 2.5, border: '1px solid #ffffff20', borderRadius: 1, overflowWrap: 'anywhere', color: '#fff' }}><Typography variant="caption" sx={{ color: '#b4c6ce' }}>Organization</Typography>{allowed ? <><Typography sx={{ fontWeight: 500, fontSize: 12 }}>{membership.organization_name}</Typography><Typography variant="caption" sx={{ textTransform: 'capitalize' }}>{membership.role}</Typography></> : <Box aria-hidden="true"><Typography sx={{ fontSize: 12 }}><Skeleton animation={false} width="85%" sx={{ bgcolor: '#ffffff20' }} /></Typography><Typography variant="caption" component="div"><Skeleton animation={false} width="40%" sx={{ bgcolor: '#ffffff20' }} /></Typography></Box>}</Box>
      <Typography variant="overline" sx={{ px: 2, mt: 2, color: '#b4c6ce', letterSpacing: '.16em', fontSize: 10 }}>Workspace</Typography>
      <Box onPointerDown={onRowsPointerDown} onPointerUp={onRowsPointerUp} onPointerCancel={() => { press.current = null }} onClickCapture={onRowsClickCapture} onClick={onRowsClick}>
        <NavigationFocus held={!allowed} onHeld={href => { if (href) navFocus.current = href }}>
          {allowed
            ? <List component="nav" aria-label="Workspace navigation" id="workspace-navigation" sx={{ mt: .5 }}>{rows}</List>
            : <List component="div" aria-hidden="true" sx={{ mt: .5 }}>{rows}</List>}
        </NavigationFocus>
      </Box>
      <Box sx={{ mt: 'auto', px: 2, pb: 2, pt: 5 }}>
        <Divider sx={{ borderColor: '#ffffff25', mb: 2 }} />
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center', minWidth: 0 }}>
          <Avatar sx={{ bgcolor: surfaces.primary, width: 32, height: 32, fontSize: 13 }}>{initials}</Avatar>
          <Box sx={identityTextSx}>{allowed && profile ? <><Typography variant="body2" sx={{ color: '#fff' }}>{profile.user.display_name}</Typography><Typography variant="caption" sx={{ color: '#c6d2d5' }}>{profile.user.email}</Typography></> : <Box aria-hidden="true"><Skeleton animation={false} width={100} sx={{ bgcolor: '#ffffff20' }} /><Skeleton animation={false} width={112} sx={{ bgcolor: '#ffffff20' }} /></Box>}</Box>
        </Stack>
        {allowed ? <SignOutButton /> : <Box aria-hidden="true" sx={{ height: 36 }} />}
      </Box>
    </Box>
  )

  return (
    <ProgressProvider key={`${session.profile?.user.id ?? 'none'}:${selected ?? 'none'}`} org={selected} enabled={allowed}>
    <Box sx={{ minHeight: '100vh' }}>
      <Box component="a" href="#main-content" sx={{ position: 'fixed', left: 12, top: -100, zIndex: 2000,
        bgcolor: 'background.paper', p: 2, '&:focus': { top: 12 } }}>Skip to content</Box>
      <AppBar position="fixed" elevation={0} sx={{ bgcolor: surfaces.topbar, color: 'text.primary', borderBottom: `1px solid ${surfaces.border}`,
        ml: desktop ? `${drawerWidth}px` : 0, width: desktop ? `calc(100% - ${drawerWidth}px)` : '100%' }}>
        <Toolbar sx={{ gap: 1.5, minHeight: { xs: 64, md: 76 } }}>
          {!desktop && <IconButton edge="start" aria-label="Open navigation menu" aria-expanded={menuOpen}
            aria-controls={menuOpen ? 'workspace-navigation' : undefined} onClick={() => setMenuOpen(true)}><MenuOutlined /></IconButton>}
          <Box sx={{ flexGrow: 1, minWidth: 0, display: 'flex', gap: 1.5, alignItems: 'center' }}>{allowed ? <Typography variant="body2" noWrap title={membership.organization_name} sx={{ fontWeight: 500, fontSize: 12 }}>{membership.organization_name}</Typography> : <Typography variant="body2" sx={{ fontSize: 12 }}><Skeleton animation={false} width={160} /></Typography>}<Typography variant="caption" color="text.secondary" sx={{ display: { xs: 'none', md: 'block' } }}>/　Procure-to-pay</Typography></Box>
          {allowed && profile && profile.memberships.length > 1 && <Box sx={{ width: { xs: 160, md: 260 }, minWidth: 0 }}><OrganizationSelector /></Box>}
        </Toolbar>
      </AppBar>
      <Drawer variant={desktop ? 'permanent' : 'temporary'} open={desktop || menuOpen} onClose={() => setMenuOpen(false)} slotProps={{ paper: { 'aria-label': 'Workspace menu' } }}
        sx={{ '& .MuiDrawer-paper': { width: drawerWidth, maxWidth: '100vw', bgcolor: surfaces.navy, color: '#fff', border: 0, '& :focus-visible': { outlineColor: surfaces.brand } } }}>
        {navigation}
      </Drawer>
      {/* The column fills the viewport, so the footer rests at the bottom while a page
          is checked or loading instead of rising and falling with the content. */}
      <Box component="main" id="main-content" tabIndex={-1} aria-busy={!allowed} sx={{ ml: desktop ? `${drawerWidth}px` : 0,
        pt: { xs: '88px', md: '110px' }, px: { xs: '18px', md: '38px' }, pb: '20px', minWidth: 0, minHeight: '100vh', boxSizing: 'border-box', display: 'flex', flexDirection: 'column',
        // While a same-page recheck swaps and reloads the page, browser scroll anchoring
        // would chase whichever node it picked (often the footer); keep scrollY as it is.
        overflowAnchor: minHeight ? 'none' : undefined }}>
        <Box sx={{ maxWidth: 1660, width: '100%', mx: 'auto', flex: 1, display: 'flex', flexDirection: 'column' }}>
          <Box aria-live="polite" sx={{ position: 'absolute', width: '1px', height: '1px', overflow: 'hidden', clipPath: 'inset(50%)', whiteSpace: 'nowrap' }}>{workspaceRoutes.find(r => isCurrent(r.path, location.pathname))?.label}</Box>
          <Box ref={bannerBox} sx={{ display: 'flow-root' }}>
            {allowed ? <ProgressWorkspace /> : <Box aria-hidden="true" sx={{ height: geometry.banner }} />}
          </Box>
          <Box sx={{ flex: 1, minHeight, minWidth: 0 }}>
            <Box ref={pageBox} sx={{ display: 'flow-root', minWidth: 0 }}>
              {allowed ? <Outlet /> : <PendingPage pathname={location.pathname} />}
            </Box>
          </Box>
          <Box component="footer" sx={{ borderTop: `1px solid ${surfaces.border}`, mt: 5, pt: 2 }}>
            <Typography variant="caption" color="text.secondary">Intake readiness means evidence is finalized. Owners can start analysis from supported finalized batches. Owner review actions require explicit confirmation. Clearance never authorizes payment.</Typography>
          </Box>
        </Box>
      </Box>
    </Box>
    </ProgressProvider>
  )
}
