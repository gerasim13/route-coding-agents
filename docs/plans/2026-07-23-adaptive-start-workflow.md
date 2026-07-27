# Adaptive AI Router Start Workflow

Status: Accepted design, amended after live workflow failure and controller lockout
Date: 2026-07-23

## Registered-action validation amendment

A live run proved that prompt instructions alone do not guarantee the accepted
workflow. The controller launched several small inline planning workflows,
never called `prepare_plan` or `compile_workflow`, lost its skill attribution
after compaction, and then implemented through direct `Bash`, `Write`, `Edit`,
and background `codex exec` calls.

The accepted design therefore validates the router's own registered actions:

- planning runs as one registered native Planning Workflow graph per
  interaction boundary;
- implementation runs only as a registered compiled Execution Workflow graph;
- `READY_FOR_APPROVAL` requires a completed registered planning workflow whose
  RoutePlan digest matches the prepared plan;
- `EXECUTING` requires a registered compiled execution script and digest;
- plugin hooks validate only a matching registered Workflow script and the
  router's own delegate contract;
- ordinary Claude tools, direct Codex use, and unrelated native Workflows are
  never intercepted. Work outside the graph is not router-verified;
- compact and resume hooks restore the durable controller state and exact next
  action from MCP state rather than relying on the compacted conversation.

The previous fail-closed hook intercepted `Edit`, `Write`, `Bash`, `Agent`, and
unrelated native Workflows. A live session became unable to add even a first
test after the user explicitly chose native execution. That lockout behavior is
rejected: router failure may stop router verification, but must never stop
ordinary development work.

## Context

AI Router currently accepts a sufficiently precise task through
`/ai-router:workflow`, performs limited inspection in the main Claude session,
builds an execution plan, and launches a visible native Dynamic Workflow.
It does not yet provide a routed, interactive path from a rough goal through
discovery, planning, plan criticism, implementation, test-driven repair, and
acceptance.

The accepted design adds a single adaptive entry point while preserving the
existing workflow command as an expert fast path.

## Understanding summary

- The user starts with one rough software-development goal.
- The controller first performs lightweight local inspection without routed
  model calls, then compiles one registered visible Planning Workflow.
- Clear tasks omit discovery nodes; ambiguous tasks add bounded, visible,
  read-only discovery nodes to the same planning graph.
- Strong and frontier drafts pass a risk-gated adversarial grill; routine work
  does not pay this token cost.
- A zero-token local classifier starts planning at routine, strong, or frontier
  capability. The planner visibly escalates when repository evidence reveals
  higher risk, and an independent critic is at least as capable as the final
  risk tier.
- Only decisions that materially affect product behavior, architecture,
  security, cost, risk, or scope interrupt the user.
- Implementation starts in a separately registered Execution Workflow after
  one native Workflow approval card.
- Test execution is deterministic and separated from model reasoning.
- The repository follows zero tolerance for test failures: no error is ignored
  because it is pre-existing or unrelated.

## Goals

1. Provide one adaptive entry point for rough and precise tasks.
2. Spend model tokens on semantic work rather than deterministic inspection,
   command execution, or log transport.
3. Make planning, model choice, effort, verification, testing, repair, and
   escalation inspectable.
4. Preserve one current worktree per session and allow many internal agents.
5. Continue through model failures while new evidence or approaches exist.
6. Require a completely green mandatory regression suite for `VERIFIED`.
7. Persist compact state so interrupted work can continue without repeating
   successful discovery or checks.
8. Challenge assumptions, architecture, failure modes, tests, scope, and
   rollback before complex work reaches final plan criticism.

## Non-goals

- No per-project privacy classifications or provider policy files.
- No automatic account rotation, quota evasion, or credential reuse.
- No hidden model generations or retries.
- No artificial fixed cap on the number of useful agents.
- No automatic scope expansion outside an approved plan.
- No claim that Claude or Codex remaining subscription quota is observable.
- No additional worktree creation by the router.

## User interface

### Adaptive entry

```text
/ai-router:start-workflow <rough or precise software goal>
```

