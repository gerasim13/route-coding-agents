export const meta = /*__AI_ROUTER_PLANNING_META__*/ null

const SPEC = /*__AI_ROUTER_PLANNING_SPEC__*/ null
const DELEGATE_TOOL = 'mcp__plugin_ai-router_ai-router__delegate'
const TIER_LEVEL = { routine: 1, strong: 2, frontier: 3 }
const PLANNING_MODE = SPEC.planning_mode || 'architecture'
const REUSE_ARCHITECTURE = PLANNING_MODE === 'wave'
const MAX_MACRO_ROUNDS = SPEC.planning_limits?.macro_rounds ?? 2
const MAX_TACTICAL_CORRECTIONS = SPEC.planning_limits?.tactical_corrections ?? 1
const MAX_PROVIDER_ATTEMPTS = (SPEC.planning_limits?.provider_failovers_per_node ?? 1) + 1
const EXTERNAL_NODE_TIMEOUT_SECONDS = Math.min(
  SPEC.planning_limits?.external_node_timeout_seconds || 120,
  300,
)
const NATIVE_MAX_TURNS = SPEC.planning_limits?.native_max_turns ?? 8
const MAX_MODEL_CALLS = SPEC.planning_limits?.model_call_budget ?? 12
let modelCallsUsed = 0
const FINALIZING_PASS = SPEC.decision_policy === 'finalize_with_assumptions'
const forcedAssumptions = []
const DECISION_INSTRUCTION = FINALIZING_PASS
  ? 'This is the final planning pass. Do not return material_questions or AWAITING_USER_DECISION. Resolve technical uncertainty with the safest reversible assumption, record it in assumptions, and produce an executable plan. Use BLOCKED only for a concrete unavailable user authority, credential, or external dependency.'
  : 'Ask only for a decision that requires user authority: irreversible or destructive action, product behavior with materially different outcomes, scope expansion, credentials, external access, or paid spend. Resolve ordinary technical and architectural choices yourself and record assumptions.'

const ROUTE_FIELDS = {
  route_status: {
    type: 'string',
    enum: [
      'OK',
      'UNAVAILABLE',
      'TIMED_OUT',
      'MALFORMED',
      'PREFLIGHT_OVERFLOW',
      'PROVIDER_OVERFLOW',
      'BUDGET_EXHAUSTED',
    ],
  },
  route_error: { type: ['string', 'null'] },
}

const CONTEXT_RECEIPT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['manifest_digest', 'rule_digests'],
  properties: {
    manifest_digest: { type: 'string' },
    rule_digests: { type: 'array', items: { type: 'string' } },
  },
}

const DISCOVERY_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: [
    'summary', 'evidence', 'uncertainties', 'material_questions',
    'route_status', 'route_error', 'context_receipt',
  ],
  properties: {
    summary: { type: 'string' },
    evidence: { type: 'array', items: { type: 'string' } },
    uncertainties: { type: 'array', items: { type: 'string' } },
    material_questions: { type: 'array', items: { type: 'string' } },
    context_receipt: CONTEXT_RECEIPT_SCHEMA,
    ...ROUTE_FIELDS,
  },
}

const ARCHITECTURE_ENVELOPE_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: [
    'boundaries',
    'state_owners',
    'dependency_directions',
    'lifecycles',
    'data_flows',
    'invariants',
    'falsification_oracles',
    'non_goals',
    'milestones',
  ],
  properties: {
    boundaries: { type: 'array', items: { type: 'string' } },
    state_owners: { type: 'array', items: { type: 'string' } },
    dependency_directions: { type: 'array', items: { type: 'string' } },
    lifecycles: { type: 'array', items: { type: 'string' } },
    data_flows: { type: 'array', items: { type: 'string' } },
    invariants: { type: 'array', minItems: 1, items: { type: 'string' } },
    falsification_oracles: { type: 'array', minItems: 1, items: { type: 'string' } },
    non_goals: { type: 'array', items: { type: 'string' } },
    milestones: { type: 'array', items: { type: 'string' } },
  },
}

const ARCHITECTURE_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: [
    'status', 'risk_level', 'architecture_envelope', 'material_questions',
    'assumptions', 'amended_fields', 'blocker', 'route_status', 'route_error',
    'context_receipt',
  ],
  properties: {
    status: {
      type: 'string',
      enum: ['DRAFT_READY', 'AWAITING_USER_DECISION', 'BLOCKED'],
    },
    risk_level: { type: 'string', enum: ['routine', 'strong', 'frontier'] },
    architecture_envelope: ARCHITECTURE_ENVELOPE_SCHEMA,
    material_questions: { type: 'array', items: { type: 'string' } },
    assumptions: { type: 'array', items: { type: 'string' } },
    amended_fields: {
      type: 'array',
      uniqueItems: true,
      items: {
        type: 'string',
        enum: [
          'boundaries',
          'state_owners',
          'dependency_directions',
          'lifecycles',
          'data_flows',
          'invariants',
          'falsification_oracles',
          'non_goals',
          'milestones',
        ],
      },
    },
    blocker: { type: ['string', 'null'] },
    context_receipt: CONTEXT_RECEIPT_SCHEMA,
    ...ROUTE_FIELDS,
  },
}

const TASK_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: [
    'id', 'objective', 'expected_artifact', 'dependencies', 'non_goals',
    'allowed_paths', 'permission', 'complexity', 'acceptance_checks',
    'targeted_commands', 'affected_commands',
  ],
  properties: {
    id: { type: 'string' },
    objective: { type: 'string' },
    expected_artifact: { type: 'string' },
    dependencies: { type: 'array', items: { type: 'string' } },
    non_goals: { type: 'array', items: { type: 'string' } },
    allowed_paths: { type: 'array', items: { type: 'string' } },
    permission: { type: 'string', enum: ['review', 'build'] },
    complexity: { type: 'string', enum: ['routine', 'strong', 'frontier'] },
    acceptance_checks: { type: 'array', items: { type: 'string' } },
    targeted_commands: { type: 'array', items: { type: 'string' } },
    affected_commands: { type: 'array', items: { type: 'string' } },
  },
}

const TACTICAL_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: [
    'status', 'risk_level', 'execution_objective', 'tasks', 'future_milestones',
    'campaign_complete_after_wave',
    'final_acceptance_checks', 'regression_commands', 'material_questions',
    'assumptions', 'blocker', 'route_status', 'route_error', 'context_receipt',
  ],
  properties: {
    status: {
      type: 'string',
      enum: ['DRAFT_READY', 'AWAITING_USER_DECISION', 'BLOCKED'],
    },
    risk_level: { type: 'string', enum: ['routine', 'strong', 'frontier'] },
    execution_objective: { type: 'string' },
    tasks: { type: 'array', minItems: 1, maxItems: 2, items: TASK_SCHEMA },
    future_milestones: { type: 'array', items: { type: 'string' } },
    campaign_complete_after_wave: { type: 'boolean' },
    final_acceptance_checks: { type: 'array', items: { type: 'string' } },
    regression_commands: { type: 'array', items: { type: 'string' } },
    material_questions: { type: 'array', items: { type: 'string' } },
    assumptions: { type: 'array', items: { type: 'string' } },
    blocker: { type: ['string', 'null'] },
    context_receipt: CONTEXT_RECEIPT_SCHEMA,
    ...ROUTE_FIELDS,
  },
}

