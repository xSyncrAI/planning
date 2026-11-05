import { initializeTokenBoundary } from './account/tokens'

// Scrub before loading/rendering the account component tree (including StrictMode).
initializeTokenBoundary()
void import('./render')
