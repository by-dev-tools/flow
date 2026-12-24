### 2026-12-24 — A hook that nags a session waiting on a person is worse than no hook

**What was said** (Phase 4 dispatch, for Ben): "A hook that loops a session that is waiting on Ben is worse than no hook."

**Rule.** When a hook can't tell whether a session is finished or waiting on someone, it lets the session stop. Give it a cap that holds even when its wording check is
wrong, and test each kind of wait beside a twin without the wait that must be sent back. Tie it to the work it is about: a hook keyed to "this session once did X" also fires
on everything the session does afterwards.

**Applies to:** `plugins/flow/hooks/`, and any gate that can send an agent back.
