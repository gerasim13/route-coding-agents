---
name: start-workflow
description: Launch a multi-wave AI Router campaign from a rough software goal with persistent ArchitectureContract, grill, and recovery. Use only for /ai-router:start-workflow.
argument-hint: "<rough software goal>"
disable-model-invocation: true
metadata:
  author: gerasim13
  version: "1.0.0"
  tags:
    - planning
    - architecture
    - orchestration
---

# Start a visible AI Router workflow

Bootstraps a multi-wave coding campaign from a rough goal in the current worktree, locking a compact-safe `ArchitectureContract` before detailing near-term tasks.

## Purpose

Use this skill ONLY when the user explicitly invokes `/ai-router:start-workflow` for an open-ended or rough software goal requiring architecture discovery, risk-gated adversarial grilling, and incremental dependency waves.

Do not use this skill when scope and acceptance checks are already crystal clear (use the expert fast path `/ai-router:workflow`), or for health/usage queries (`/ai-router:doctor`, `/ai-router:usage`).

## Prerequisites

- Active Claude Code/Desktop session **outside Auto mode** (Shift+Tab out of Auto mode before launching native `Workflow` so its background classifier cannot stall visible delegate calls mid-graph).
- Current working directory points to the target canonical git checkout (never spawn extra worktrees).
- Load required `ai-router` MCP tools via `ToolSearch`: `start_session`, `session_status`, `checkpoint_session`, `inspect_workspace`, `route_catalog`, `health`, `compile_planning_workflow`, `prepare_plan`, `compile_workflow`, `usage`.

## Instructions

### 1. Session recovery and non-generating workspace inspection

1. Call `start_session` with `$ARGUMENTS` and the absolute current working directory, then call `session_status` immediately.
2. On resume after `/compact`, restart, or interruption, follow `recovery_directive` strictly without reconstructing state from memory. Ordinary `"continue"` resumes the registered next step; if `controller.needs_recompile` is true, recompile the registered graph inside the same session. If an existing active session has a different goal and the user declines resuming it, checkpoint the old session `BLOCKED` and start fresh.
3. Never use `Edit`/`Write`/`Bash`/`Agent` to bypass registered graphs while claiming router verification (plugin hooks only police router-registered `Workflow` and delegate calls; native work continues unverified only when explicitly chosen).
4. Call `inspect_workspace` before planning: it captures git baseline (treating dirty files as baseline), candidate test commands, and a private MCP artifact digest (`RepositoryContextContract`) for root/nested `AGENTS.md`, `CLAUDE.md`, `CONTEXT.md`, and `@`-imports. Pass the **complete** `inspect_workspace` return object verbatim as `inspection` (never wrap it in `data`/`result`/`exact`).
5. Enforce `context_receipt`: never inspect `.env`, credentials, secrets, or production data; every model node receives exact scoped rules and fails validation on a missing/stale receipt.

### 2. Bounded macro planning and architecture grill

1. Build `compile_planning_workflow`:
   ```json
   {
     "session_id": "<from start_session>",
     "objective": "<complete rough goal>",
     "working_directory": "<absolute canonical worktree>",
     "inspection": "<exact inspect_workspace result>",
     "discovery_tasks": [],
     "context": {},
     "planning_budget_usd": null,
     "planning_node_timeout_seconds": 120,
     "planning_native_max_turns": 8,
     "planning_model_call_budget": 12
   }
   ```
   Omit custom `discovery_tasks` unless specific questions remain unanswered after `inspect_workspace` (for strong/frontier tasks the compiler auto-adds low-cost dependency-map + test-inventory discovery with strong fallbacks). Omit `routes` so the compiler balances corporate LiteLLM, MiniMax, DeepSeek, OpenRouter, Codex, and Claude fairly without paid planning spend unless approved.
