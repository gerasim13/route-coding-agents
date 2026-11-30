---
name: route-coding-agents
description: Delegate coding work across Claude, Codex, LiteLLM, and OpenRouter with risk-gated plan grilling, visible workers, and independent verification.
metadata:
  author: gerasim13
  version: "1.0.0"
  tags:
    - routing
    - multi-agent
    - workflow
    - verification
---

# Route coding agents

Coordinate a supervisor, bounded coding workers, and independent verifiers to maximize verified completed work per unit of subscription or API capacity.

## Purpose

Use this skill when the user asks to delegate coding work, reduce token burn, orchestrate multiple coding models, grill a complex plan, verify cheaper worker output, control API spend, or recover a failed agent run.

Do not use this skill for simple single-file edits or pure Q&A where native single-agent execution is faster and cheaper.

## Prerequisites

- **Claude Code / Desktop with `ai-router` plugin**: Invoke `/ai-router:start-workflow <rough software goal>` or the expert fast path `/ai-router:workflow <precise software task>`. Inspect live graphs via `/workflows`.
- **Non-Claude harnesses (Codex, OpenCode, Warp, Antigravity)**: Reproduce the same supervisor, worker, and verifier graph using native subagents/tasks or `scripts/router-run`, without claiming Claude's native `/workflows` UI.
- **Provider configuration**: Keep API keys and private endpoints outside the repo under `~/.config/ai-coding-router/` (see `templates/providers.private.example.json` and `references/routing-policy.md`).

## Instructions

### Core invariants

1. Use official subscription clients and documented provider APIs only. Never reuse browser cookies, OAuth sessions, or credentials across harnesses, and never rotate accounts to evade quotas.
2. Never invoke Antigravity from this router, and never send secrets, `.env` files, credentials, or unrelated files to workers.
3. Work inside the current session checkout; treat pre-existing dirty files as baseline and compare against pre-workflow evidence rather than requiring a clean worktree.
4. Keep workers read/write-scoped only: workers never commit, push, merge, rebase, reset, clean, stash, or publish.
5. Resolve applicable root and nested `AGENTS.md`, `CLAUDE.md`, `CONTEXT.md`, and explicit `@`-imported Markdown rules before planning; require matching `context_receipt` values from model nodes.
6. Persist one macro `ArchitectureContract` across waves; reopen it only on concrete evidence contradicting a named invariant, and require explicit operator approval plus a dollar cap before using premium routes.
7. Treat every failing, flaky, timed-out, or pre-existing test failure in the mandatory suite as a release blocker (`BLOCKED` remains inspectable without locking the worktree).

### Planning and risk-gated grill

For each wave of 1–2 immediate tasks, specify objective, artifact, allowed paths, non-goals, dependencies, worker/verifier escalation ladders, targeted/affected/regression commands, grill level, and approved fallbacks:

| Level | Primary routes | Role |
|---|---|---|
| Routine | MiniMax high-speed, DeepSeek Flash, Codex Luna/low, Claude Haiku | Discovery, logs, test inventory, mechanical edits |
| Strong | MiniMax M3, Qwen, GLM, DeepSeek Pro, Codex Terra/medium, Claude Sonnet | Multi-file implementation and debugging |
| Frontier | Codex Sol/high, Claude Opus/high, Claude Best/high (`Fable` when entitled), OpenRouter frontier | Architecture, ambiguity, repeated failures |
| Specialist | Kimi K3 | Explicitly approved long-context analysis |

- **Routine tasks** with clear contracts and oracle skip adversarial grill.
- **Strong tasks** run one independent strong/frontier assumption & failure-mode griller.
- **Frontier, security, migration, concurrency, or architecture tasks** run at least two independent frontier grillers from distinct providers before locking the wave.
- Bound architecture planning graphs to 12 model calls (initial macro draft + 1 macro repair + 1 tactical repair, 2 visible attempts per node, 120s external timeout, 8 native turns) and at most 2 complete planning passes per cycle (`initial` + one finalizing pass after one consolidated user-authority question).

