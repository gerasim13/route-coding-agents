---
name: workflow
description: Execute a precise software task as a durable campaign of short registered Planning and Execution Workflow waves with routed models, a persistent architecture contract, verification, escalation, and compact-safe enforcement. Use only when the user explicitly invokes /ai-router:workflow.
argument-hint: "<precise software task>"
disable-model-invocation: true
---

# Run the precise workflow fast path

Treat `$ARGUMENTS` as a precise task in the current worktree. This is the expert
fast path for users who already supplied bounded scope and acceptance intent.
It skips speculative routed discovery, not registered planning or independent
criticism.

The main conversation is a controller for router-verified work. Plugin hooks
validate only the router's own registered Workflow and delegate contracts and
never intercept ordinary Claude tools or unrelated native Workflows. If the
user chooses native work, continue without claiming router verification.

## Start and inspect

Load:

- `start_session`, `session_status`, `checkpoint_session`;
- `inspect_workspace`, `route_catalog`, `health`;
- `compile_planning_workflow`, `prepare_plan`, `compile_workflow`;
- `usage`.

Call `start_session` immediately with the complete task and absolute current
working directory. Follow `recovery_directive` when resuming. Call
`inspect_workspace`. If `controller.needs_recompile` is true, replace the
stale registered graph in the same session; do not ask the user to start over.
Use the exact `RepositoryContextContract` in the inspection result. Every
model-backed node must receive its applicable root and nested repository rules,
return the expected `context_receipt`, and be rejected on a missing or
mismatched receipt.

## Launch the registered planning graph

Call `compile_planning_workflow` with:

- the session id, exact task, canonical worktree, and inspection result;
- `discovery_tasks=[]` unless a specific scoped repository question is already
  known. Strong/frontier planning automatically creates low-cost dependency
  and test-inventory discovery when the list is empty; every automatic node
  has one provider-independent strong fallback;
- omit `routes` so the compiler selects independent corporate LiteLLM,
  MiniMax, direct DeepSeek, OpenRouter, Codex, and Claude roles from the
  locally classified tier, escalating visibly when evidence requires it;
- use the default 120-second timeout and twelve-call architecture-graph budget;
- no paid planning budget unless already approved.

Pass the complete `inspect_workspace` result directly as `inspection`; never
nest it under `exact`, `result`, `data`, or another wrapper.

Launch native `Workflow` with the exact returned `scriptPath`. Inline scripts
are forbidden. The graph first validates a macro architecture without tactical
task detail, then details only the next one or two tasks and independently
criticizes them. It is bounded to an initial macro draft plus one repair and
one tactical correction. The workflow deterministically injects
provider/model/effort and escalation ladders into strict RoutePlan v4.

The first graph locks one persistent `ArchitectureContract`. After each
successful execution wave, later planning graphs reuse it and skip macro
drafting and architecture grill. Reopen it only when calibration supplies
concrete evidence that falsifies one named invariant; amend only the affected
clauses.

The controller permits at most two complete planning graphs per cycle. If the
first returns `AWAITING_USER_DECISION`, ask its one consolidated user-authority
question and compile the final registered planning graph with the complete
answer in `context`. Do no manual repository discovery or architecture work
between graphs. Technical questions must become safe reversible assumptions;
the final pass cannot ask again. If it returns `PLAN_READY`, call
`session_status`, then call `prepare_plan` with only `session_id`; MCP loads the
exact registered RoutePlan and rejects any digest mismatch without
retranscribing the plan through the conversation.

## Launch the registered execution graph

Show the prepared plan summary, checkpoint `READY_FOR_APPROVAL`, call
`compile_workflow`, checkpoint `EXECUTING`, and immediately call native
`Workflow` with the exact returned `scriptPath`. The Workflow approval card is
the normal execution confirmation.

The compiled graph owns all workers, checks, low-cost log summarizers,
diagnosticians, repairs, verifiers, escalation, calibration, and the final
complete regression gate when the campaign is complete. Every generation and
provider failover is a visible node. Never duplicate execution, log reading,
discovery, or fallback in the main conversation.

After notification or compact/resume, call `session_status`. `WAVE_COMPLETE`
returns the same session to `CONTRACT_LOCKED`; ordinary “continue” compiles the
next one-or-two-task planning wave automatically. `WAVE_REPLAN_REQUIRED`
replans the immediate wave from evidence. `ARCHITECTURE_AMENDMENT_REQUIRED`
permits one bounded contract amendment. Continue through registered workflow
scripts when router verification is required. `BLOCKED` remains inspectable
but never locks the worktree; continue natively when the user chooses, or
retry with a replacement AI Router session.