const MACRO_GRILL_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: [
    'verdict', 'finding_type', 'blocking_findings', 'counterexamples',
    'invalid_assumptions', 'material_questions', 'recommended_changes',
    'route_status', 'route_error', 'context_receipt',
  ],
  properties: {
    verdict: { type: 'string', enum: ['PASS', 'CHALLENGE'] },
    finding_type: {
      type: 'string',
      enum: [
        'NONE', 'ARCHITECTURE_FATAL', 'ARCHITECTURE_REPAIRABLE', 'EXTERNAL',
      ],
    },
    blocking_findings: { type: 'array', items: { type: 'string' } },
    counterexamples: { type: 'array', items: { type: 'string' } },
    invalid_assumptions: { type: 'array', items: { type: 'string' } },
    material_questions: { type: 'array', items: { type: 'string' } },
    recommended_changes: { type: 'array', items: { type: 'string' } },
    context_receipt: CONTEXT_RECEIPT_SCHEMA,
    ...ROUTE_FIELDS,
  },
}

const CRITIC_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: [
    'verdict', 'finding_type', 'findings', 'material_questions', 'summary',
    'route_status', 'route_error', 'context_receipt',
  ],
  properties: {
    verdict: { type: 'string', enum: ['PASS', 'CHALLENGE'] },
    finding_type: {
      type: 'string',
      enum: ['NONE', 'TACTICAL', 'COMPILER', 'EXTERNAL'],
    },
    findings: { type: 'array', items: { type: 'string' } },
    material_questions: { type: 'array', items: { type: 'string' } },
    summary: { type: 'string' },
    context_receipt: CONTEXT_RECEIPT_SCHEMA,
    ...ROUTE_FIELDS,
  },
}

const ROUTE_CAPABILITY = {
  cheap: 1,
  minimax: 1,
  'minimax-fast': 1,
  'corporate-flash': 1,
  'openrouter-cheap': 1,
  'openrouter-cheap': 1,
  'codex-luna': 1,
  'claude-haiku': 1,
  'corporate-pro': 2,
  'corporate-qwen': 2,
  'corporate-minimax': 2,
  'corporate-glm': 2,
  'minimax-m3': 2,
  'deepseek-pro': 2,
  'openrouter-deepseek': 2,
  'codex-terra': 2,
  codex: 2,
  'claude-sonnet': 2,
  'codex-sol': 3,
  'codex-high': 3,
  'claude-opus': 3,
  'claude-best': 3,
  'openrouter-deepseek-frontier': 3,
  'kimi-k3': 3,
}

const ROUTING_LADDERS = {
  routine: {
    routes: [
      'minimax-fast', 'openrouter-cheap', 'cheap',
      'corporate-qwen', 'codex-terra', 'claude-best',
    ],
    verifier_routes: [
      'openrouter-cheap', 'cheap', 'corporate-qwen',
      'codex-terra', 'claude-sonnet', 'codex-sol',
    ],
    test_intent_verifier_routes: [
      'openrouter-cheap', 'cheap', 'corporate-qwen',
      'codex-terra', 'claude-sonnet', 'codex-sol',
    ],
  },
  strong: {
    routes: [
      'corporate-minimax', 'minimax-m3', 'deepseek-pro',
      'codex-terra', 'claude-best',
    ],
    verifier_routes: [
      'deepseek-pro', 'openrouter-deepseek', 'corporate-qwen',
      'claude-sonnet', 'codex-sol',
    ],
    test_intent_verifier_routes: [
      'deepseek-pro', 'openrouter-deepseek', 'corporate-qwen',
      'claude-sonnet', 'codex-sol',
    ],
  },
  frontier: {
    routes: ['claude-best', 'codex-sol', 'openrouter-deepseek-frontier'],
    verifier_routes: ['codex-sol', 'claude-best', 'claude-opus'],
    test_intent_verifier_routes: ['codex-sol', 'claude-best', 'claude-opus'],
  },
}

const DIAGNOSIS_ROUTES = [
  'corporate-qwen', 'minimax-m3', 'deepseek-pro',
  'codex-sol', 'claude-best',
]

function isNative(route) {
  return route === 'claude-haiku' || route === 'claude-sonnet' ||
    route === 'claude-opus' || route === 'claude-best'
}

function nativeModel(route) {
  if (route === 'claude-haiku') return 'haiku'
  if (route === 'claude-opus') return 'opus'
  if (route === 'claude-best') return 'best'
  return 'sonnet'
}

function nativeEffort(route) {
  if (route === 'claude-opus' || route === 'claude-best') return 'high'
  if (route === 'claude-sonnet') return 'medium'
  return null
}

function withNativeEffort(route, options) {
  const effort = nativeEffort(route)
  return effort ? { ...options, effort } : options
}

function providerGroup(route) {
  if (route.startsWith('codex')) return 'openai-subscription'
  if (route.startsWith('claude')) return 'anthropic-subscription'
  if (route.startsWith('corporate')) return 'corporate-litellm'
  if (route.startsWith('minimax')) return 'minimax'
  if (route === 'cheap' || route === 'deepseek-pro') return 'deepseek'
  return 'openrouter'
}

const REPOSITORY_CONTEXT = SPEC.inspection?.repository_context || {
  schema_version: 1,
  manifest_digest: 'no-repository-context',
  sources: [],
  rules_absent: true,
}
const {
  repository_context: _repositoryContext,
  repository_context_ref: _repositoryContextRef,
  ...REPO_MAP
} = SPEC.inspection || {}

function repositoryContextForPaths(paths = ['.']) {
  const normalized = paths
    .filter((path) => typeof path === 'string' && path.trim())
    .map((path) => path.replaceAll('\\', '/').replace(/^\.\/+|\/+$/g, '') || '.')
  const sources = (REPOSITORY_CONTEXT.sources || []).filter((source) => {
    const scope = String(source.scope || '.').replaceAll('\\', '/').replace(/\/+$/g, '') || '.'
    if (scope === '.') return true
    return normalized.some((path) =>
      path !== '.' && (path === scope || path.startsWith(`${scope}/`))
    )
  })
  return {
    ...REPOSITORY_CONTEXT,
    target_paths: normalized,
    source_count: sources.length,
    sources,
    rules_absent: !sources.length,
  }
}

const ROOT_REPOSITORY_CONTEXT = repositoryContextForPaths(['.'])

function expectedContextReceipt(context = REPOSITORY_CONTEXT) {
  return {
    manifest_digest: context.manifest_digest,
    rule_digests: (context.sources || []).map((source) => source.sha256),
  }
}

function repositoryContextBlock(context = REPOSITORY_CONTEXT) {
  const rules = (context.sources || []).map((source) => [
    `RULE ${source.path}`,
    `scope=${source.scope} precedence=${source.precedence} sha256=${source.sha256}`,
    source.content,
  ].join('\n')).join('\n\n')
  return [
    'MANDATORY REPOSITORY CONTEXT CONTRACT:',
    `manifest_digest=${context.manifest_digest}`,
    rules || 'No repository instruction files apply to this scope.',
    'Apply these exact rules before reasoning. More specific subtree rules take precedence for their scope.',
    `EXPECTED CONTEXT RECEIPT:\n${JSON.stringify(expectedContextReceipt(context))}`,
    'Return that exact context_receipt in the structured result. A missing or different receipt invalidates the generation.',
  ].join('\n\n')
}