The command owns the lifecycle but does not perform semantic work itself. It
inspects locally, compiles a registered Planning Workflow, asks any material
question returned by that graph, verifies the returned RoutePlan digest, and
then compiles the registered Execution Workflow.

Typical progress:

```text
Inspecting locally…
Discovery required: yes
Planning Workflow launched: 3 discovery agents…
Waiting for one product decision…
Planning with Claude Best inside the graph…
Grilling architecture and the immediate wave inside the graph…
Critiquing with Codex Sol inside the graph…
Plan ready.
```

### Existing commands

```text
/ai-router:workflow <precise software task>
```

Explicit expert fast path that skips adaptive discovery.

```text
/ai-router:doctor fresh
/ai-router:usage
```

Provider readiness and routed usage remain separate commands.

### Approval

The final plan is shown immediately before one native Workflow approval card.
That card is the only normal implementation confirmation. If execution later
discovers a required change outside the approved scope, a new card approves
only the additional scope.

## Lifecycle

```mermaid
flowchart TD
    A["Rough goal"] --> B["Local inspection without routed models"]
    B --> W["Compile registered Planning Workflow"]
    W --> C{"Enough evidence?"}
    C -- "No" --> D["Visible read-only discovery nodes"]
    D --> E{"Material user decision?"}
    E -- "Yes" --> F["Ask one focused question"]
    F --> D
    E -- "No" --> G["Adaptive-tier planner"]
    C -- "Yes" --> G
    G --> H{"Risk-gated grill level"}
    H -- "Routine" --> K["Independent tier-appropriate critic"]
    H -- "Strong" --> I["One adversarial griller"]
    H -- "Frontier/high risk" --> J["Two or more independent frontier grillers"]
    I --> R{"Blocking findings or material question?"}
    J --> R
    R -- "Repository evidence" --> D
    R -- "User decision" --> F
    R -- "Revise" --> G
    R -- "Resolved" --> K
    K -- "Findings" --> G
    K -- "Accepted" --> L["Show plan, checks, routes, and spend"]
    L --> M["Compile registered Execution Workflow"]
    M --> A1["Native Workflow approval card"]
    A1 --> N["Execution workflow"]
    N --> O{"Mandatory regression suite green?"}
    O -- "Yes" --> P["VERIFIED"]
    O -- "No, within scope" --> Q["Diagnose and repair"]
    Q --> N
    O -- "No, outside scope" --> S["AWAITING_SCOPE_APPROVAL"]
    S --> M
```

## Planning phases

### 1. Local inspection

The controller uses local tools before routed models:

- canonical worktree and Git state;
- relevant source and documentation inventory;
- current diff and uncommitted baseline;
- CI, package, build, lint, and test configuration;
- available deterministic checks;
- recent local router health cache.

Local inspection may run diagnostic commands. It must not edit source files.
Build and cache artifacts produced by tests, builds, linters, or type checkers
are permitted.

### 2. Discovery decision

Discovery is skipped only when local evidence is sufficient to define:

- the expected artifact;
- bounded paths;
- relevant contracts and dependencies;
- deterministic acceptance checks;
- material risks and non-goals.

Otherwise the controller creates bounded discovery tasks. Deterministic search
stays local. Routine semantic inspection uses Haiku, Luna/low, MiniMax, or
direct DeepSeek. Cross-file or ambiguous inspection uses corporate LiteLLM,
Terra/medium, or Sonnet/medium.

### 3. Material questions

The controller asks the user only when a decision materially changes:

- product behavior;
- public or persistence contracts;
- architecture;
- security or privacy exposure;
- cost or premium routes;
- implementation scope or risk.

Answers available from the repository are not delegated to the user. Minor
decisions become explicit assumptions. Grill findings use the same rule:
challenge agents do not ask the user for facts that bounded inspection can
establish.

### 4. Risk-gated adversarial grill

The adaptive planner first produces a draft graph. The controller then
classifies grill level from the highest task complexity and material risk:

- `routine`: skip when paths, contracts, oracle, and rollback are clear;
- `strong`: at least one separate strong-or-frontier griller for multi-file
  coupling or meaningful ambiguity;
