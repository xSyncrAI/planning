# Spec Delta

## ADDED Requirements

### Requirement: Reference shell geometry and hierarchy
The authenticated shell SHALL match the pinned final mock's navigation/topbar dimensions, content width/padding, typography scale, icons, selected navigation, organization context and account/footer composition. It SHALL adapt long real identities and multiple memberships without inventing identity or hiding authorized navigation. Shared changes SHALL retain account, Overview and intake usability.

#### Scenario: Desktop reference comparison
- **WHEN** the app and pinned mock are compared at identical desktop viewport, zoom and fonts
- **THEN** shell proportions, content start, spacing and heading hierarchy agree with the reference, while identity and membership controls use actual validated context

#### Scenario: Narrow menu and shared destinations
- **WHEN** keyboard users open/dismiss the 390px menu and visit review, Overview, accounts or intake
- **THEN** navigation, visible focus, safe heading destinations and readable wrapping remain usable without page overflow or regression of real session/organization controls

#### Scenario: Production footer
- **WHEN** the shell footer is shown
- **THEN** it retains synthetic-evidence and no-payment-authority guidance without prototype reset controls, sample identity, UI-concept claims or unsupported provider claims