function withRepositoryContext(prompt, context = ROOT_REPOSITORY_CONTEXT) {
  return `${repositoryContextBlock(context)}\n\n${prompt}`
}

function hasValidContextReceipt(result, context = ROOT_REPOSITORY_CONTEXT) {
  const expected = expectedContextReceipt(context)
  return result?.context_receipt?.manifest_digest === expected.manifest_digest &&
    JSON.stringify(result?.context_receipt?.rule_digests || []) ===
      JSON.stringify(expected.rule_digests)
}

function utf8Bytes(value) {
  return new TextEncoder().encode(value).length
}

function routePreflight(route, prompt, schema, context) {
  const capacity = SPEC.route_capacities?.[route]
  if (!capacity) {
    return {
      fits: false,
      reason: `capacity metadata is unavailable for ${route}`,
    }
  }
  const contextualPrompt = withRepositoryContext(prompt, context)
  const requestBytes = utf8Bytes(contextualPrompt) +
    utf8Bytes(JSON.stringify(schema || {})) + 2000
  const estimatedInputTokens = Math.ceil(requestBytes / 3)
  const fits = estimatedInputTokens <= capacity.usable_input_tokens &&
    requestBytes <= capacity.max_request_bytes
  return {
    fits,
    request_bytes: requestBytes,
    estimated_input_tokens: estimatedInputTokens,
    usable_input_tokens: capacity.usable_input_tokens,
    max_request_bytes: capacity.max_request_bytes,
    capacity_source: capacity.source,
  }
}

function delegationArgs(route, role, taskId, prompt) {
  const value = {
    workflow_id: `planning-${SPEC.session_id.slice(0, 8)}`,
    task_id: taskId,
    role,
    route,
    profile: 'review',
    working_directory: SPEC.working_directory,
    prompt,
    timeout_seconds: EXTERNAL_NODE_TIMEOUT_SECONDS,
  }
  if (SPEC.planning_budget_usd != null) value.budget_usd = SPEC.planning_budget_usd
  return value
}

async function runExternal(route, role, taskId, prompt, label, phaseName, schema) {
  const args = delegationArgs(route, role, taskId, prompt)
  const wrapperPrompt = [
    'You are a transparent one-generation AI Router planning wrapper.',
    `Call ${DELEGATE_TOOL} EXACTLY ONCE with the JSON arguments below.`,
    'Do not inspect the repository, solve the task, retry, or call another model yourself.',
    'Map a valid delegated JSON object faithfully into the requested schema.',
    'Set route_status=OK and route_error=null only for a valid completed delegated result.',
    'For unavailable, timed-out, malformed, or context-overflow delegated output, preserve the failure using route_status=UNAVAILABLE, TIMED_OUT, MALFORMED, PREFLIGHT_OVERFLOW, or PROVIDER_OVERFLOW and put the exact compact cause in route_error.',
    '',
    JSON.stringify(args),
  ].join('\n')
  return agent(wrapperPrompt, {
    label,
    phase: phaseName,
    schema,
    model: 'haiku',
    agentType: 'ai-router:external-worker',
    maxTurns: 4,
  })
}

async function runNative(route, prompt, label, phaseName, schema, agentType = 'ai-router:planning-readonly') {
  return agent(
    [
      prompt,
      '',
      `Work read-only in ${SPEC.working_directory}.`,
      'Never edit files, create worktrees, change Git state, or run implementation.',
      `Your hard budget is ${NATIVE_MAX_TURNS} turns. Stop repository exploration no later than turn ${Math.max(1, NATIVE_MAX_TURNS - 2)} and reserve the remaining turns for the structured result.`,
      'A concise result with explicit uncertainties is valid. Losing all evidence by reaching the turn limit without returning the structured object is not.',
      'Return exactly the requested structured object with route_status=OK and route_error=null.',
    ].join('\n'),
    withNativeEffort(route, {
      label,
      phase: phaseName,
      schema,
      model: nativeModel(route),
      agentType,
      maxTurns: NATIVE_MAX_TURNS,
    }),
  )
}

async function runRouted(
  route,
  role,
  taskId,
  prompt,
  label,
  phaseName,
  schema,
  context = ROOT_REPOSITORY_CONTEXT,
) {
  const contextualPrompt = withRepositoryContext(prompt, context)
  return isNative(route)
    ? runNative(route, contextualPrompt, label, phaseName, schema)
    : runExternal(route, role, taskId, contextualPrompt, label, phaseName, schema)
}

async function runRoutedPool(
  routes,
  role,
  taskId,
  prompt,
  label,
  phaseName,
  schema,
  context = ROOT_REPOSITORY_CONTEXT,
) {
  let last = null
  let actualAttempts = 0
  const overflows = []
  const uniqueRoutes = [...new Set(routes)]
  for (let index = 0; index < uniqueRoutes.length; index += 1) {
    const route = uniqueRoutes[index]
    const preflight = routePreflight(route, prompt, schema, context)
    if (!preflight.fits) {
      overflows.push({ route, ...preflight })
      continue
    }
    if (actualAttempts >= MAX_PROVIDER_ATTEMPTS) break
    if (modelCallsUsed >= MAX_MODEL_CALLS) {
      return {
        route,
        result: {
          route_status: 'BUDGET_EXHAUSTED',
          route_error: (
            `BUDGET_EXHAUSTED:planning model-call budget exhausted after ${modelCallsUsed} calls; ` +
            'continue from the best current evidence instead of opening another planning loop'
          ),
          context_receipt: expectedContextReceipt(context),
        },
      }
    }
    modelCallsUsed += 1
    actualAttempts += 1
    let result
    try {
      result = await runRouted(
        route,
        role,
        taskId,
        prompt,
        `${label}:${route}:f${index + 1}`,
        phaseName,
        schema,
        context,
      )
    } catch (error) {
      result = {
        route_status: 'MALFORMED',
        route_error: `AGENT_RUNTIME_ERROR:${String(error)}`,
        context_receipt: expectedContextReceipt(context),
      }
    }
    last = { route, result }
    if (
      result?.route_status === 'OK' &&
      hasValidContextReceipt(result, context)
    ) return last
    if (result?.route_status === 'OK') {
      result.route_status = 'MALFORMED'
      result.route_error = 'repository context receipt is missing or mismatched'
    }
  }
  if (!last && overflows.length) {
    return {
      route: overflows[0].route,
      result: {
        route_status: 'PREFLIGHT_OVERFLOW',
        route_error: `no adequate route fits this scoped request: ${JSON.stringify(overflows)}`,
        context_receipt: expectedContextReceipt(context),
      },
    }
  }
  return last || { route: uniqueRoutes[0], result: null }
}

function seedValue(value) {
  return [...value].reduce((total, character) => (total + character.charCodeAt(0)) % 65536, 0)
}

function recentCalls(route) {
  return Number(SPEC.route_usage?.[route] || 0)
}

