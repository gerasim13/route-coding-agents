---
name: route-coding-agents
description: Route software-development tasks across Claude, official Codex subscription access, corporate LiteLLM, MiniMax, DeepSeek, and OpenRouter using risk-gated adversarial grilling for complex plans, visible workers, independent verification, adaptive escalation, health checks, and usage accounting. Use when the user asks to delegate coding work, reduce token burn, orchestrate several coding agents, challenge a complex plan, verify a cheaper model, control API spend, or recover from a failed agent.
---

# Route coding agents

Use one supervisor to plan a graph of bounded workers and independent verifiers. Optimize verified completed work per unit of subscription/API capacity.

## Prefer the Claude plugin

When running in Claude Code/Desktop with the `ai-router` plugin installed,
invoke `/ai-router:start-workflow <rough software goal>`. It compiles one
registered visible Planning Workflow that locks a persistent macro
`ArchitectureContract`, then a separately registered Execution Workflow for
only the next one or two tasks. Later waves reuse the contract and skip macro
planning; concrete evidence against a named invariant triggers a bounded
amendment instead of speculative replanning. Each architecture planning graph
is bounded to twelve model calls, one macro repair when applicable, one
tactical repair, two visible provider attempts per node, 120 seconds per
external generation, and eight turns per native planning agent. A single
user-authority question may cause one
finalizing pass inside that wave. Technical uncertainty becomes explicit
reversible assumptions. Every model call, deterministic check-suite,
calibrator, diagnostician, verifier, repair, and replan is visible. Controller
hooks validate the router's own registered actions and persist campaign state across
`/compact`. Inspect all graphs through `/workflows`. Use
`/ai-router:workflow <precise software task>` only as the expert fast path.

Outside Claude, reproduce the same task graph with the harness's native subagents/tasks. Do not claim Claude's workflow UI in Codex, OpenCode, or Warp.

## Keep these invariants

- Use official subscription clients and documented provider APIs only.
- Never reuse browser cookies, OAuth tokens, or subscription credentials in another harness.
- Never rotate accounts to evade quotas or rate limits.
- Never invoke Antigravity from this router.
- Never send secrets, `.env` files, credentials, production data, or unrelated repository content to workers.
- Use the current session worktree. Do not create extra worktrees.
- Treat its existing changes as the workflow baseline. Never require or manufacture a globally clean worktree; compare only the approved scope against known pre-workflow evidence.
- Do not let workers commit, push, merge, rebase, reset, clean, stash, or publish.
- Require explicit approval and a dollar cap for premium routes.
- Make every generation a separate visible agent/task. Never hide retries inside a script or MCP call.
- In Claude, prefer registered Planning and Execution Workflow scripts. The
  plugin must never block ordinary Claude tools or unrelated native Workflows;
  work performed outside the graph is simply not router-verified.
- Treat every observed failure as active work. “Pre-existing” is provenance, not permission to ignore it.
- Require the complete mandatory regression suite to be green before success.
- Skip grill for routine plans; require completed adversarial grill with no open blockers for strong/frontier plans.
- Validate macro architecture before detailing tasks, and detail only the next one or two tasks.
- Bound an architecture planning graph to twelve model calls, two macro drafts,
  one tactical correction, one visible provider failover per node, 120 seconds
  per external attempt, and eight native-agent turns. A later wave uses a
  seven-call budget and reuses the locked architecture.
- Bound each wave's planning cycle to two complete graphs: initial plus one finalizing pass. Never perform manual controller discovery between them.
- Keep `BLOCKED` state inspectable, but never use it to lock the worktree.
  Continue natively when the user chooses, or retry through a replacement
  router session.
- Route discovery, dependency mapping, test inventory, log compression, and failure evidence through visible low-cost agents; the controller must not absorb that work.
- Give every automatic low-cost discovery node one provider-independent strong fallback. A weak or malformed discovery result must visibly escalate instead of stopping the workflow.
- Treat request capacity as a hard local routing constraint. Skip a healthy
  route when the assembled scoped prompt cannot fit, and do not count context
  overflow as a semantic model failure.
- Resolve applicable root and nested `AGENTS.md`, `CLAUDE.md`, `CONTEXT.md`, and
  explicit Markdown imports before planning. Send their exact scoped content
  to every model-backed node and reject a missing or mismatched
  `context_receipt`.
- Persist one architecture contract across the campaign. Reopen it only when
  calibration presents concrete evidence against a named invariant.

## Plan before routing

For each current-wave task, show:

