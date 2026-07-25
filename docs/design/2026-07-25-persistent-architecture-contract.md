# Persistent Architecture Contract and Rolling Execution Waves

Date: 2026-07-25

Status: accepted design

This design supersedes the per-invocation planning lifecycle described in
`2026-07-24-bounded-planning-and-model-routing.md`. The routing and visible-agent
principles remain valid, but a new workflow must not reconstruct and re-grill
the full architecture for every execution wave.

## Problem

The current plugin says that it separates macro architecture from tactical
planning, but its runtime still compiles the same complete planning graph for
every new objective:

1. discovery;
2. macro architecture draft;
3. macro architecture grill;
4. near-wave plan;
5. tactical criticism.

The architecture prompt asks one model to settle boundaries, ownership, data
flow, lifecycles, public and persistence contracts, concurrency, dependency
direction, migration, rollback, feasibility, fatal risks, and milestones in
every planning cycle. This encourages exhaustive analysis even when a campaign
already has an approved architecture. It also makes ordinary implementation
uncertainty look like an architecture question.

The current workspace inspection records only the paths of `AGENTS.md` and
`CLAUDE.md`. Worker, verifier, diagnostician, and planning prompts do not receive
their contents or prove that the applicable hierarchy was read. Repository
compliance is therefore accidental.

The result is high token consumption, repeated planning, insufficient agent
context, and a workflow that can block useful implementation without first
finding a genuine architectural contradiction.

## Desired user experience

The user has one entry point. A rough goal either starts a new campaign or
resumes the campaign bound to the current worktree. The plugin chooses the
internal mode:

- `ARCHITECTURE`: establish and grill a new architecture contract;
- `WAVE`: select, execute, verify, and calibrate the nearest dependency wave;
- `AMENDMENT`: change only architecture clauses contradicted by new evidence.

After `/compact`, restart, or a normal “continue” message, the plugin restores
the campaign state. It does not require another command and does not re-run the
architecture stage merely because the conversation changed.

Every generation remains a visible workflow agent. The main conversation
controls transitions and user authority; it does not absorb discovery, log
analysis, diagnosis, implementation, or verification.

## Persistent artifacts

### ArchitectureContract

The contract is the durable macro-level truth for one campaign:

- original goal, approved scope, and explicit non-goals;
- system boundaries and dependency direction;
- state and lifecycle owners;
- relevant data flows;
- public, persistence, concurrency, and migration contracts when material;
- named invariants;
- architecture oracles and falsification evidence;
- resolved blockers and decisions;
- unresolved external decisions;
- high-level milestones without file-level choreography;
- version, repository baseline, and content digest.

The contract contains only dimensions material to the goal. It is not an
exhaustive architecture questionnaire.

### CampaignState

Campaign state binds the worktree and objective to:

- the active `ArchitectureContract` digest;
- the current mode and workflow run;
- the active or most recently completed wave;
- deterministic check evidence;
- calibration outcome;
- provider usage and cost;
- compact/restart recovery information.

### WavePlan

A wave contains one nearest executable task. A second task is allowed only when
it is independent or immediately dependent and useful in the same graph.

Each task records:

- objective and expected artifact;
- allowed paths and non-goals;
- affected architecture invariants;
- deterministic acceptance oracle;
- targeted and affected checks;
- route and escalation ladder;
- abort, scope-amendment, and recalibration conditions.

Distant work remains contract-level milestones. It has no planned signatures,
file lists, fixtures, commands, or detailed sequencing.

### CalibrationReport

Calibration compares actual diff and test evidence with named contract
invariants. It returns exactly one typed result:

- `CONTINUE`;
- `IMPLEMENTATION_BUG`;
- `TASK_ADJUSTMENT`;
- `SCOPE_AMENDMENT`;
- `ARCHITECTURE_CONTRADICTION`;
- `EXTERNAL_BLOCKER`.

Only `ARCHITECTURE_CONTRADICTION` can enter amendment mode, and it must name the
contradicted invariant and concrete evidence.

### RepositoryContextContract

Every routed agent receives an immutable context manifest for its exact role
and scope:

- applicable root and nested `AGENTS.md` files;
- applicable `CLAUDE.md` files and explicit imports;
- nearest relevant `CONTEXT.md` files;
- workflow documents explicitly referenced by repository rules;
- applicable architecture clauses;
- task-specific evidence;
- canonical worktree, branch, and baseline;
- allowed paths and checks;
- path, precedence, scope, and digest for every rule source.

Rules are resolved per allowed path. Instructions from unrelated subtrees are
not merged into one ambiguous prompt.

## State machine

