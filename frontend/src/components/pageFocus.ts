// After a recheck of the same page, the workspace layout may return keyboard focus to
// the sidebar link the user was on, and the page behind it remounts a moment later.
// Pages ask here before moving focus to their heading: they leave a returned sidebar
// focus alone, and on a same-page recheck they do not scroll the reading position away.
let kept: HTMLElement | null = null
let recheck = false

export function noteWorkspaceFocus(state: { kept: HTMLElement | null; recheck: boolean }) { kept = state.kept; recheck = state.recheck }

export function focusPageHeading(selector = 'main h1') {
  if (kept && kept.isConnected && document.activeElement === kept) return
  kept = null
  document.querySelector<HTMLElement>(selector)?.focus({ preventScroll: recheck })
}