function fairOrder(items, seed, routeForItem = (item) => item) {
  return [...items].sort((left, right) => {
    const leftRoute = routeForItem(left)
    const rightRoute = routeForItem(right)
    const usageDifference = recentCalls(leftRoute) - recentCalls(rightRoute)
    if (usageDifference) return usageDifference
    return seedValue(`${seed}:${leftRoute}`) - seedValue(`${seed}:${rightRoute}`)
  })
}

function rotateLadderPairs(ladders, seed) {
  const rows = ladders.routes.map((route, index) => ({
    route,
    verifier: ladders.verifier_routes[index],
    intent: ladders.test_intent_verifier_routes[index],
    capability: ROUTE_CAPABILITY[route],
  }))
  const result = []
  for (const capability of [1, 2, 3]) {
    const group = rows.filter((row) => row.capability === capability)
    result.push(...fairOrder(
      group,
      seed + capability,
      (row) => row.route,
    ))
  }
  return {
    routes: result.map((row) => row.route),
    verifier_routes: result.map((row) => row.verifier),
    test_intent_verifier_routes: result.map((row) => row.intent),
  }
}

function rotateCapabilityGroups(routes, seed) {
  const result = []
  for (const capability of [1, 2, 3]) {
    result.push(...fairOrder(
      routes.filter((route) => ROUTE_CAPABILITY[route] === capability),
      seed + capability,
    ))
  }
  return result
}

function architecturePool(tier) {
  const primary = SPEC.routes.planners[tier]
  if (tier === 'routine') {
    return [primary, 'corporate-flash', 'codex-luna']
  }
  if (tier === 'strong') {
    return [primary, 'minimax-m3', 'deepseek-pro', 'claude-sonnet']
  }
  return [primary, 'codex-sol', 'openrouter-deepseek-frontier', 'claude-opus']
}

function tacticalPool(tier) {
  const primary = SPEC.routes.tactical_planners[tier]
  if (tier === 'routine') {
    return [primary, 'minimax-fast', 'cheap', 'codex-luna']
  }
  if (tier === 'strong') {
    return [primary, 'minimax-m3', 'deepseek-pro', 'codex-terra', 'claude-sonnet']
  }
  return [primary, 'openrouter-deepseek-frontier', 'claude-opus']
}

function criticPool(tier, plannerRoute) {
  const configured = SPEC.routes.critics[tier]
  const candidates = tier === 'routine'
    ? [configured, 'openrouter-cheap', 'codex-luna', 'claude-haiku']
    : tier === 'strong'
      ? [configured, 'deepseek-pro', 'corporate-qwen', 'codex-terra', 'claude-sonnet']
      : [configured, 'claude-opus', 'codex-sol']
  const independent = candidates.filter(
    (route) => providerGroup(route) !== providerGroup(plannerRoute),
  )
  return independent.length ? independent : candidates
}

function materialQuestions(results) {
  return [...new Set(results.flatMap((result) => result?.material_questions || []))]
}

function consolidatedDecision(questions) {
  const unique = [...new Set(questions.filter((question) => typeof question === 'string' && question.trim()))]
  return [
    'One user-authority reply is required before the final planning pass:',
    ...unique.map((question, index) => `${index + 1}. ${question}`),
    'Answer all items in one reply. The next planning pass is final and will not ask again.',
  ].join('\n')
}

function assumeQuestions(stage, questions) {
  for (const question of questions) {
    forcedAssumptions.push(`${stage}: conservatively resolved during final planning pass: ${question}`)
  }
}

async function runDiscovery() {
  if (!SPEC.discovery_tasks.length) return []
  const calls = SPEC.discovery_tasks.map((task) => async () => {
    const prompt = [
      'Perform one bounded read-only repository discovery task.',
      `Goal: ${SPEC.objective}`,
      `Discovery objective: ${task.objective}`,
      `Allowed repository paths: ${(task.allowed_paths || ['.']).join(', ')}`,
      `Local inspection: ${JSON.stringify(REPO_MAP)}`,
      `Persisted user/context evidence: ${JSON.stringify(SPEC.context)}`,
      'Return only evidence that changes architecture, scope, tests, routing, or risk.',
      'Inspect only the allowed repository paths. For allowed path ".", obey the objective\'s explicit root-only boundary and do not descend into nested rule scopes.',
      'Do not write an implementation plan.',
      DECISION_INSTRUCTION,
    ].join('\n\n')
    const routed = await runRoutedPool(
      task.routes,
      task.role || 'discovery',
      task.id,
      prompt,
      `discover:${task.id}`,
      'Discover',
      DISCOVERY_SCHEMA,
      repositoryContextForPaths(task.allowed_paths || ['.']),
    )
    return { route: routed.route, ...routed.result }
  })
  return calls.length === 1 ? [await calls[0]()] : parallel(calls)
}

async function runArchitecture(discovery, correctionEvidence, round, tier) {
  const prompt = [
    `Act as the ${tier}-tier macro architecture drafter.`,
    `Planning mode: ${PLANNING_MODE}`,
    `Original goal: ${SPEC.objective}`,
    `Working directory: ${SPEC.working_directory}`,
    `Local inspection: ${JSON.stringify(REPO_MAP)}`,
    `Discovery evidence: ${JSON.stringify(discovery)}`,
    `Persisted user/context evidence: ${JSON.stringify(SPEC.context)}`,
    PLANNING_MODE === 'amendment'
      ? `Locked contract requiring a bounded amendment: ${JSON.stringify(SPEC.architecture_contract)}`
      : '',
    PLANNING_MODE === 'amendment'
      ? `Execution calibration evidence: ${JSON.stringify(SPEC.calibration_evidence)}`
      : '',
    correctionEvidence.length
      ? `One bounded architecture correction is requested from: ${JSON.stringify(correctionEvidence)}`
      : '',
    'Produce the smallest sufficient macro architecture envelope. Include only dimensions material to the approved goal.',
    'Name concrete invariants and resolve only ownership, lifecycle, data-flow, dependency, compatibility, migration, concurrency, feasibility, or rollback questions that could make the goal impossible.',
    PLANNING_MODE === 'amendment'
      ? 'Change only envelope fields contradicted by the supplied execution evidence. List those exact field names in amended_fields; the compiler discards every unlisted change and preserves the locked value.'
      : 'Return amended_fields=[] and do not attempt to make the architecture exhaustive.',
    'Do not plan files, signatures, commands, fixtures, or detailed future tasks.',
    'Prove that the architecture is implementable before optimizing a narrow component.',
    'Do not ask for repository facts.',
    DECISION_INSTRUCTION,
  ].filter(Boolean).join('\n\n')
  return runRoutedPool(
    architecturePool(tier),
    'architecture-drafter',
    `architecture-r${round}`,
    prompt,
    `architecture:r${round}`,
    'Architecture',
    ARCHITECTURE_SCHEMA,
  )
}

function constrainArchitectureAmendment(architecture) {
  if (PLANNING_MODE !== 'amendment' || !architecture) return architecture
  const changed = new Set(architecture.amended_fields || [])
  if (!changed.size) {
    return {
      ...architecture,
      status: 'BLOCKED',
      blocker: 'architecture amendment did not name any contradicted envelope field',
    }
  }
  return {
    ...architecture,
    architecture_envelope: Object.fromEntries(
      Object.entries(SPEC.architecture_contract.architecture_envelope).map(
        ([field, lockedValue]) => [
          field,
          changed.has(field)
            ? architecture.architecture_envelope[field]
            : lockedValue,
        ],
      ),
    ),
  }
}

