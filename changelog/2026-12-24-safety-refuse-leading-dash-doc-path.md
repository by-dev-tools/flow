## 2026-12-24 — SAFETY: doc paths beginning with `-` are refused before reaching find/ls/grep

- **Security fix** in `resolve-doc-slot.sh`. A `flow.config.json` or profile that sets any doc path
  to a value beginning with `-` (e.g. `-delete`) could cause GNU `find` to interpret the value as an
  action primary rather than a start path, potentially deleting `.md` files from the working directory.
  The resolver now checks the resolved path before any shell command and exits with an `⚠️ UNSAFE PATH`
  warning, so callers degrade gracefully.
