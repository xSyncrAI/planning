# Spec Delta

## MODIFIED Requirements

### Requirement: Mock-aligned shell and honest content states
The shell SHALL follow the mock's navy navigation, light blue-slate canvas, white content surfaces and indigo emphasis, organization header and account footer, using real context. Loading/error/no-access views SHALL be accessible and responsive. Unimplemented business destinations SHALL explain their pending functionality without sample metrics/actions. Prototype reset/expiry controls SHALL NOT appear in runtime product navigation.

#### Scenario: Desktop and narrow-screen review
- **WHEN** the shell is inspected at desktop and 390-pixel widths with keyboard navigation
- **THEN** it matches the scoped mock structure/theme, supports visible focus, heading focus, menu dismissal and readable wrapping without page overflow

#### Scenario: Account versus business delivery
- **WHEN** authenticated navigation works before the business-page stories
- **THEN** current account context is real while business content remains explicitly unavailable, with no copied Acme/Jamie identity or synthetic reconciliation results
#### Scenario: Mock adaptation for delivered intake
- **WHEN** the user creates or inspects intake
- **THEN** the mock-aligned layout uses real upload and validation feedback, View files and Inspect evidence actions, and explicit Finalize intake instead of sample processing or case outcomes


## ADDED Requirements

### Requirement: Consistent application surfaces
Delivered workspace pages and dialogs SHALL share the final mock palette: white content surfaces, cool headers, subtle shadows and dark readable text over a light blue-slate canvas. Explanation panels SHALL use pale blue surfaces with readable dark text. Source-document paper SHALL remain white. Pending destinations SHALL receive consistent styling without fabricated functionality.

#### Scenario: Inspect delivered destinations
- **WHEN** an owner visits Overview, Batches, batch detail, Evidence library, Review queue, case inspection or an unfinished destination
- **THEN** the final mock palette is consistent across content, tables, explanation sections, loading, empty and error states, with no superseded ivory, dark-slate content panels or terracotta emphasis

#### Scenario: Inspect evidence and dialogs
- **WHEN** the user opens an available evidence viewer or dialog
- **THEN** document paper stays white, text and tables remain readable, and dialog surfaces use cool headers and content colors consistent with their purpose

#### Scenario: Processing palette reuse
- **WHEN** a processing dialog is delivered by its owning story
- **THEN** it uses the shared cool dialog palette with blue informational and neutral guidance surfaces while retaining distinct stage icon colors

### Requirement: Accessible theme states
Primary actions, accent text and focus SHALL use the indigo palette with distinct hover, selected and disabled states. Warning, success, error and informational states SHALL retain distinct semantic colors and textual or icon cues. Enabled text SHALL meet 4.5:1 contrast, or 3:1 for large text; required control boundaries and focus indicators SHALL meet 3:1 against adjacent colors.

#### Scenario: Keyboard and control states
- **WHEN** users tab through links, buttons, fields, selects, tabs, accordions and dialog controls at desktop and 390px widths
- **THEN** focus is visible and unclipped, selected states remain identifiable, disabled controls remain distinguishable, and readable content does not create page-level horizontal overflow

#### Scenario: Semantic results and explanations
- **WHEN** warning, success, error and informational feedback or long explanations appear
- **THEN** their meaning remains distinguishable beyond color, text retains accessible contrast and wrapping, and indigo branding does not recolor every outcome as a primary action