### Execution, verification, and escalation

1. Inspect the worker diff and allowed paths after each generation.
2. Run targeted and affected checks deterministically; on failure, perform one isolated rerun, summarize raw logs with a low-cost evidence node, and escalate diagnosis to a strong read-only diagnostician.
3. Verify every worker output with a provider-independent verifier at least as capable as the worker (plus a separate test-intent verifier if an existing test changed).
4. Escalate failed tasks upward along the ladder—never retry the same failing weak model on the same failure—and reset to the task's initial level on the next task.
5. Before completion, run the full mandatory regression suite and final verifier ladder (only after the last dependency wave completes).

### Bundled CLI runner (outside Claude workflows)

Run health checks once after config or VPN changes, then invoke explicit operator-approved routes:

```bash
scripts/router-doctor
scripts/router-doctor --network
scripts/router-run --profile build --model "<approved-worker-route>" --dir "$PWD" --worktree-confirmed --prompt "Implement bounded task X"
scripts/router-run --profile verify --model "<approved-verifier-route>" --dir "$PWD" --prompt "Verify diff against spec Y"
```

## Examples

- **Should trigger — rough multi-file goal in Claude Code**:
  User: *"Refactor our session store to support Postgres without breaking SQLite, and verify everything cleanly."*
  Action: In Claude Code, invoke `/ai-router:start-workflow Refactor session store for Postgres + SQLite compatibility` to run bounded discovery, architecture grill, and staged waves.
- **Should trigger — delegate across harnesses outside Claude**:
  User: *"Run implementation on MiniMax and independently verify with Codex Terra using router-run."*
  Action: Verify health with `scripts/router-doctor`, obtain operator confirmation for billed routes, and execute `scripts/router-run --profile build --model "<approved-worker-route>"` followed by `--profile verify --model "<approved-verifier-route>" --json`.
- **Should trigger — precise pre-scoped task in Claude Code**:
  User: *"`/ai-router:workflow Fix off-by-one bug in crates/core/src/cursor.rs:42` and pass cargo test -p core."*
  Action: Delegate directly to the expert fast path in `/ai-router:workflow`.
- **Should NOT trigger — trivial typo or pure explanation**:
  User: *"Rename variable `foo` to `bar` on line 12"* or *"What does `ArchitectureContract` mean?"*
  Action: Answer or edit directly without spawning a multi-model supervisor graph.

## Limitations

- Claude's live `/workflows` UI, native `Workflow` graph compiler, and hook enforcement only run in Claude Code/Desktop with `ai-router` installed; other harnesses execute the protocol natively or via `scripts/router-run`.
- Request capacity is a hard preflight gate: healthy routes whose context window or body limit cannot fit the scoped prompt are skipped rather than counted as model failures.
- All-review workflows stay strictly read-only and surface a `BLOCKED` finding rather than modifying source files.

## Troubleshooting

- **Route unavailable or VPN changed**: Run `scripts/router-doctor --network` (in Claude: `/ai-router:doctor fresh`) to refresh the 120s health cache and inspect missing binaries (`codex`, `opencode`, corporate LiteLLM proxy reachability).
- **Worker fails repeatedly at the same tier**: Do not re-run the same weak model; summarize logs via a routine node, run a strong read-only diagnostician, and escalate the retry to the next ladder tier (`strong` -> `frontier`).
- **Missing or mismatched `context_receipt`**: Re-run workspace inspection and verify every worker prompt embeds the exact scoped `AGENTS.md` / `CLAUDE.md` / `CONTEXT.md` digest rather than paraphrasing rules.
- **Blocked state stalls progress**: Inspect the recorded `BLOCKED` payload; `BLOCKED` never locks the worktree—resolve the external blocker, adjust scope, or continue natively / start a fresh router session.
