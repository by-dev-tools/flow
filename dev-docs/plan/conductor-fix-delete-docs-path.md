## Approvals

Ben, 2026-12-24: "You're a worker on a small, approved fix (Ben said yes, 2026-12-24). One PR, small."

## Plan — SAFETY: refuse a leading-'-' docs path in the resolver

**Branch:** `conductor/fix-delete-docs-path`
**Mode:** tiny — no separate plan gate

### Spec-walk

| step | criterion | confidence | status |
|------|-----------|------------|--------|
| fix | resolver refuses a path beginning with '-' before any find/ls/grep | HIGH | [x] |
| fix | every other command-line site for config-derived paths is checked and accounted for | HIGH | [x] |
| eval | sec 3: resolver output contains UNSAFE PATH for historyPath="-delete" | HIGH | [x] |
| eval | sec 4: sentinel file in -delete dir survives resolution | HIGH | [x] |
| eval | mutation: revert fix → sec 3 goes red | HIGH | [x] |
| docs | history entry with SAFETY marker | HIGH | [x] |