2. Call `compile_planning_workflow`, then execute native `Workflow` immediately with its exact `scriptPath` (inline scripts are forbidden; tell the user `/workflows` displays progress). Do not emit a manual `PLANNING` checkpoint (registration transitions state).
3. On Wave 1, the graph drafts macro architecture (`ArchitectureContract`: boundaries, state owners, invariants, oracles, milestones), runs adversarial architecture grill without tactical noise, details only the next 1–2 tasks, and critiques tactics. Later waves reuse the locked contract automatically without re-grilling architecture unless calibration falsifies a named invariant.
4. At most 2 planning passes per wave:
   - `AWAITING_USER_DECISION` (Pass 1 only): ask the single consolidated user-authority question verbatim, feed the full answer into Pass 2 `context`, and recompile without manual repo reads. Pass 2 must adopt reversible technical assumptions and cannot ask again.
   - `PLAN_READY`: reconcile with `session_status` (moves to `CRITIQUING`), then call `prepare_plan(session_id)`—never manually transcribe RoutePlans in chat. Present the compact plan summary (architecture, assumptions, grill verdict, tasks, paths, ladders, checks, budget).
   - `BLOCKED`: report the exact blocker cleanly.

### 3. Registered execution and wave completion

1. Checkpoint `READY_FOR_APPROVAL`, call `compile_workflow`, checkpoint `EXECUTING`, and immediately launch native `Workflow` on the returned `scriptPath` (the Workflow card IS user confirmation).
2. Let the compiled graph drive all workers, deterministic targeted/affected checks, isolated flake reruns, low-cost log compression before strong diagnosis, tier escalation, independent verification, wave calibration, and the final complete regression gate (zero tolerance for failing/pre-existing tests).
3. After completion or interrupt, reconcile via `session_status`:
   - `WAVE_COMPLETE`: returns to `CONTRACT_LOCKED`; when the user says `"continue"`, compile the next wave automatically (`planning_mode=wave`). Safe to recommend `/compact` between waves.
   - `WAVE_REPLAN_REQUIRED`: recompile next wave from evidence without reopening macro architecture.
   - `ARCHITECTURE_AMENDMENT_REQUIRED`: run bounded amendment graph touching only contradicted invariant clauses.
   - `AWAITING_SCOPE_APPROVAL`: list exact extra paths and replan once approved.
   - `VERIFIED`: only after mandatory regression + final verifier pass cleanly.

## Examples

- **Should trigger — rough greenfield or cross-cutting goal**:
  `/ai-router:start-workflow Add end-to-end webhook signature verification and replay cache without breaking existing polling clients`
  Action: Runs `start_session` -> `inspect_workspace` -> auto-discovery + macro `ArchitectureContract` + adversarial grill -> Pass 1/2 planning -> approved execution wave.
- **Should trigger — multi-wave continuation after compact**:
  User after `/compact`: *"continue"* -> Controller calls `session_status`, restores locked contract and wave index via `recovery_directive`, and launches the next 1–2 task wave.
- **Should NOT trigger — already scoped single-task bugfix**:
  User has exact file, symbol, and regression check -> direct to `/ai-router:workflow <precise software task>` instead of rough-goal discovery.
- **Should NOT trigger — environment / spend check**:
  *"Check if corporate LiteLLM is reachable"* -> run `/ai-router:doctor fresh`.

## Limitations

- Cannot exceed 12 model calls per architecture graph (2 macro drafts max, 1 tactical repair, 2 visible attempts per node, 120s external timeout, 8 native turns) or ask user questions on Pass 2.
- Requires Claude Code/Desktop native `Workflow` support for `/workflows` graph visualization and hook verification.

## Troubleshooting

- **Auto mode blocks native `Workflow` mid-run**: Switch the active session out of Auto mode (`Shift+Tab`), then relaunch the exact `scriptPath`—no replanning or new router session needed.
- **Digest mismatch on `prepare_plan` or `compile_workflow`**: Call `session_status` first to reconcile the latest native `Workflow` artifact; never hand-edit or rephrase `RoutePlan` fields between MCP calls.
- **`controller.needs_recompile` is true after plugin update**: Call `compile_planning_workflow` / `compile_workflow` in the existing session as instructed by `recovery_directive` rather than discarding progress.
- **Unrelated repo dirty state from prior work**: Do not clean or stash user files; `inspect_workspace` records current diff as the baseline automatically.
