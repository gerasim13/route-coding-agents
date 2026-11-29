---
name: workflow
description: Expert fast-path pre-flight card for already well-scoped single tasks in AI Router. Use only for /ai-router:workflow.
argument-hint: "<precise software task>"
disable-model-invocation: true
metadata:
  author: gerasim13
  version: "1.0.0"
  tags:
    - fast-path
    - pre-flight
    - dispatch
---

# AI Router Expert Fast Path

Quick dispatch card for callers who have already narrowed `$ARGUMENTS` down to concrete file paths, symbol names, and deterministic checks—skipping rough-goal discovery while keeping critic and verifier safety intact.

## Purpose

Use `/ai-router:workflow` ONLY when scope, edit locations, and pass/fail test commands are unambiguous upfront.

Choose `/ai-router:start-workflow` instead whenever requirements are exploratory, architecture contracts are open, or multi-wave milestone planning is required. Both commands share the same session controller state machine—see `/ai-router:start-workflow` for full recovery and multi-wave rules.

## Prerequisites

- Non-Auto mode active in Claude Code/Desktop (`Shift+Tab` if currently in Auto mode).
- Unambiguous `$ARGUMENTS` naming concrete target files/symbols and exact verification commands (never point workers to `.env` or secret files).
- `ai-router` MCP tools loaded (`ToolSearch`: `start_session`, `session_status`, `inspect_workspace`, `compile_planning_workflow`, `prepare_plan`, `checkpoint_session`, `compile_workflow`).

## Instructions

### Fast-path readiness check

| Criterion | Fast path (`/ai-router:workflow`) | Escalate to `/ai-router:start-workflow` |
|---|---|---|
| Target files known | Exact file paths or symbols supplied | Subsystem boundaries unclear |
| Test oracle known | Exact failing test or command supplied | Test strategy undecided |
| Discovery scope | Empty (`discovery_tasks: []`) | Cross-module dependency exploration |
| Expected wave count | Single bounded execution wave | Multi-wave architecture campaign |

### Dispatch sequence

1. Call `start_session(goal=$ARGUMENTS, working_directory=$PWD)` and confirm status with `session_status`. If `recovery_directive` requests continuation or recompilation, follow it directly without resetting state.
2. Call `inspect_workspace` to capture git dirty baseline and scoped rule checksums (`RepositoryContextContract`), then pass that exact JSON object as `inspection`.
3. Call `compile_planning_workflow` with `discovery_tasks: []`, `planning_budget_usd: null` (unless paid planning was explicitly approved), and default unset `routes` so the tactical compiler prepares a single-wave RoutePlan; execute `Workflow` with the returned `scriptPath`.
4. Confirm `PLAN_READY` via `session_status`, fetch the validated summary using `prepare_plan(session_id)`, checkpoint `READY_FOR_APPROVAL`, compile execution via `compile_workflow`, checkpoint `EXECUTING`, and invoke native `Workflow` on the returned `scriptPath`.
5. Never intercept or re-run failing builds manually in main chat; let the execution graph compress logs, escalate tiers, verify independently, and set the final `VERIFIED` state.

## Examples

- **Should trigger — exact bugfix with oracle**:
  `/ai-router:workflow Fix off-by-one frame offset in crates/audio/src/ring.rs:84 and pass cargo test -p audio`
  -> Skips rough discovery (`discovery_tasks: []`), verifies tactical plan, runs bounded worker + independent verifier.

- **Should trigger — single endpoint + targeted test**:
  `/ai-router:workflow Add /readyz handler in api/health.py returning db status and pass pytest tests/test_health.py`
  -> Dispatches fast tactical wave cleanly with minimal planning latency.

- **Should NOT trigger — greenfield or vague redesign**:
  `/ai-router:workflow Redesign authentication to support multi-tenant SSO`
  -> Architecture boundaries are open; invoke `/ai-router:start-workflow` instead.

- **Should NOT trigger — router diagnostics or spend**:
  *"Why did minimax time out?"* -> `/ai-router:doctor fresh` or `/ai-router:usage`.

## Limitations

- Passing `discovery_tasks: []` does not bypass tactical grilling, `context_receipt` rules, independent verification, or full mandatory regression tests.
- If tactical analysis uncovers cross-module coupling or missing contracts, the compiler pauses for `AWAITING_SCOPE_APPROVAL` or switches to `/ai-router:start-workflow` semantics.

## Troubleshooting

- **Fast path stops with `AWAITING_SCOPE_APPROVAL`**: Approve the wider allowed paths reported by the planner or restart under `/ai-router:start-workflow` for multi-wave discovery.
- **`Auto mode` stalls visible subagent delegation**: Toggle out of Auto mode (`Shift+Tab`) and re-run the exact generated `scriptPath`.
- **`prepare_plan` reports hash mismatch**: Run `session_status` after the planning `Workflow` completes so the latest artifact is indexed before retrying `prepare_plan`.