- `frontier`: at least two frontier grill agents from independent providers for
  architecture, public or persistence contracts, migrations, concurrency,
  security, cross-system changes, destructive operations, unclear rollback, or
  interacting unknowns.

Grill agents receive distinct read-only roles such as assumption breaker,
architecture/contract breaker, failure-mode/test breaker, and
scope/operations breaker. They return blocking findings, counterexamples,
invalid assumptions, missing tests, rollback or scope concerns, material
questions, and recommended revisions.

Repository-answerable challenges return to bounded discovery. Material user
decisions are asked one at a time. All other blockers return to the current or
next stronger planner. Grill repeats without an arbitrary round cap until no material blocker
remains. Repeated identical challenges without new evidence or an available
decision become a concrete blocker rather than an infinite loop.

This is deliberately separate from final plan criticism: grill tries to break
the draft, while the critic validates the complete revised RoutePlan,
verification independence, and budget.

### 5. Adaptive planning gate

Every final plan, including a plan that skipped routed discovery, uses:

1. one planner at the locally classified capability tier, visibly escalated if
   its own risk assessment is higher; and
2. one independent critic from a different provider at least as capable as the
   final task risk.

The default planner ladder is Claude Haiku for routine work, Sonnet for strong
work, and Opus for frontier work. Critics use an independent Codex tier. The
classifier consumes no model tokens; a mistaken low classification cannot
silently weaken a plan because the planner must report risk and the workflow
reruns it at the higher tier.

The critic checks scope, architecture, dependencies, risks, test coverage,
model ladders, verification independence, and budget. Findings return to the
planner until the plan passes or a real blocker remains.

## Model routing by role

| Role | Default tier | Escalation |
|---|---|---|
| File search, Git metadata, test execution | Local deterministic tools | None |
| Mechanical log normalization | Local tools, then routine if needed | Strong when ambiguous |
| Bounded discovery | Routine | Strong |
| Cross-file semantic discovery | Strong | Frontier |
| Final planning | Frontier | Another frontier approach |
| Plan grilling | Strong for strong work; multiple independent frontier agents for high risk | Planner revision or material question |
| Plan criticism | Independent frontier | Planner revision |
| Root-cause diagnosis | Strong | Frontier |
| Precisely diagnosed mechanical repair | Routine | Strong or frontier |
| Test-intent verification | Strong | Frontier for contract changes |
| Final acceptance | Deterministic regression plus independent verifier | Frontier repair/replan |

Within a tier, selection considers provider health, independent providers,
recent routed usage, configured budget, and rate-limit evidence. Corporate
LiteLLM and subscription capacity are preferred when equally adequate;
OpenRouter remains backup. Exact Claude and Codex remaining quota is not
reported as known state.

## Test plan

The planning controller constructs an adaptive test pyramid:

1. `targeted`: the smallest deterministic check for the current change;
2. `affected`: the module, package, or integration boundary;
3. `regression`: the complete mandatory repository suite.

Targeted checks run after each change. Affected checks run after a bounded task.
The full regression suite always runs at the final gate and may run earlier for
core, shared API, schema, concurrency, security, or otherwise high-risk work.
Commands at the same level run inside one visible deterministic check-suite
node and retain separate structured evidence. This avoids spending a model
wrapper call for every shell command. An identical affected command reuses a
green targeted result only when that result proves the worktree did not change.

The controller discovers commands from repository and CI configuration. It
does not require per-project router policy files.

### Test evidence

The local check runner returns structured evidence:

- command, duration, timeout, and exit code;
- passed and failed tests;
- normalized failure signatures;
- relevant stack traces and bounded log excerpts;
- workspace fingerprint before and after the command;
- comparison with available baseline evidence;
- created build or cache artifacts;
- infrastructure, crash, or timeout classification.

Models receive the structured packet, not an unbounded raw log. They may
request a specific additional excerpt.

### Flaky behavior

After a test failure, the runner performs one isolated rerun before spending a
strong-model diagnosis:

- same failure signature: reproducible regression;
- pass: suspected flaky defect, still requiring strong diagnosis;
- different failure: unstable behavior requiring strong diagnosis.

A passing rerun never converts the workflow to green by itself.

## Test-diagnose-repair loop

```mermaid
flowchart TD
    A["Worker changes code"] --> B["Local targeted check"]
    B --> C{"Pass?"}
    C -- "Yes" --> D["Affected checks"]
    C -- "No" --> E["One isolated rerun"]
    E --> F["Structured failure packet"]
    F --> G["Strong root-cause diagnostician"]
    G --> H{"Cause and repair complexity"}
    H -- "Mechanical" --> I["Routine repair worker"]
    H -- "Substantial" --> J["Strong repair worker"]
    H -- "Ambiguous or repeated" --> K["Frontier replanner"]
    I --> B
    J --> B
    K --> J
    D --> L["Independent verifier"]
    L -- "Fail" --> F
    L -- "Pass" --> M["Next task or final gate"]
```

The diagnostician is read-only and does not mix causal analysis with repair.
Every iteration records:

- failure signature;
- diagnosis and evidence;
- approach fingerprint;
- changed files;
- check results;
- verifier verdict.

The same failure with the same approach immediately escalates. The loop has no
arbitrary attempt count; it continues while a distinct evidence-backed
approach exists. Exhausting independent frontier approaches produces a
specific `BLOCKED` result.

## Zero-tolerance acceptance

- Any observed test failure is an active problem.
- `pre-existing` is diagnostic provenance, never permission to ignore a
  failure.
- A failure found during planning is added to the plan before approval.
- A failure found during execution enters diagnosis and repair.
- A failure outside approved paths moves to `AWAITING_SCOPE_APPROVAL`.
- Flaky tests, infrastructure failures, crashes, and timeouts are not green.
- `VERIFIED` requires every mandatory acceptance and regression check to pass.
- There is no `VERIFIED_WITH_KNOWN_FAILURES` state.

If an external condition makes a green run impossible, the result is
`BLOCKED` with exact evidence and the required external action.

## Test modification policy

Production code is presumed to be the repair target. An existing test may
change only when a strong diagnosis establishes that:

- the test contradicts the intended contract; or
- the approved task intentionally changes that contract.

The repair must explain why changing production behavior would be wrong. A
separate independent test-intent verifier checks assertions, fixtures, lost
coverage, and contract consistency. Public contract changes require frontier
review. Deleting or weakening an assertion merely to obtain green output is
invalid.

## Concurrency and leases

The router does not impose a fixed useful-agent cap.

- Read-only discovery can run concurrently.
- Build tasks with non-overlapping paths can run concurrently.
- Overlapping tasks are ordered by dependencies.
- One build workflow may own a worktree at a time.
- Different worktrees and projects may execute independently.
- Affected and regression checks acquire an exclusive test lease: no source
  edits occur while they run.
- Every test result is bound to a workspace fingerprint. A mismatch makes the
  result `STALE` and requires a rerun.
- Leases contain process and timestamp evidence so an abandoned lease can be
  recovered safely.

## State and recovery

State is keyed by canonical worktree, Git common directory, branch/HEAD, and
workflow ID. It stores:

- objective, assumptions, decisions, and user answers;
- compact discovery evidence;
- planner and critic outputs;
- approved scope and task graph;
- completed tasks and checkpoints;
- test evidence, failure signatures, and approach fingerprints;
- usage, known API cost, leases, and status.

It does not duplicate secrets, full prompts, or repository source. Large raw
test logs remain local artifacts with rotation.

When `/ai-router:start-workflow` finds unfinished state in the current worktree, it
offers to resume. It compares the saved fingerprint with current files:

- matching state continues from the incomplete node;
- changed state runs a bounded reconciliation;
- successful work is not repeated without evidence;
- an execution resumed after Claude restart compiles only the remaining graph.

This is checkpoint-based reconstruction, not a claim that a native Dynamic
Workflow itself resumes across Claude sessions.

## Budget and code handling

