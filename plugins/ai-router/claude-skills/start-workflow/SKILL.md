---
name: start-workflow
description: Turn a rough software goal into one durable campaign of visible Planning and Execution Workflow waves with a persistent architecture contract, routed agents, verification, escalation, and compact-safe recovery. Use only when the user explicitly invokes /ai-router:start-workflow.
argument-hint: "<rough software goal>"
disable-model-invocation: true
---

# Start a visible AI Router workflow

Treat `$ARGUMENTS` as the rough goal in the current worktree. Never create
another worktree. The main conversation is a controller, not a worker.

For router-verified work, run model generations inside a registered native
Workflow graph. Plugin hooks validate only the router's own registered
Workflow and delegate contracts. They never intercept direct `Agent`, `Task`,
model MCP, `codex exec`, inline `Workflow`, `Bash`, `Edit`, or `Write` calls.
If the user chooses native work, continue without claiming router verification.

## Load and recover the controller

Load these `ai-router` MCP tools:

- `start_session`, `session_status`, `checkpoint_session`;
- `inspect_workspace`, `route_catalog`, `health`;
- `compile_planning_workflow`, `prepare_plan`, `compile_workflow`;
- `usage`.

Call `start_session` immediately with the complete rough goal and absolute
current working directory. Then call `session_status`.

When a session resumes after `/compact`, restart, or an interrupted turn, obey
`recovery_directive`. Do not reconstruct the protocol from conversation
memory. A normal continuation needs no additional command: the user may say
“continue,” and the controller resumes the registered next action. If
`controller.needs_recompile` is true, replace the old registered graph in the
same session exactly as directed. Never require a new user command or a new
conversation merely because the plugin protocol changed.

If an unfinished session has a materially different objective, ask whether to
resume it. If declined, checkpoint the old session `BLOCKED`, start the new
objective, and continue.

## Inspect without generation

Call `inspect_workspace` before compiling planning. It is the lightweight,
non-generating pass for:

- canonical worktree, branch, HEAD, fingerprint, and current changes;
- repository markers and language shape;
- candidate targeted, affected, and regression commands.
- a bounded repository map and digest-only manifest for the exact applicable
  root and nested `AGENTS.md`, `CLAUDE.md`, `CONTEXT.md`, plus explicit
  Markdown rule imports. Their full contents remain in a private MCP artifact.

Do not read `.env`, credentials, secrets, production data, or unrelated files.
Any observed failure is active work. “Pre-existing” records provenance only.
Pass the complete inspection result unchanged. Every model-backed planning and
execution node receives the exact applicable rules and must return the expected
`context_receipt`; a missing, stale, or mismatched receipt invalidates that
node. Verifiers check repository-rule compliance as well as executable results.

## Compile one visible Planning Workflow

Create a compact planning request:

```json
{
  "session_id": "session id from start_session",
  "objective": "complete rough goal",
  "working_directory": "/absolute/canonical/worktree",
  "inspection": {
    "working_directory": "/absolute/canonical/worktree",
    "worktree": "/absolute/canonical/worktree",
    "git_common_directory": "/absolute/canonical/worktree/.git",
    "branch": "current branch",
    "head": "current HEAD",
    "workspace_fingerprint": "returned fingerprint",
    "changed_files": [],
    "changed_file_count": 0,
    "tracked_file_count": 0,
    "repository_markers": [],
    "extension_counts": [],
    "candidate_checks": [],
    "inspection_is_non_generating": true
  },
  "discovery_tasks": [
    {
      "id": "bounded-read-only-question",
      "objective": "one repository question local inspection could not answer"
    }
  ],
  "context": {},
  "planning_budget_usd": null,
  "planning_node_timeout_seconds": 120,
  "planning_native_max_turns": 8,
  "planning_model_call_budget": 12
}
```

Pass the complete `inspect_workspace` result as `inspection` verbatim. Never
nest it under `exact`, `result`, `data`, or another wrapper.

Keep deterministic search out of discovery tasks. Omit discovery tasks when
you do not have a specific scoped question: for strong/frontier work the
compiler then creates low-cost dependency-map and test-inventory nodes
automatically. Every automatic node gets one fair-share low-cost primary and
one provider-independent strong fallback, so a weak or malformed result
escalates instead of blocking planning. Otherwise create as many independent
bounded tasks as the actual unknowns require, include `allowed_paths` when a
nested rule scope applies, and normally omit `routes`: the compiler spreads
independent routine evidence work across corporate LiteLLM, MiniMax,
OpenRouter, direct DeepSeek, and Codex Luna using recent routed usage. Specify
`routes` only when the task needs a known capability or custom provider pair.

On the first campaign wave, the compiler creates one graph containing:

1. parallel bounded discovery;
2. a macro architecture draft with no file-level task choreography;
3. an independent architecture grill that cannot see tactical detail;
4. a near-wave plan for only the next one or two executable tasks;
5. an independent tactical critic.

The architecture stage produces a persistent `ArchitectureContract` containing
system boundaries, state owners, dependency direction, lifecycles, data flow,
named invariants, falsification oracles, non-goals, and milestones. The grill
looks only for fundamental blockers that would make the architecture
impossible; it does not pre-plan distant implementation. Once locked, the same
contract survives compaction and every later wave.

Later planning waves reuse the locked contract and skip macro drafting and
architecture grill. They perform only bounded discovery needed by current
evidence, detail the next one or two tasks, and run one independent tactical
critic. An architecture amendment is allowed only after calibration reports
concrete repository evidence against one named invariant; the amendment graph
changes only the contradicted clauses and preserves the rest.

