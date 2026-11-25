import { createTheme } from '@mui/material/styles'

// Surface roles shared by delivered pages and future workspace components.
export const surfaces = {
  canvas: '#e9eff5', paper: '#ffffff', header: '#f7faff', topbar: '#fafdff',
  border: '#d5e0e8', shadow: '0 5px 18px #243d5610',
  primary: '#5154b8', primaryDark: '#3c3f91', primaryTint: '#eeedfc', focus: '#6467bf',
  navy: '#152934', navigationText: '#c6d2d5', brand: '#b8baff', navigationEdge: '#a4a8fa',
  explanation: '#eef4fa', explanationText: '#405970', explanationHeading: '#496d92',
  source: '#edf2f7', processing: '#edf3f9', processingInfo: '#e5eef8', guidance: '#f8fbfe',
} as const

const focus = { outline: `3px solid ${surfaces.focus}`, outlineOffset: 3 }

export const theme = createTheme({
  breakpoints: { values: { xs: 0, sm: 600, md: 800, lg: 1200, xl: 1536 } },
  palette: {
    primary: { main: surfaces.primary, dark: surfaces.primaryDark, light: surfaces.primaryTint },
    background: { default: surfaces.canvas, paper: surfaces.paper },
    divider: surfaces.border,
    warning: { main: '#956521', contrastText: '#ffffff' },
    success: { main: '#26715e', contrastText: '#ffffff' },
    error: { main: '#ad4c43', contrastText: '#ffffff' },
    info: { main: '#4a6e90', contrastText: '#ffffff' },
    text: { primary: '#20313b', secondary: '#596970' },
    action: { selected: surfaces.primaryTint, hover: '#f1f5fa' },
  },
  typography: {
    fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
    h1: { fontSize: '2rem', fontWeight: 650, letterSpacing: '-.04em' },
    h2: { fontSize: '1.2rem', fontWeight: 600 },
    button: { textTransform: 'none' },
  },
  shape: { borderRadius: 10 },
  components: {
    MuiCssBaseline: { styleOverrides: {
      body: { backgroundImage: 'radial-gradient(ellipse at 100% 0%,#c9deeb80 0,transparent 55%),radial-gradient(ellipse at 10% 95%,#dbe4f280 0,transparent 55%)', backgroundAttachment: 'fixed' },
      'a:focus-visible, summary:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible, [tabindex]:focus-visible': focus,
    } },
    MuiButtonBase: { defaultProps: { disableRipple: true }, styleOverrides: { root: { '&:focus-visible': focus } } },
    MuiButton: { styleOverrides: {
      outlined: { borderColor: surfaces.primary },
      contained: { '&.MuiButton-colorPrimary': { boxShadow: '0 4px 10px #5154b829' } },
    } },
    MuiPaper: { styleOverrides: { root: { backgroundImage: 'none' }, outlined: { borderColor: surfaces.border, boxShadow: surfaces.shadow } } },
    MuiOutlinedInput: { styleOverrides: { root: { backgroundColor: surfaces.paper }, notchedOutline: { borderColor: '#7c8c9b' } } },
    MuiTableCell: { styleOverrides: { head: { backgroundColor: surfaces.header, color: '#596970' } } },
    MuiDialog: { styleOverrides: { paper: { backgroundColor: surfaces.paper, border: `1px solid ${surfaces.border}` } } },
    MuiDialogTitle: { styleOverrides: { root: { backgroundColor: surfaces.header, borderBottom: `1px solid ${surfaces.border}` } } },
    MuiDialogActions: { styleOverrides: { root: { backgroundColor: surfaces.guidance } } },
    MuiAccordion: { styleOverrides: { root: { boxShadow: 'none' } } },
  },
})