function grillAssignments(riskLevel) {
  if (riskLevel === 'routine') return []
  if (riskLevel === 'strong') {
    return [{
      routes: [
        SPEC.routes.strong_griller,
        'minimax-m3',
        'openrouter-deepseek',
        'claude-sonnet',
      ],
      role: 'macro-contract-feasibility-breaker',
    }]
  }
  return [
    {
      routes: [
        SPEC.routes.frontier_grillers[0],
        'claude-opus',
        'openrouter-deepseek-frontier',
      ],
      role: 'ownership-lifecycle-dependency-breaker',
    },
    {
      routes: [
        SPEC.routes.frontier_grillers[1],
        'codex-sol',
        'claude-opus',
      ],
      role: 'contract-migration-feasibility-breaker',
    },
  ]
}

async function runMacroGrill(architecture, riskLevel, round) {
  const assignments = grillAssignments(riskLevel)
  if (!assignments.length) return []
  const calls = assignments.map((assignment, index) => async () => {
    const prompt = [
      `Act as the ${assignment.role} in a macro architecture grill.`,
      `Original goal: ${SPEC.objective}`,
      `Repository evidence: ${JSON.stringify({ inspection: REPO_MAP, context: SPEC.context })}`,
      `Architecture envelope: ${JSON.stringify(architecture.architecture_envelope)}`,
      'You intentionally do not receive a tactical RoutePlan.',
      'Try to prove fatal contradictions in ownership, state lifecycle, data flow, dependency direction, public or persistence contracts, concurrency, migration, rollback, or implementability.',
      'Challenge only dimensions material to the goal. Do not demand completeness for its own sake.',
      'Do not discuss commands, timeouts, fixtures, file-level scope, implementation signatures, or distant task details.',
      'Use ARCHITECTURE_FATAL only when no bounded correction can satisfy the approved goal.',
      'Use ARCHITECTURE_REPAIRABLE for a precise envelope correction. Use EXTERNAL only for a real unavailable decision or dependency.',
      'A new round is justified only by new evidence or a concrete changed contract clause, never by rephrasing an earlier concern.',
      'PASS only when no macro blocker remains.',
      DECISION_INSTRUCTION,
    ].join('\n\n')
    const routed = await runRoutedPool(
      assignment.routes,
      'architecture-griller',
      `macro-grill-${round}-${index + 1}`,
      prompt,
      `macro-grill:${assignment.role}:r${round}`,
      'Architecture grill',
      MACRO_GRILL_SCHEMA,
    )
    return { route: routed.route, role: assignment.role, ...routed.result }
  })
  return calls.length === 1 ? [await calls[0]()] : parallel(calls)
}

function macroBlockers(results) {
  return results.flatMap((result) => {
    if (
      !result ||
      result.route_status !== 'OK' ||
      result.verdict !== 'PASS' ||
      result.material_questions?.length
    ) {
      return [
        ...(result?.blocking_findings || []),
        ...(result?.invalid_assumptions || []),
        ...(result?.material_questions || []),
        ...(result?.route_error ? [result.route_error] : []),
      ]
    }
    return []
  })
}

function highestMacroFinding(results) {
  if (results.some((result) => result?.finding_type === 'ARCHITECTURE_FATAL')) {
    return 'ARCHITECTURE_FATAL'
  }
  if (results.some((result) => result?.finding_type === 'ARCHITECTURE_REPAIRABLE')) {
    return 'ARCHITECTURE_REPAIRABLE'
  }
  if (results.some((result) => result?.finding_type === 'EXTERNAL' || result?.route_status !== 'OK')) {
    return 'EXTERNAL'
  }
  return 'NONE'
}

async function runTacticalPlanner(architecture, discovery, correctionEvidence, correction, tier) {
  const prompt = [
    `Act as the ${tier}-tier near-wave execution planner.`,
    `Original goal: ${SPEC.objective}`,
    `Locked architecture envelope: ${JSON.stringify(architecture.architecture_envelope)}`,
    `Discovery evidence: ${JSON.stringify(discovery)}`,
    correctionEvidence.length
      ? `Apply the single permitted tactical correction: ${JSON.stringify(correctionEvidence)}`
      : '',
    'Return exactly one or two evidence-ready tasks for the immediate dependency wave.',
    'Put all later work in future_milestones as contract-level statements only.',
    'Set campaign_complete_after_wave=true only when this immediate wave genuinely completes the original campaign and no future milestone remains.',
    'If later implementation remains, set campaign_complete_after_wave=false. Do not run the campaign final gate after an intermediate wave.',
    'Do not reopen macro architecture without new repository evidence.',
    'Return execution_objective as the narrow current objective consistent with the locked architecture and original user goal.',
    'For each immediate task return id, objective, expected_artifact, dependencies, non_goals, relative allowed_paths, permission, complexity, acceptance_checks, targeted_commands, and affected_commands.',
    'Every command is one non-destructive post-implementation check. Never place implementation commands in check arrays.',
    'Return the complete mandatory regression_commands for the final zero-tolerance gate.',
    'Every observed failure remains active work, including timeout, flaky, infrastructure, stale, and pre-existing failures.',
    `This is tactical draft ${correction + 1}; there is no planning permission beyond one correction.`,
    DECISION_INSTRUCTION,
  ].filter(Boolean).join('\n\n')
  return runRoutedPool(
    tacticalPool(tier),
    'planner',
    `tactical-plan-c${correction}`,
    prompt,
    `tactical-plan:c${correction}`,
    'Near-wave plan',
    TACTICAL_SCHEMA,
  )
}

function semanticDraftFindings(draft) {
  const findings = []
  const nonEmptyStrings = (value) =>
    Array.isArray(value) && value.length > 0 &&
    value.every((item) => typeof item === 'string' && item.trim())
  if (!Array.isArray(draft.tasks) || !draft.tasks.length || draft.tasks.length > 2) {
    findings.push('near-wave plan must contain one or two tasks')
    return findings
  }
  if (
    draft.campaign_complete_after_wave === true &&
    Array.isArray(draft.future_milestones) &&
    draft.future_milestones.length
  ) {
    findings.push('campaign_complete_after_wave cannot be true while future milestones remain')
  }
  if (
    draft.campaign_complete_after_wave === false &&
    (!Array.isArray(draft.future_milestones) || !draft.future_milestones.length)
  ) {
    findings.push('an intermediate wave must name at least one contract-level future milestone')
  }
  const ids = new Set()
  for (const task of draft.tasks) {
    if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(task.id || '')) {
      findings.push(`task id is unsafe or malformed: ${JSON.stringify(task.id)}`)
    } else if (ids.has(task.id)) {
      findings.push(`task id is duplicated: ${task.id}`)
    } else {
      ids.add(task.id)
    }
    for (const field of ['allowed_paths', 'acceptance_checks', 'targeted_commands']) {
      if (!nonEmptyStrings(task[field])) {
        findings.push(`task ${task.id || '<unknown>'}.${field} must contain non-empty strings`)
      }
    }
    if (!Array.isArray(task.affected_commands)) {
      findings.push(`task ${task.id || '<unknown>'}.affected_commands must be an array`)
    }
    for (const path of task.allowed_paths || []) {
      const normalized = path.replaceAll('\\', '/')
      if (
        normalized.startsWith('/') || normalized === '..' ||
        normalized.startsWith('../') || normalized.includes('/../')
      ) {
        findings.push(`task ${task.id || '<unknown>'} path escapes the worktree: ${path}`)
      }
      if (/(^|\/)(?:\.env(?:\.|$)|[^/]*(?:credential|secret)[^/]*)(?:\/|$)/i.test(normalized)) {
        findings.push(`task ${task.id || '<unknown>'} includes a protected path: ${path}`)
      }
    }
  }
  for (const task of draft.tasks) {
    for (const dependency of task.dependencies || []) {
      if (dependency === task.id) findings.push(`task ${task.id} depends on itself`)
      else if (!ids.has(dependency)) findings.push(`task ${task.id} depends on unknown task ${dependency}`)
    }
  }
  if (!nonEmptyStrings(draft.final_acceptance_checks)) {
    findings.push('final_acceptance_checks must contain non-empty strings')
  }
  if (!nonEmptyStrings(draft.regression_commands)) {
    findings.push('regression_commands must contain non-empty executable commands')
  }
  return findings
}

