# Spec Delta

## ADDED Requirements

### Requirement: Ordinary environment has no reset
The ordinary Compose environment SHALL keep having no reset command, and demo tooling SHALL NOT operate on it. Ordinary preparation SHALL refuse a private folder that holds a demo claim, without writing any file.

#### Scenario: Ordinary preparation with a demo folder
- **WHEN** ordinary `prepare` or `./scripts/compose.sh` is pointed at a demo private folder
- **THEN** it exits non-zero, and the folder is unchanged

#### Scenario: Reset requested for the ordinary project
- **WHEN** a developer looks for a way to reset the ordinary project
- **THEN** no command offers it, and documentation points to the separate demo environment and the disposable harness
