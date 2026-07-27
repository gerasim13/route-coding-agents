import fs from 'node:fs'

const [scriptPath, scenario = 'success'] = process.argv.slice(2)
if (!scriptPath) throw new Error('script path is required')

const source = fs.readFileSync(scriptPath, 'utf8').replace('export const meta =', 'const meta =')
const planMatch = source.match(/const PLAN = (.+)\nconst DELEGATE_TOOL/)
if (!planMatch) throw new Error('plan was not embedded')
const plan = JSON.parse(planMatch[1])
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
const labels = []
const labelCounts = new Map()
let active = 0
let maxActive = 0

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function contextReceipt(label) {
  const task = plan.tasks.find((candidate) => label.includes(`:${candidate.id}:`))
  const context = task?.repository_context || plan.repository_context || {
    manifest_digest: 'no-repository-context',
    sources: [],
  }
  return {
    manifest_digest: context.manifest_digest,
    rule_digests: (context.sources || []).map((source) => source.sha256),
  }
}

async function agent(prompt, options = {}) {
  const label = options.label || 'unlabeled'
  labels.push(label)
  labelCounts.set(label, (labelCounts.get(label) || 0) + 1)
  active += 1
  maxActive = Math.max(maxActive, active)
  await delay(8)
  active -= 1
  if (
    scenario === 'worker-agent-throws' &&
    label.startsWith('worker:implementation:minimax:')
  ) {
    throw new Error('mock worker wrapper crashed')
  }

  if (label.startsWith('replan:')) {
    return {
      context_receipt: contextReceipt(label),
      can_progress: true,
      revised_objective: 'Use a materially different approach',
      approach_fingerprint: `approach-${labels.length}`,
      rationale: 'Mock frontier replan',
      additional_checks: [],
      blocker: null,
    }
  }
  if (label.startsWith('check-suite:')) {
    const targetedFailure =
      (scenario === 'check-fail-once' || scenario === 'out-of-scope') &&
      label.includes(':implementation:targeted:') &&
      labels.filter((item) => item.startsWith('check-suite:implementation:targeted:')).length === 1
    const flaky =
      scenario === 'flaky-then-repair' &&
      label.includes(':implementation:targeted:') &&
      labels.filter((item) => item.startsWith('check-suite:implementation:targeted:')).length === 1
    const regressionFailure = scenario === 'regression-never-green' && label.includes(':regression:')
    const status = flaky ? 'SUSPECTED_FLAKY' : (targetedFailure || regressionFailure) ? 'FAIL' : 'PASS'
    const args = JSON.parse(prompt.slice(prompt.lastIndexOf('\n') + 1))
    const level = label.includes(':regression:') ? 'regression' : label.includes(':affected:') ? 'affected' : 'targeted'
    const results = args.checks.map((check, index) => {
      const checkStatus = index === 0 ? status : 'PASS'
      return {
        status: checkStatus,
        level,
        command: check.command,
        attempts: checkStatus === 'PASS' ? 1 : 2,
        rerun_performed: checkStatus !== 'PASS',
        return_code: checkStatus === 'PASS' ? 0 : 1,
        duration_ms: 8,
        workspace_changed: false,
        failure_signature: checkStatus === 'PASS' ? null : 'mock-failure-signature',
        stdout_excerpt: '',
        stderr_excerpt: checkStatus === 'PASS' ? '' : 'mock failure',
        log_path: '/tmp/mock-check.log',
        zero_tolerance: true,
      }
    }).slice(0, status === 'PASS' ? undefined : 1)
    return {
      context_receipt: contextReceipt(label),
      status,
      level,
      checks_requested: args.checks.length,
      checks_completed: results.length,
      results,
      first_non_green: status === 'PASS' ? null : results[0],
      duration_ms: results.length * 8,
      zero_tolerance: true,
    }
  }
  if (label.startsWith('log-summarizer:')) {
    return {
      context_receipt: contextReceipt(label),
      status: 'SUMMARIZED',
      summary: 'Compact routed mock failure evidence',
      failure_signature: 'mock-failure-signature',
      evidence: ['mock failure from deterministic check'],
      log_path: '/tmp/mock-check.log',
      route_status: 'OK',
      route_error: null,
    }
  }
  if (label.startsWith('diagnose:')) {
    const outOfScope = scenario === 'out-of-scope'
    return {
      context_receipt: contextReceipt(label),
      status: 'DIAGNOSED',
      cause: outOfScope ? 'Fix requires another module' : 'Mock root cause',
      confidence: 'high',
      suspected_paths: outOfScope ? ['outside/contract'] : ['src/mock'],
      summary: 'Mock strong diagnosis',
      failure_signature: 'mock-failure-signature',
      recommended_fix: 'Apply a bounded mock repair',
      repair_tier: 'strong',
      scope_status: outOfScope ? 'OUT_OF_SCOPE' : 'IN_SCOPE',
      blocker: null,
    }
  }
  if (label.startsWith('calibrate:')) {
    return {
      context_receipt: contextReceipt(label),
      verdict: 'CONTINUE',
      summary: 'Mock dependency wave remains aligned',
      findings: [],
      task_updates: [],
      material_question: null,
      requested_paths: [],
      contradicted_invariant: null,
      evidence: [],
    }
  }
  if (label.startsWith('verifier:') || label.startsWith('test-intent-verifier:') || label.startsWith('final-gate:')) {
    const shouldFail =
      (scenario === 'escalate-once' && label.includes(':implementation:codex-luna:a1')) ||
      (scenario === 'final-gate-escalate' && label.startsWith('final-gate:') && label.includes(':codex-terra:')) ||
      (scenario === 'final-gate-fail-all' && label.startsWith('final-gate:'))
    return {
      context_receipt: contextReceipt(label),
      verdict: shouldFail ? 'FAIL' : 'PASS',
      summary: shouldFail ? 'Mock verifier rejected the first route' : 'Mock verification passed',
      findings: shouldFail ? ['first route failed'] : [],
      checks: ['mock-check'],
      failure_packet: shouldFail ? 'exact mock failure packet' : '',
    }
  }
  return {
    context_receipt: contextReceipt(label),
    status: 'COMPLETED',
    summary: 'Mock worker completed',
    changed_files: scenario === 'test-intent' ? ['tests/mock.test.js'] : ['src/mock'],
    checks: ['mock-check'],
    error: null,
  }
}

async function parallel(functions) {
  return Promise.all(functions.map((fn) => fn()))
}

function phase(_name) {}

const run = new AsyncFunction('agent', 'parallel', 'phase', source)
const result = await run(agent, parallel, phase)
process.stdout.write(JSON.stringify({ result, labels, max_active: maxActive }))