function checkTimeout(command) {
  if (/^(?:true|false|pwd|rg\b|git\s+(?:diff|status)\b|node\s+--check\b)/.test(command.trim())) {
    return 600
  }
  return 3600
}

function checkSpecs(commands) {
  return commands.map((command) => ({
    command,
    timeout_seconds: checkTimeout(command),
  }))
}

function effectiveRisk(draft, architectureRisk) {
  return draft.tasks.reduce(
    (highest, task) => TIER_LEVEL[task.complexity] > TIER_LEVEL[highest]
      ? task.complexity
      : highest,
    architectureRisk,
  )
}

function lockedArchitectureContract(
  architecture,
  riskLevel,
  architecturePlannerRoute,
  grillResults,
  macroRounds,
) {
  if (REUSE_ARCHITECTURE) return SPEC.architecture_contract
  const architectureEnvelope = PLANNING_MODE === 'amendment'
    ? Object.fromEntries(Object.entries(SPEC.architecture_contract.architecture_envelope).map(
      ([field, lockedValue]) => [
        field,
        architecture.amended_fields.includes(field)
          ? architecture.architecture_envelope[field]
          : lockedValue,
      ],
    ))
    : architecture.architecture_envelope
  return {
    schema_version: 1,
    status: 'LOCKED',
    version: Number(SPEC.architecture_contract?.version || 0) + 1,
    original_objective: SPEC.objective,
    risk_level: riskLevel,
    architecture_envelope: architectureEnvelope,
    assumptions: architecture.assumptions,
    planner_route: architecturePlannerRoute,
    repository_context_digest: REPOSITORY_CONTEXT.manifest_digest,
    grill: {
      verdict: riskLevel === 'routine' ? 'SKIPPED' : 'PASS',
      routes: grillResults.map((result) => result.route),
      roles: grillResults.map((result) => result.role),
      rounds: riskLevel === 'routine' ? 0 : macroRounds,
      evidence: grillResults.map((result) => ({
        role: result.role,
        route: result.route,
        finding_type: result.finding_type,
        counterexamples: result.counterexamples,
      })),
    },
  }
}

function buildRoutePlan(
  draft,
  architecture,
  riskLevel,
  architecturePlannerRoute,
  criticRoute,
  grillResults,
  macroRounds,
) {
  const architectureContract = lockedArchitectureContract(
    architecture,
    riskLevel,
    architecturePlannerRoute,
    grillResults,
    macroRounds,
  )
  const contractGrill = architectureContract.grill || {}
  const required = architectureContract.risk_level !== 'routine'
  const finalLadders = rotateLadderPairs(
    ROUTING_LADDERS[riskLevel],
    seedValue(`${SPEC.session_id}:final`),
  )
  return {
    schema_version: 4,
    workflow_id: `workflow-${SPEC.session_id.slice(0, 12)}`,
    objective: draft.execution_objective,
    working_directory: SPEC.working_directory,
    route_capacities: SPEC.route_capacities,
    execution_limits: {
      evidence_failovers: 1,
      frontier_replan_cycles: 3,
      final_gate_repair_cycles: 3,
    },
    planning: {
      mode: 'adaptive',
      campaign_mode: PLANNING_MODE,
      workflow_protocol_version: SPEC.workflow_protocol_version,
      session_id: SPEC.session_id,
      discovery_performed: SPEC.discovery_tasks.length > 0,
      discovery_agent_count: SPEC.discovery_tasks.length,
      automatic_discovery: SPEC.automatic_discovery === true,
      planning_model_calls_used: modelCallsUsed,
      planning_model_call_budget: MAX_MODEL_CALLS,
      planner_route: architecturePlannerRoute,
      critic_route: criticRoute,
      critic_verdict: 'PASS',
      assumptions: [
        ...(architectureContract.assumptions || []),
        ...draft.assumptions,
      ],
      architecture_contract: architectureContract,
      architecture_envelope: architectureContract.architecture_envelope,
      campaign_complete_after_wave: draft.campaign_complete_after_wave,
      wave_index: Number(SPEC.wave_index || 0) + 1,
      original_objective: SPEC.objective,
      future_milestones: draft.future_milestones,
      limits: SPEC.planning_limits,
      route_usage: SPEC.route_usage || {},
      grill: {
        level: riskLevel,
        required,
        signals: required
          ? [`${riskLevel} macro architecture risk requires independent feasibility proof`]
          : [],
        routes: required ? (contractGrill.routes || []) : [],
        roles: required ? (contractGrill.roles || []) : [],
        rounds: required ? Number(contractGrill.rounds || 1) : 0,
        open_blockers: [],
        verdict: required ? 'PASS' : 'SKIPPED',
      },
    },
    approval: {
      premium_routes: [],
      max_api_budget_usd: null,
      allow_openrouter_primary: true,
    },
    tasks: draft.tasks.map((task) => {
      const seed = seedValue(`${SPEC.session_id}:${task.id}`)
      const ladders = rotateLadderPairs(ROUTING_LADDERS[task.complexity], seed)
      return {
        id: task.id,
        objective: task.objective,
        expected_artifact: task.expected_artifact,
        dependencies: task.dependencies,
        non_goals: task.non_goals,
        allowed_paths: task.allowed_paths,
        permission: task.permission,
        complexity: task.complexity,
        acceptance_checks: task.acceptance_checks,
        routes: ladders.routes,
        verifier_routes: ladders.verifier_routes,
        diagnosis_routes: rotateCapabilityGroups(DIAGNOSIS_ROUTES, seed),
        test_intent_verifier_routes: ladders.test_intent_verifier_routes,
        test_plan: {
          targeted: checkSpecs(task.targeted_commands),
          affected: checkSpecs(
            task.affected_commands.length
              ? task.affected_commands
              : task.targeted_commands,
          ),
        },
      }
    }),
    final_gate: {
      routes: finalLadders.routes,
      verifier_routes: finalLadders.verifier_routes,
      diagnosis_routes: rotateCapabilityGroups(
        DIAGNOSIS_ROUTES,
        seedValue(`${SPEC.session_id}:final-diagnosis`),
      ),
      acceptance_checks: draft.final_acceptance_checks,
      test_plan: {
        regression: checkSpecs(draft.regression_commands),
      },
    },
  }
}

