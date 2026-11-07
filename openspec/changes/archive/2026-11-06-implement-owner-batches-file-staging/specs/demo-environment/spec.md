# Demo evidence reset delta

## MODIFIED Requirements

### Requirement: Contained reset
Reset SHALL require `--confirm xsyncrai_demo` and the target proof, and SHALL replace only `xsyncrai_demo` with an empty, marked, migrated database. It removes everything in that database, including unrelated records there, and SHALL report how many non-demo accounts it removed. It SHALL remove only attributable files from this project's verified quarantine and evidence volumes. Every other database, role, volume, and private file SHALL be unchanged.

#### Scenario: Missing or wrong confirmation
- **WHEN** reset runs without the exact confirmation
- **THEN** it refuses before connecting to PostgreSQL

#### Scenario: Containment
- **WHEN** reset runs while sentinels exist in another database of the demo cluster, in the default database, in another Compose project, in cluster roles, and in the private folder
- **THEN** every sentinel is unchanged, only `xsyncrai_demo` has been replaced, and file removal is confined to verified attributable demo evidence

### Requirement: No write after the final evidence check
The final evidence inventory SHALL run after the fence, using read-only mounts, and the running-container check SHALL repeat after it. Reset SHALL count again after file removal and replacement and before granting access. Supported tools SHALL NOT write between inventory and completion; a write by other means SHALL be detected. Every new file writer SHALL participate in quiescence and require a successful database reservation before writing.

#### Scenario: Service restarted after the fence
- **WHEN** `api` is restarted between the fence and the final check
- **THEN** it cannot reach the database, registration creates no row, upload cannot reserve or write a file, and reset refuses and releases before destruction

#### Scenario: File appears before the final count
- **WHEN** an unattributable file is planted before the final inventory
- **THEN** reset refuses, the database is unchanged, and the file remains

#### Scenario: File appears after the final count
- **WHEN** a file outside the captured inventory is planted between the final inventory and the drop
- **THEN** reset detects it before granting access, exits non-zero and leaves the file; if destruction has begun it keeps the fence and recovery journal

### Requirement: Reset refuses evidence files
Reset SHALL refuse when evidence inventory, attribution or containment cannot be proved. Attributable demo files SHALL be removable only after target proofs, exact confirmation, writer quiescence and a durable recovery journal. Removal SHALL use fixed verified project roots, never caller or database paths. Interruption SHALL preserve enough information to finish removal and database replacement without releasing inconsistent state.

#### Scenario: Evidence file present
- **WHEN** a file exists in a demo evidence volume but cannot be attributed to this project's generated intake storage layout
- **THEN** reset refuses, reports a safe count without file names, and the database and file are unchanged

#### Scenario: Admitted and abandoned demo files
- **WHEN** the verified inventory contains attributable admitted evidence and abandoned attempt files
- **THEN** reset journals the inventory and removes those files only within the verified demo volumes before releasing a fresh database

#### Scenario: Interrupted after file removal
- **WHEN** reset stops after removing some files and before database replacement
- **THEN** runtime access stays fenced, setup refuses, and rerunning reset completes the recorded removal and database replacement

#### Scenario: Neighbor project volume
- **WHEN** another project's volume contains identically named directories and sentinel files
- **THEN** reset never mounts it for removal and every sentinel is unchanged
