import { createTheme } from '@mui/material/styles'

export const theme = createTheme({
  palette: {
    primary: { main: '#a9442d' },
    background: { default: '#f5f7f6', paper: '#ffffff' },
    text: { primary: '#20313b', secondary: '#687980' },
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
        root: { '&:focus-visible': { outline: '3px solid #d88456', outlineOffset: 3 } },
      },
    },
  },
})