async function runCritic(draft, architecture, routePlan, tier, architecturePlannerRoute, correction) {
  const prompt = [
    `Act as the independent ${tier}-tier tactical critic.`,
    `Original goal: ${SPEC.objective}`,
    `Locked architecture envelope: ${JSON.stringify(architecture.architecture_envelope)}`,
    `Near-wave RoutePlan: ${JSON.stringify(routePlan)}`,
    'Check only immediate task executability, scope, dependency order, route independence, checks, and consistency with the locked architecture.',
    'Do not re-litigate macro architecture without new repository evidence.',
    'Do not demand detailed distant tasks. Future milestones are intentionally contract-level.',
    'Use COMPILER when the RoutePlan schema or generated policy cannot represent required execution. A COMPILER finding must fail fast and must never trigger another model round.',
    'Use TACTICAL for one bounded correction. Use EXTERNAL only for a real unavailable user choice or dependency.',
    `This is critic pass ${correction + 1}; at most one tactical correction is permitted.`,
    'PASS only when the immediate wave is executable.',
    DECISION_INSTRUCTION,
  ].join('\n\n')
  return runRoutedPool(
    criticPool(tier, architecturePlannerRoute),
    'plan-critic',
    `tactical-critic-c${correction}`,
    prompt,
    `tactical-critic:c${correction}`,
    'Critique',
    CRITIC_SCHEMA,
  )
}

phase('Discover')
const discovery = await runDiscovery()
const discoveryFailures = discovery.filter((result) => result?.route_status !== 'OK')
if (discoveryFailures.length) {
  return {
    status: 'BLOCKED',
    route_plan: null,
    material_questions: [],
    blocker: `PROVIDER_BLOCKED:discovery:${JSON.stringify(discoveryFailures)}`,
    discovery,
  }
}
const discoveryQuestions = materialQuestions(discovery)
if (discoveryQuestions.length) {
  if (!FINALIZING_PASS) {
    return {
      status: 'AWAITING_USER_DECISION',
      route_plan: null,
      material_questions: [consolidatedDecision(discoveryQuestions)],
      blocker: null,
      discovery,
    }
  }
  assumeQuestions('discovery', discoveryQuestions)
}

let architectureTier = SPEC.initial_planning_tier
let architecture = null
let architecturePlannerRoute = null
let macroRounds = 0
let macroGrill = []
const architectureCorrections = []

if (REUSE_ARCHITECTURE) {
  const locked = SPEC.architecture_contract
  architectureTier = locked.risk_level
  architecturePlannerRoute = locked.planner_route
  architecture = {
    status: 'DRAFT_READY',
    risk_level: locked.risk_level,
    architecture_envelope: locked.architecture_envelope,
    material_questions: [],
    assumptions: locked.assumptions || [],
    blocker: null,
    route_status: 'OK',
    route_error: null,
    context_receipt: expectedContextReceipt(),
  }
  macroRounds = Number(locked.grill?.rounds || 0)
  macroGrill = (locked.grill?.routes || []).map((route, index) => ({
    route,
    role: locked.grill?.roles?.[index] || `persisted-griller-${index + 1}`,
    verdict: 'PASS',
    finding_type: 'NONE',
  }))
} else {
  if (PLANNING_MODE === 'amendment') {
    architectureCorrections.push({
      type: 'ARCHITECTURE_CONTRADICTION',
      contract: SPEC.architecture_contract,
      evidence: SPEC.calibration_evidence,
    })
  }
  while (macroRounds < MAX_MACRO_ROUNDS) {
  macroRounds += 1
  phase('Architecture')
  const routedArchitecture = await runArchitecture(
    discovery,
    architectureCorrections,
    macroRounds,
    architectureTier,
  )
  architecturePlannerRoute = routedArchitecture.route
  architecture = constrainArchitectureAmendment(routedArchitecture.result)
  if (!architecture || architecture.route_status !== 'OK') {
    return {
      status: 'BLOCKED',
      route_plan: null,
      material_questions: [],
      blocker: `PROVIDER_BLOCKED:architecture:${architecture?.route_error || 'no valid result'}`,
      discovery,
    }
  }
  if (architecture.status === 'BLOCKED') {
    return {
      status: 'BLOCKED',
      route_plan: null,
      material_questions: [],
      blocker: architecture.blocker || 'architecture drafter returned BLOCKED',
      discovery,
    }
  }
  if (architecture.status === 'AWAITING_USER_DECISION' || architecture.material_questions.length) {
    if (!FINALIZING_PASS) {
      return {
        status: 'AWAITING_USER_DECISION',
        route_plan: null,
        material_questions: [consolidatedDecision(architecture.material_questions)],
        blocker: null,
        discovery,
      }
    }
    assumeQuestions('architecture', architecture.material_questions)
    architecture.status = 'DRAFT_READY'
    architecture.assumptions.push(...architecture.material_questions)
    architecture.material_questions = []
  }
  if (TIER_LEVEL[architecture.risk_level] > TIER_LEVEL[architectureTier]) {
    architectureCorrections.push({
      type: 'risk-escalation',
      from: architectureTier,
      to: architecture.risk_level,
      reason: 'macro drafter found higher contract or feasibility risk',
    })
    architectureTier = architecture.risk_level
    if (macroRounds >= MAX_MACRO_ROUNDS) {
      return {
        status: 'BLOCKED',
        route_plan: null,
        material_questions: [],
        blocker: 'ARCHITECTURE_LIMIT:higher risk was discovered after the final permitted macro draft',
        discovery,
      }
    }
    continue
  }
  architectureTier = TIER_LEVEL[architecture.risk_level] > TIER_LEVEL[architectureTier]
    ? architecture.risk_level
    : architectureTier

  phase('Architecture grill')
  macroGrill = await runMacroGrill(architecture, architectureTier, macroRounds)
  const questions = materialQuestions(macroGrill)
  if (questions.length) {
    if (!FINALIZING_PASS) {
      return {
        status: 'AWAITING_USER_DECISION',
        route_plan: null,
        material_questions: [consolidatedDecision(questions)],
        blocker: null,
        discovery,
        architecture_envelope: architecture.architecture_envelope,
        macro_grill: macroGrill,
      }
    }
    assumeQuestions('architecture-grill', questions)
    for (const report of macroGrill) report.material_questions = []
  }
  const blockers = macroBlockers(macroGrill)
  if (!blockers.length) break
  const findingType = highestMacroFinding(macroGrill)
  if (findingType === 'ARCHITECTURE_FATAL') {
    return {
      status: 'BLOCKED',
      route_plan: null,
      material_questions: [],
      blocker: `ARCHITECTURE_FATAL:${blockers.join(' | ')}`,
      discovery,
      architecture_envelope: architecture.architecture_envelope,
      macro_grill: macroGrill,
    }
  }
  if (findingType === 'EXTERNAL') {
    return {
      status: 'BLOCKED',
      route_plan: null,
      material_questions: [],
      blocker: `PROVIDER_BLOCKED:macro-grill:${blockers.join(' | ')}`,
      discovery,
      macro_grill: macroGrill,
    }
  }
  if (macroRounds >= MAX_MACRO_ROUNDS) {
    return {
      status: 'BLOCKED',
      route_plan: null,
      material_questions: [],
      blocker: `ARCHITECTURE_LIMIT:one correction exhausted:${blockers.join(' | ')}`,
      discovery,
      architecture_envelope: architecture.architecture_envelope,
      macro_grill: macroGrill,
    }
  }
  architectureCorrections.push({
    type: 'ARCHITECTURE_REPAIRABLE',
    findings: blockers,
    reports: macroGrill,
  })
  }
}