```text
NEW
  -> ARCHITECTURE_DISCOVERY
  -> ARCHITECTURE_GRILL
  -> CONTRACT_LOCKED
  -> WAVE_PLAN
  -> EXECUTE
  -> VERIFY
  -> CALIBRATE
       |-> CONTINUE -----------------------> WAVE_PLAN
       |-> IMPLEMENTATION_BUG -------------> EXECUTE/REPAIR
       |-> TASK_ADJUSTMENT ----------------> WAVE_PLAN
       |-> SCOPE_AMENDMENT ----------------> USER_AUTHORITY
       |-> ARCHITECTURE_CONTRADICTION -----> AMENDMENT_GRILL
       `-> EXTERNAL_BLOCKER ---------------> BLOCKED

AMENDMENT_GRILL
  -> CONTRACT_LOCKED
```

A compact or restart restores the exact state. It is not a transition to
`NEW`.

## Architecture workflow

The architecture workflow exists only when there is no compatible locked
contract or when calibration proves a contradiction.

1. Deterministic inspection finds the canonical worktree and rule hierarchy.
2. Low-cost visible agents collect only evidence relevant to possible macro
   blockers.
3. A frontier architect produces the smallest sufficient contract.
4. Independent frontier grillers try to falsify boundaries, ownership,
   lifecycle, dependency direction, compatibility, feasibility, and other
   material invariants.
5. An arbiter classifies each finding:
   - `PASS`;
   - `REPAIRABLE`;
   - `FATAL`;
   - `EXTERNAL`.
6. A repairable finding reopens only the affected clauses.

A new grill round requires new evidence or a concrete contract change.
Rephrasing an existing finding cannot create another round.

Repository uncertainty is routed to bounded discovery. If a claim requires an
experiment, the workflow creates an architecture probe whose artifact is
evidence. A probe is not production implementation and cannot silently widen
the design.

Architecture grillers do not receive a `WavePlan`, distant task details, or
implementation commands.

## Rolling execution workflow

Once the contract is locked:

1. A planner selects the nearest unresolved dependency boundary.
2. A context resolver creates each role's `RepositoryContextContract`.
3. `CONTEXT_READY` validates rules, digests, scope, and baseline.
4. A suitably priced worker implements the bounded task.
5. Deterministic targeted and affected checks run.
6. Non-green output is summarized by a low-cost visible agent.
7. A strong diagnostician receives the bounded evidence packet.
8. A repair worker uses a progressively stronger route when needed.
9. An independent verifier checks diff, evidence, architecture invariants, and
   repository-rule compliance.
10. A calibrator returns one typed outcome.

A retry must contain new evidence or a materially different approach. A weak
failure escalates. Repeating the same generation with the same evidence is
invalid.

Every observed failure remains active work. “Pre-existing” is provenance, not
permission to ignore a failure. An out-of-scope failure requires a scope
amendment; it cannot be reported as successful completion.

## Repository context enforcement

The resolver follows repository instruction precedence from root to the
target subtree and resolves explicit instruction imports with cycle and
boundary checks.

Native agents read exact files from the worktree. Delegated models without
filesystem tools receive the exact applicable content from the MCP adapter.
Mandatory repository rules are never replaced by a model-written summary.
Identical content may be deduplicated by digest, and provider prompt caching
may be used when supported.

Every generation returns a `context_receipt` containing the manifest digest
and applied rule digests. The compiler rejects a result when:

- a mandatory rule source was unavailable;
- a digest became stale;
- the task touched a path outside the resolved rule scope;
- scope expansion introduced an unresolved instruction chain;
- the receipt is absent or mismatched.

A repair or verifier receives a freshly validated context manifest. It never
relies on another agent's prose summary of repository rules.

## Routing

Routing is role- and evidence-based:

- deterministic tools: worktree identity and checks;
- low-cost models: discovery, test inventory, log compression, mechanical
  evidence;
- strong models: normal implementation and root-cause diagnosis;
- frontier models: architecture, adversarial grill, genuine ambiguity, and
  repeated failure;
- independent providers: verification and architecture falsification.

After a successful wave, escalation resets. The next routine task may start on
an inexpensive route.

## Failure behavior

The workflow fails closed before generation when repository context cannot be
resolved. Provider or transport failure causes visible same-role failover; it
does not reopen architecture.

A changed repository-rule digest refreshes task context. It does not reopen
architecture unless the changed rule contradicts a named invariant.

If exact mandatory context exceeds a provider's window, the router selects a
sufficient model or reports a context-capability blocker. It does not silently
truncate the rules.

## Validation and rollout

Tests must prove:

1. a locked contract survives compact and restart without another macro grill;
2. one wave contains no more than the nearest one or two tasks;
