import fs from 'node:fs'

const [scriptPath, scenario = 'pass'] = process.argv.slice(2)
if (!scriptPath) throw new Error('planning script path is required')

const source = fs.readFileSync(scriptPath, 'utf8').replace('export const meta =', 'const meta =')
const specMatch = source.match(/const SPEC = (.+)\nconst DELEGATE_TOOL/)
if (!specMatch) throw new Error('planning spec was not embedded')
const planningSpec = JSON.parse(specMatch[1])
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
const labels = []
const prompts = []
const phases = []
let active = 0
let maxActive = 0
let criticCalls = 0
let architectureCalls = 0
let macroGrillCalls = 0
let tacticalCalls = 0

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

const repositoryContext = planningSpec.inspection?.repository_context || {
  manifest_digest: 'no-repository-context',
  sources: [],
}

function contextReceipt(prompt) {
  let contextualPrompt = prompt
  const lastLine = prompt.slice(prompt.lastIndexOf('\n') + 1)
  try {
    const args = JSON.parse(lastLine)
    if (typeof args.prompt === 'string') contextualPrompt = args.prompt
  } catch {
    // Native planning agents receive the contextual prompt directly.
  }
  const match = contextualPrompt.match(/EXPECTED CONTEXT RECEIPT:\n(\{[^\n]+\})/)
  if (match) return JSON.parse(match[1])
  return {
    manifest_digest: repositoryContext.manifest_digest,
    rule_digests: (repositoryContext.sources || []).map((source) => source.sha256),
  }
}

function routed(value, prompt) {
  return {
    ...value,
    context_receipt: contextReceipt(prompt),
    route_status: 'OK',
    route_error: null,
  }
}

async function agent(prompt, options = {}) {
  const label = options.label || 'unlabeled'
  labels.push(label)
  prompts.push({ label, prompt })
  active += 1
  maxActive = Math.max(maxActive, active)
  await delay(8)
  active -= 1
  if (
    scenario === 'provider-agent-throws' &&
    label.includes(':corporate-flash:f1')
  ) {
    throw new Error('mock provider wrapper crashed')
  }

  if (label.startsWith('discover:')) {
    return routed({
      summary: 'Bounded discovery complete',
      evidence: ['mock evidence'],
      uncertainties: [],
      material_questions: [],
    }, prompt)
  }
  if (label.startsWith('architecture:')) {
    architectureCalls += 1
    const routine = planningSpec.initial_planning_tier === 'routine'
    const amendment = planningSpec.planning_mode === 'amendment'
    const asksQuestion =
      scenario === 'architecture-user-question' ||
      scenario === 'finalizing-technical-question'
    return routed({
      status: asksQuestion ? 'AWAITING_USER_DECISION' : 'DRAFT_READY',
      risk_level: routine ? 'routine' : 'strong',
      architecture_envelope: {
        boundaries: amendment
          ? ['unlisted boundary change must be discarded']
          : ['mock boundary'],
        state_owners: ['mock owner'],
        dependency_directions: ['mock dependency direction'],
        lifecycles: ['mock lifecycle'],
        data_flows: ['mock flow'],
        invariants: [amendment ? 'amended mock invariant' : 'mock invariant'],
        falsification_oracles: [
          amendment ? 'amended falsification oracle' : 'mock falsification oracle',
        ],
        non_goals: ['mock non-goal'],
        milestones: ['mock milestone'],
      },
      material_questions: asksQuestion
        ? ['Choose whether the internal cache uses a map or an index']
        : [],
      assumptions: [],
      amended_fields: amendment
        ? ['invariants', 'falsification_oracles']
        : [],
      blocker: null,
    }, prompt)
  }
  if (label.startsWith('macro-grill:')) {
    macroGrillCalls += 1
    const challenge = scenario === 'macro-correction' && macroGrillCalls === 1
    const fatal = scenario === 'macro-fatal'
    return routed({
      verdict: challenge || fatal ? 'CHALLENGE' : 'PASS',
      finding_type: fatal
        ? 'ARCHITECTURE_FATAL'
        : challenge
          ? 'ARCHITECTURE_REPAIRABLE'
          : 'NONE',
      blocking_findings: fatal
        ? ['mock fatal ownership contradiction']
        : challenge
          ? ['mock repairable lifecycle contradiction']
          : [],
      counterexamples: [],
      invalid_assumptions: [],
      material_questions: [],
      recommended_changes: challenge ? ['repair mock lifecycle'] : [],
    }, prompt)
  }
  if (label.startsWith('tactical-plan:')) {
    tacticalCalls += 1
    const routine = planningSpec.initial_planning_tier === 'routine'
    return routed({
      status: 'DRAFT_READY',
      risk_level: routine ? 'routine' : 'strong',
      execution_objective: 'Implement the bounded immediate wave',
      tasks: [{
        id: 'implementation',
        objective: 'Implement the bounded result',
        expected_artifact: 'Verified implementation',
        dependencies: [],
        non_goals: ['No unrelated work'],
        allowed_paths: ['src', 'tests'],
        permission: 'build',
        complexity: routine ? 'routine' : 'strong',
        acceptance_checks: ['The bounded behavior works'],
        targeted_commands: ['true'],
        affected_commands: ['true'],
      }],
      future_milestones: ['Recalibrate before the next milestone'],
      campaign_complete_after_wave: false,
      final_acceptance_checks: ['Complete regression is green'],
      regression_commands: ['true'],
      material_questions: [],
      assumptions: [],
      blocker: null,
    }, prompt)
  }
  if (label.startsWith('tactical-critic:')) {
    criticCalls += 1
    const challenge =
      (scenario === 'critic-correction' || scenario === 'routine-critic-correction') &&
      criticCalls === 1
    const compiler = scenario === 'compiler-block'
    return routed({
      verdict: challenge || compiler ? 'CHALLENGE' : 'PASS',
      finding_type: compiler ? 'COMPILER' : challenge ? 'TACTICAL' : 'NONE',
      findings: compiler
        ? ['mock compiler cannot represent required checkpoint']
        : challenge
          ? ['mock immediate check needs correction']
          : [],
      material_questions: [],
      summary: compiler
        ? 'Compiler representation is impossible'
        : challenge
          ? 'One tactical correction is required'
          : 'Independent critic passed',
    }, prompt)
  }
  throw new Error(`unexpected planning label: ${label}`)
}

async function parallel(functions) {
  return Promise.all(functions.map((fn) => fn()))
}

function phase(name) {
  phases.push(name)
}

const run = new AsyncFunction('agent', 'parallel', 'phase', source)
const result = await run(agent, parallel, phase)
process.stdout.write(JSON.stringify({
  result,
  labels,
  prompts,
  phases,
  max_active: maxActive,
  architecture_calls: architectureCalls,
  macro_grill_calls: macroGrillCalls,
  tactical_calls: tacticalCalls,
  critic_calls: criticCalls,
}))