if (!architecture) {
  return {
    status: 'BLOCKED',
    route_plan: null,
    material_questions: [],
    blocker: 'ARCHITECTURE_LIMIT:no architecture draft completed',
    discovery,
  }
}

let tacticalCorrection = 0
let tacticalEvidence = []
while (tacticalCorrection <= MAX_TACTICAL_CORRECTIONS) {
  phase('Near-wave plan')
  const routedDraft = await runTacticalPlanner(
    architecture,
    discovery,
    tacticalEvidence,
    tacticalCorrection,
    architectureTier,
  )
  const draft = routedDraft.result
  if (!draft || draft.route_status !== 'OK') {
    return {
      status: 'BLOCKED',
      route_plan: null,
      material_questions: [],
      blocker: `PROVIDER_BLOCKED:tactical-plan:${draft?.route_error || 'no valid result'}`,
      discovery,
      architecture_envelope: architecture.architecture_envelope,
    }
  }
  if (draft.status === 'BLOCKED') {
    return {
      status: 'BLOCKED',
      route_plan: null,
      material_questions: [],
      blocker: draft.blocker || 'near-wave planner returned BLOCKED',
      discovery,
      architecture_envelope: architecture.architecture_envelope,
    }
  }
  if (draft.status === 'AWAITING_USER_DECISION' || draft.material_questions.length) {
    if (!FINALIZING_PASS) {
      return {
        status: 'AWAITING_USER_DECISION',
        route_plan: null,
        material_questions: [consolidatedDecision(draft.material_questions)],
        blocker: null,
        discovery,
        architecture_envelope: architecture.architecture_envelope,
      }
    }
    assumeQuestions('near-wave-plan', draft.material_questions)
    draft.status = 'DRAFT_READY'
    draft.assumptions.push(...draft.material_questions)
    draft.material_questions = []
  }
  const findings = semanticDraftFindings(draft)
  if (findings.length) {
    if (tacticalCorrection >= MAX_TACTICAL_CORRECTIONS) {
      return {
        status: 'BLOCKED',
        route_plan: null,
        material_questions: [],
        blocker: `BLOCKED_COMPILER:${findings.join(' | ')}`,
        discovery,
        architecture_envelope: architecture.architecture_envelope,
      }
    }
    tacticalEvidence = [{ finding_type: 'TACTICAL', findings }]
    tacticalCorrection += 1
    continue
  }
  const riskLevel = effectiveRisk(draft, architectureTier)
  if (TIER_LEVEL[riskLevel] > TIER_LEVEL[architectureTier]) {
    return {
      status: 'BLOCKED',
      route_plan: null,
      material_questions: [],
      blocker: `ARCHITECTURE_REOPEN_REQUIRED:near-wave task risk ${riskLevel} exceeds locked ${architectureTier} architecture`,
      discovery,
      architecture_envelope: architecture.architecture_envelope,
    }
  }
  const provisionalCriticRoute = criticPool(
    riskLevel,
    architecturePlannerRoute,
  )[0]
  const routePlan = buildRoutePlan(
    draft,
    architecture,
    riskLevel,
    architecturePlannerRoute,
    provisionalCriticRoute,
    macroGrill,
    macroRounds,
  )
  phase('Critique')
  const routedCritic = await runCritic(
    draft,
    architecture,
    routePlan,
    riskLevel,
    architecturePlannerRoute,
    tacticalCorrection,
  )
  const critic = routedCritic.result
  if (!critic || critic.route_status !== 'OK') {
    return {
      status: 'BLOCKED',
      route_plan: null,
      material_questions: [],
      blocker: `PROVIDER_BLOCKED:tactical-critic:${critic?.route_error || 'no valid result'}`,
      discovery,
      architecture_envelope: architecture.architecture_envelope,
    }
  }
  if (critic.material_questions.length) {
    if (!FINALIZING_PASS) {
      return {
        status: 'AWAITING_USER_DECISION',
        route_plan: null,
        material_questions: [consolidatedDecision(critic.material_questions)],
        blocker: null,
        discovery,
        architecture_envelope: architecture.architecture_envelope,
      }
    }
    assumeQuestions('tactical-critic', critic.material_questions)
    critic.material_questions = []
  }
  if (critic.verdict === 'PASS') {
    routePlan.planning.critic_route = routedCritic.route
    routePlan.planning.assumptions.push(...forcedAssumptions)
    return {
      status: 'PLAN_READY',
      route_plan: routePlan,
      material_questions: [],
      blocker: null,
      architecture_envelope: architecture.architecture_envelope,
      discovery,
      macro_grill: macroGrill,
      critic,
      macro_rounds: macroRounds,
      tactical_corrections: tacticalCorrection,
      planning_budget: {
        macro_rounds: MAX_MACRO_ROUNDS,
        tactical_corrections: MAX_TACTICAL_CORRECTIONS,
        provider_attempts_per_node: MAX_PROVIDER_ATTEMPTS,
        external_node_timeout_seconds: EXTERNAL_NODE_TIMEOUT_SECONDS,
        native_max_turns: NATIVE_MAX_TURNS,
      },
    }
  }
  if (critic.finding_type === 'COMPILER') {
    return {
      status: 'BLOCKED',
      route_plan: null,
      material_questions: [],
      blocker: `BLOCKED_COMPILER:${critic.findings.join(' | ') || critic.summary}`,
      discovery,
      architecture_envelope: architecture.architecture_envelope,
    }
  }
  if (critic.finding_type === 'EXTERNAL') {
    return {
      status: 'BLOCKED',
      route_plan: null,
      material_questions: [],
      blocker: `EXTERNAL:${critic.findings.join(' | ') || critic.summary}`,
      discovery,
      architecture_envelope: architecture.architecture_envelope,
    }
  }
  if (tacticalCorrection >= MAX_TACTICAL_CORRECTIONS) {
    return {
      status: 'BLOCKED',
      route_plan: null,
      material_questions: [],
      blocker: `TACTICAL_LIMIT:one correction exhausted:${critic.findings.join(' | ') || critic.summary}`,
      discovery,
      architecture_envelope: architecture.architecture_envelope,
    }
  }
  tacticalEvidence = [{
    finding_type: 'TACTICAL',
    findings: critic.findings,
    summary: critic.summary,
  }]
  tacticalCorrection += 1
}

return {
  status: 'BLOCKED',
  route_plan: null,
  material_questions: [],
  blocker: 'TACTICAL_LIMIT:planning exited without an executable near-wave plan',
  discovery,
  architecture_envelope: architecture.architecture_envelope,
}