- objective, artifact, allowed paths, and non-goals;
- dependencies and whether it can run concurrently;
- initial worker route and progressively stronger escalation routes;
- an independent verifier route for every worker level;
- deterministic acceptance checks;
- targeted, affected, and complete regression commands;
- strong-to-frontier diagnosis and independent test-intent routes;
- grill level, risk signals, adversarial roles, routes, rounds, and resolved blockers;
- approved fallbacks and API budget.

Choose the initial level by task complexity. Do not force every task through the cheapest model.

| Level | Routes | Use |
|---|---|---|
| Routine | MiniMax high-speed; corporate DeepSeek Flash; OpenRouter DeepSeek Flash; direct DeepSeek Flash; Codex Luna/low; Claude Haiku | Discovery, logs, test inventory, mechanical work |
| Strong | corporate MiniMax M3/Qwen/GLM; direct MiniMax M3/DeepSeek Pro; OpenRouter DeepSeek Pro; Codex Terra/medium; Claude Sonnet | Normal implementation, debugging, multi-file work |
| Frontier | Codex Sol/high; Claude Opus/high; Claude Best/high; OpenRouter DeepSeek frontier | Ambiguity, architecture, repeated failure; Best resolves to Fable when available and otherwise Opus |
| Specialist | Kimi K3 | Explicitly approved long-context use |

OpenRouter is a normal metered pool, not a decorative last resort. Route by
role and capability first, then prefer the least-used equally adequate route.
Keep provider-independent verifier pairs and use health-aware visible failover.

Treat model family and reasoning effort as separate choices. Use `claude-haiku`, `claude-sonnet`, and `claude-opus` for explicit native Claude tiers; use `claude-best` only at the hardest frontier step so Claude Code can select Fable when entitled and otherwise fall back to Opus. Use `codex-luna`, `codex-terra`, and `codex-sol` for explicit Codex tiers. The legacy aliases `codex` and `codex-high` remain compatible with Terra/medium and Sol/high respectively. Every task declares `routine`, `strong`, or `frontier`; its initial route must match that level, while both worker and verifier ladders must end at frontier capability.

Before final criticism, risk-classify the draft plan. Routine work with clear
paths, contracts, oracle, and rollback skips grill. Strong work gets at least
one separate strong-or-frontier assumption/architecture/failure-mode griller.
Frontier, architecture, public or persistence contract, migration,
concurrency, security, cross-system, destructive, or unclear-rollback work gets
at least two frontier grill agents from independent providers. Resolve
repository facts through discovery and ask at most one consolidated question
covering only decisions that require user authority. The one finalizing pass
resolves remaining technical choices with explicit assumptions or returns one
concrete blocker.

## Verify and escalate

After every worker generation:

1. Inspect the current diff and allowed scope.
2. Run targeted and affected commands through the deterministic check runner.
3. On any failure, run one isolated rerun, route raw logs through a visible low-cost evidence summarizer, and send the compact redacted packet to a strong read-only diagnostician.
4. Use an independent verifier at least as capable as the worker.
5. If an existing test changed, require a separate independent test-intent verifier.
6. Give failed work to the next evidence-appropriate stronger model. Never return a confirmed failure to the same weak model.
7. If the frontier worker fails, run a separate frontier replanner, then a new frontier worker with a materially different approach.
8. Continue while new evidence or approaches exist. Pause only for a real external blocker, a required user decision, unavailable providers, new scope, or premium authorization.
9. After verification passes, reset escalation for the next task and route it independently.

At the final gate, run the complete mandatory regression suite before the
verifier ladder. Flaky, timeout, crash, infrastructure, stale, and pre-existing
failures are all non-green. All-review plans remain read-only and return a
blocker instead of repairing. Build repairs may touch only paths already
approved for build tasks; otherwise request a scope amendment and a new
workflow card.

After every completed dependency wave, calibrate actual evidence against the
persistent macro architecture. Continue with a fresh one-or-two-task wave in
the same session; do not run the campaign final gate while future milestones
remain. Reopen architecture only for a proven named-invariant contradiction,
and amend only the affected clauses. Do not expand distant milestones into
speculative file-by-file plans.

## Use the bundled runner outside native workflows

Run `scripts/router-doctor` once after configuration changes. Add `--network` after VPN changes. Normal route checks are non-generating and cached for 120 seconds.

Examples:

```bash
scripts/router-run --profile build --model minimax --dir "$PWD" --worktree-confirmed --prompt "..."
scripts/router-run --profile verify --model codex-terra --dir "$PWD" --prompt "..."
```

Use `--json` when structured usage must be collected. See `references/routing-policy.md` for the detailed matrix.