- Code may be sent to providers the user configured.
- Secrets, credentials, `.env` content, and unrelated files are excluded.
- No per-project confidentiality classes or policy maintenance are required.
- Subscription and corporate LiteLLM planning calls are allowed
  automatically.
- Paid API planning calls must stay within the configured global planning
  budget.
- Kimi K3 retains explicit premium approval and a dollar cap.
- The pre-execution plan displays planning usage and known API cost.

## Component architecture

| Component | Responsibility |
|---|---|
| Adaptive Controller | `/ai-router:start-workflow`, registered graph state transitions, user questions |
| Local Inspector | Non-generating repository and test discovery |
| Discovery Router | Bounded tasks and tier selection |
| Planning Workflow Compiler | One initial registered graph and at most one finalizing graph after a consolidated user-authority decision |
| Plan Store | Evidence, decisions, plan, checkpoints |
| Check Runner | Commands, timeouts, leases, fingerprints, structured evidence |
| Failure Controller | Signatures, diagnosis, repair, escalation |
| Execution Workflow Compiler | Digest-bound approved execution graph |
| Controller Hook | Validates registered router actions and restores state after compact without blocking ordinary tools |
| Usage Store | Tokens, known API cost, verdicts |
| Worktree Lock | One active build workflow per worktree |

## States

```text
INSPECTING
DISCOVERING
AWAITING_USER_DECISION
PLANNING
GRILLING
CRITIQUING
READY_FOR_APPROVAL
EXECUTING
AWAITING_SCOPE_APPROVAL
VERIFIED
BLOCKED
```

No transition to `VERIFIED` is possible while a mandatory check is failed,
stale, timed out, unavailable, or unverified.

## Error handling

- Unavailable provider: use the next already allowed route.
- Rate limit: change provider at the same tier or escalate with evidence.
- Malformed model result: create a visible validation failure; do not hide a
  retry.
- Test timeout or crash: infrastructure diagnosis, then rerun or repair.
- Workspace mutation during a check: mark evidence stale.
- Repeated failure and approach: frontier replan with a new fingerprint.
- Session restart: reconcile persisted state.
- Required out-of-scope edit: await a new approval card.
- No distinct frontier approach: return a concrete blocker.

## Validation strategy

### Unit tests

- direct versus discovery classification;
- tier and effort selection;
- routine grill skip and strong/frontier grill classification;
- frontier griller provider independence;
- no grill PASS with open blockers;
- planner/critic provider independence;
- secret filtering and budget gates;
- zero-tolerance state transitions;
- failure and approach fingerprints;
- writer and test leases;
- checkpoint recovery and reconciliation.

### Mock workflow integration

- routine-to-strong-to-frontier escalation;
- test failure, diagnosis, repair, and rerun;
- suspected flaky diagnosis;
- repeated-failure loop prevention;
- test-intent verification;
- out-of-scope approval;
- no `VERIFIED` with a failing regression;
- parallel discovery and exclusive test leases.

### Local runner fixtures

- pass, assertion failure, timeout, crash;
- large logs and duplicate signatures;
- workspace changes during a run;
- stale locks and interrupted processes.

### Opt-in live smoke

- real adaptive planning controller;
- cheap discovery;
- strong and frontier grill loops;
- two frontier providers;
- one normal execution approval card;
- visible planning agents and execution workflow;
- interruption and checkpoint reconstruction;
- complete routed usage accounting.

Ordinary tests and CI never call paid models. Live smoke is intentionally small
and manual.

## Assumptions

- The active checkout is the intended worktree.
- Diagnostic commands may produce derived artifacts.
- Configured providers are approved to receive relevant source code.
- Provider remaining subscription quotas are not reliably queryable.
- Full mandatory regression may be expensive but is required for `VERIFIED`.
- Scope expansion may require more than one approval card in a single task.
- Each graph permits one macro repair and one tactical correction. The outer
  planning cycle permits at most two graphs; the final graph resolves technical
  uncertainty with explicit assumptions or returns a concrete blocker.

## Decision log

