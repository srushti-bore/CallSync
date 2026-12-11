# ADR-001: Employee Android Technology Stack

- **Status:** Confirmed (Step 0 Decision)
- **Date:** 9 December 2026
- **Linked SRS Decisions:** `DEC-001`, `DEC-022`

## Context
CallSync requires an India-first employee Android application supporting daily CRM queues, manual user-selected audio recording import, resumable background uploads, and strict credential security.

## Decision
Use **native Android with Kotlin + Jetpack Compose**, adopting Android Storage Access Framework (`OpenMultipleDocuments`) for manual user-selected recording import, `WorkManager` for resumable chunked uploads, and `EncryptedSharedPreferences` / Android Keystore for token protection. Cross-platform alternatives (including Flutter) are excluded.

## Consequences
- Full access to Android background upload reliability (`WorkManager`) and storage/permission APIs without cross-platform bridge limitations.
- Must test explicitly across target pilot Android OS versions and OEM devices; never promise universal automatic SIM call recording.
