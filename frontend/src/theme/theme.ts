import { createTheme } from '@mui/material/styles'

export const theme = createTheme({
  breakpoints: { values: { xs: 0, sm: 600, md: 800, lg: 1200, xl: 1536 } },
  palette: {
    primary: { main: '#a9442d' },
    background: { default: '#f7f5f1', paper: '#ffffff' },
    text: { primary: '#20313b', secondary: '#596970' },
  },
  typography: {
    fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
    h1: { fontSize: '2rem', fontWeight: 650, letterSpacing: '-.04em' },
    h2: { fontSize: '1.2rem', fontWeight: 600 },
    button: { textTransform: 'none' },
  },
  shape: { borderRadius: 10 },
  components: {
    MuiButtonBase: {
      styleOverrides: {
        root: { '&:focus-visible': { outline: '3px solid #ba6b41', outlineOffset: 3 } },
      },
    },
  },
})
