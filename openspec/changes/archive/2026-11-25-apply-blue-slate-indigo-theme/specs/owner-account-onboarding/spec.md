# Spec Delta

## MODIFIED Requirements

### Requirement: Account routes and presentation
The application SHALL provide public sign-in, registration, verification request/confirmation and recovery request/reset pages matching the scoped account mock. Desktop and 390px layouts SHALL support keyboard operation, meaningful focus, labelled inputs, autofill, password visibility and accessible validation/loading/results. Runtime SHALL NOT expose sample credentials, simulated mail links, scenario controls or fabricated workspace authority.

#### Scenario: Inspect account pages
- **WHEN** a user opens `/login`, `/register`, `/verify-email/request`, `/verify-email`, `/forgot-password` or `/reset-password`
- **THEN** the relevant real account flow uses the mock's navy evidence panel, light blue-slate form canvas, white content surfaces and indigo actions/focus; the illustration reduces to a compact brand header on narrow screens without horizontal overflow

#### Scenario: Keyboard and password interactions
- **WHEN** the user navigates by keyboard, submits with Enter, pastes a password or toggles its visibility
- **THEN** focus stays predictable, errors are associated with fields and announced, password visibility exposes its state, and login provides Caps Lock feedback without logging input