Every planning graph is resume-deterministic: it uses no wall clock, permits at
most two macro drafts on initial architecture or amendment (initial plus one
repair), at most one tactical correction, at most two visible provider
attempts per node, a 120-second timeout for each external generation, eight
turns for each native Claude planning agent, and twelve total model calls for
an architecture graph. An architecture-fatal finding stops before tactical
planning. Compiler, capacity, budget, or external blockers end that graph
without provoking another planning loop or blocking ordinary Claude tools.

A zero-token local preclassifier selects the starting risk tier. Routine work
uses low-cost external/native routes; strong work deliberately assigns macro
drafting, grill, tactical planning, and criticism to independent corporate
LiteLLM, MiniMax, direct DeepSeek, and OpenRouter roles; frontier work uses
Claude Best (Fable when available, otherwise Opus), Codex Sol, and an
independent OpenRouter frontier critic. Provider failure launches a separately
visible failover node, never a hidden retry. Recent role and route usage
breaks ties between equally suitable low-cost routes.

The planner returns only semantic architecture, bounded tasks, scope, checks,
and complexity. The workflow compiler—not the planning model—injects provider
aliases, Claude/Codex model tiers, effort, independent verifier ladders,
diagnosis routes, and frontier fallbacks into strict RoutePlan v4.

Call `compile_planning_workflow`, then immediately launch native `Workflow`
with its exact `scriptPath`. Never send an inline script. Tell the user the
graph is visible through `/workflows`; do not replace it with serial status
messages. Registration already moves the controller to `PLANNING`; never issue
a redundant `PLANNING` checkpoint.

## Handle the planning result

The controller permits at most two complete Planning Workflow passes within
each wave: the initial pass and, only when user authority is genuinely
required, one finalizing pass. This bound resets for the next execution wave;
it never triggers another macro architecture grill unless a named invariant
has been falsified. Technical uncertainty, architecture choices, repository
facts, test strategy, implementation shape, and critic findings are not user
blockers; routed agents resolve them and record explicit assumptions.

The Planning Workflow returns one of:

- `PLAN_READY`: use its exact `route_plan`;
- `AWAITING_USER_DECISION`: possible only on the first pass. Ask the one
  consolidated returned user-authority question, place the complete answer in
  the next request `context`, and compile the final registered Planning
  Workflow. Do no manual discovery or analysis between the two graphs. The
  final pass must choose safe reversible technical assumptions and cannot ask
  again;
- `BLOCKED`: report the exact external/evidence blocker.

After the native workflow notification, call `session_status` before acting on
the result. This reconciles the exact registered run and automatically moves a
`PLAN_READY` session to `CRITIQUING`; never synthesize launch metadata or skip
that reconciliation.

Do not rewrite, quote, or retranscribe a returned RoutePlan in the main
conversation. Call `prepare_plan` with only `session_id`; MCP loads the exact
registered workflow result from its native run record and verifies its digest.

Present the prepared compact summary: architecture envelope, assumptions,
grill evidence, task dependencies, allowed paths, worker/verifier/diagnosis
ladders with model and effort, targeted/affected/regression checks, planning
usage, known API cost, premium routes, and budget.

## Compile and launch execution

Checkpoint `READY_FOR_APPROVAL`, call `compile_workflow`, then checkpoint
`EXECUTING`. Both transitions are rejected unless the registered planning
result, prepared plan, execution script path, and SHA-256 digest match.

Immediately launch native `Workflow` with the returned exact `scriptPath`.
The native Workflow approval card is the normal implementation confirmation;
do not ask for a duplicate textual confirmation.

The compiled graph owns:

- every implementation, diagnosis, repair, and verification generation;
- deterministic targeted and affected checks after work;
- one isolated rerun before strong diagnosis of a failure;
- one visible low-cost evidence agent that compresses failed test logs before
  every strong diagnosis;
- escalation to a stronger route instead of stopping after a weak failure;
- independent verification of every worker and existing-test change;
- calibration at dependency boundaries;
- the mandatory complete regression suite and final verifier ladder only when
  the current wave genuinely completes the campaign.

Never poll by starting another agent or execute fallback work in the main
conversation. `/workflows` is the live graph and drill-down UI.

## Finish, amend, or recover

Call `session_status` after the workflow notification or on the next user
prompt. It reconciles the registered native run:

- `WAVE_COMPLETE`: the controller persists calibration evidence, increments the
  wave, returns to `CONTRACT_LOCKED`, and releases the prior graph. On ordinary
  “continue,” compile the next registered Planning Workflow in the same
  session. The server injects `planning_mode=wave`, the locked contract, and the
  next wave index automatically; do not ask for a special continuation command;
- `WAVE_REPLAN_REQUIRED`: compile the next bounded wave from the new evidence
  in the same session without reopening macro architecture;
- `ARCHITECTURE_AMENDMENT_REQUIRED`: compile one registered amendment planning
  graph. Change only clauses contradicted by the named invariant and evidence,
  then lock the new contract version before continuing;
- `VERIFIED`: only after every mandatory regression and final verifier passes;
- `AWAITING_SCOPE_APPROVAL`: show exact required new paths, then replan through
  another registered Planning Workflow after approval;
- `BLOCKED`: only for a real external blocker, unavailable user authority, or
  exhausted independent frontier approaches. The state remains inspectable but
  never locks the worktree. Continue natively when the user chooses, or start a
  replacement AI Router session to retry or change the objective;
- failed/cancelled workflow engine run: recompile or resume a registered graph
  to preserve router verification. If the user chooses native execution,
  continue without claiming that work as router-verified.

If the conversation context becomes large after architecture or any wave,
briefly tell the user it is safe to run `/compact`. After compact, ordinary
“continue” plus `session_status` restores the campaign, locked contract, wave
index, calibration evidence, and exact next registered action. Never require a
new conversation merely to cross a phase boundary. There is no successful
state with a known failure.