1. One adaptive entry point was chosen over separate planning and execution
   commands.
2. Local non-generating inspection precedes routed discovery.
3. Planning and execution use separate registered native Dynamic Workflow
   graphs; the main session only controls transitions and material questions.
4. One normal Workflow card approves implementation.
5. Only one consolidated decision requiring user authority may interrupt the
   first planning graph. The second graph is final and cannot ask again.
6. Planning starts at the lowest evidence-appropriate tier and visibly
   escalates when risk is higher.
7. Every final plan has an independent tier-appropriate critic from another
   provider; frontier plans still use frontier planner and critic capability.
8. Discovery may run diagnostic commands but may not edit source.
9. Per-project privacy policy files were rejected; configured providers may
   receive code, while secrets remain excluded.
10. Planning uses subscriptions and corporate LiteLLM automatically; paid API
    use remains budgeted.
11. Test execution and log collection are separated from model reasoning.
12. Root-cause diagnosis starts at strong capability.
13. The test pyramid is adaptive, with full regression mandatory at final
    acceptance.
14. One isolated rerun precedes strong diagnosis of a failing test.
15. Zero tolerance replaced the proposed pre-existing-failure exception.
16. Out-of-scope failures require an amended plan and a new approval card.
17. Existing tests may change only after strong diagnosis and independent
    test-intent verification.
18. Affected and regression tests acquire exclusive edit leases.
19. Planning and execution state persist for checkpoint reconstruction.
20. One build workflow may own a worktree; separate worktrees remain parallel.
21. Routine plans skip grill to preserve tokens.
22. Strong plans require at least one adversarial griller.
23. Frontier or high-risk plans require at least two frontier grill agents from
    independent providers.
24. Grill precedes and does not replace the independent final critic.
25. Repository facts raised by grill return to discovery; only material
    decisions interrupt the user.
26. Prompt-only workflow compliance was rejected after a live run bypassed
    `prepare_plan` and `compile_workflow`.
27. The router validates only its own registered Workflow and delegate actions.
    It never denies ordinary tools or unrelated native Workflows; work outside
    the graph is simply not router-verified.
28. A prepared RoutePlan must match the SHA-256 digest returned by the
    registered Planning Workflow.
29. Compact and resume recover the exact MCP controller action instead of
    trusting conversation attribution.
30. A strong independent calibration node runs after each dependency wave;
    confirmed material drift gets two frontier checks and in-scope frontier
    replanning before the next wave.
31. Planning models emit only a compact semantic architecture/task draft;
    the Planning Workflow deterministically injects provider, model, effort,
    verification, diagnosis, and escalation ladders into strict RoutePlan v4.

## Acceptance criteria for implementation

The feature is complete when:

1. `/ai-router:start-workflow` supports the accepted adaptive lifecycle.
2. Local inspection can bypass unnecessary routed discovery.
3. Planning questions resume the same persisted state.
4. Two independent frontier providers gate every final plan.
5. Strong/frontier plans cannot compile without a completed grill and zero open
   grill blockers.
6. Frontier grill records at least two distinct frontier providers and visible
   adversarial roles.
7. Routine plans can skip grill without extra model calls.
8. The execution summary exposes model, effort, tests, budget, grill, and planning
   usage before approval.
9. The check runner produces structured evidence and never requires a strong
   model merely to execute a command.
10. Failure routing follows the accepted test-diagnose-repair protocol.
11. No mandatory failed test can produce `VERIFIED`.
12. New scope produces `AWAITING_SCOPE_APPROVAL`.
13. Restart and stale-worktree scenarios reconcile without silently reusing
    invalid evidence.
14. Existing commands remain compatible.
15. Unit, mock integration, local fixture, and opt-in live smoke validation
    pass.
16. `EXECUTING` is impossible without a digest-bound compiled execution graph.
17. Direct `Bash`, edits, model MCP delegation, worktree creation, and inline
    Workflow calls from the active main controller are rejected.
18. Planning runs as one registered graph per interaction boundary and remains
    inspectable through `/workflows`.
19. Manual and automatic compact restore the durable controller directive.
