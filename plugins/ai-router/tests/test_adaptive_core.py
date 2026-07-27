from __future__ import annotations

import importlib.util
import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


PLUGIN_ROOT = Path(__file__).resolve().parents[1]
ADAPTIVE_PATH = PLUGIN_ROOT / "mcp-server" / "adaptive_core.py"
SPEC = importlib.util.spec_from_file_location("adaptive_core", ADAPTIVE_PATH)
assert SPEC and SPEC.loader
adaptive_core = importlib.util.module_from_spec(SPEC)
sys.modules["adaptive_core"] = adaptive_core
SPEC.loader.exec_module(adaptive_core)
HOOK_PATH = PLUGIN_ROOT / "hooks" / "controller_gate.py"
HOOK_SPEC = importlib.util.spec_from_file_location("controller_gate", HOOK_PATH)
assert HOOK_SPEC and HOOK_SPEC.loader
controller_gate = importlib.util.module_from_spec(HOOK_SPEC)
HOOK_SPEC.loader.exec_module(controller_gate)


def init_repo(path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.email", "router-tests@example.invalid"], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.name", "Router Tests"], check=True)
    (path / "tracked.txt").write_text("baseline\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(path), "add", "tracked.txt"], check=True)
    subprocess.run(["git", "-C", str(path), "commit", "-q", "-m", "baseline"], check=True)


def complete_planning_contract(
    session: dict,
    repo: Path,
    state: Path,
    route_plan: dict | None = None,
) -> dict:
    route_plan = route_plan or {"workflow_id": "bound-plan"}
    script = state / "compiled-planning.js"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text("return { status: 'PLAN_READY' }\n", encoding="utf-8")
    adaptive_core.register_compiled_workflow(
        session["session_id"],
        "planning",
        compilation_id="planning-compilation",
        workflow_id="planning-workflow",
        script_path=str(script),
        script_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
        root=state,
    )
    transcript = state / "claude-session.jsonl"
    adaptive_core.record_workflow_launch(
        working_directory=str(repo),
        script_path=str(script),
        transcript_path=str(transcript),
        run_id="wf_planning",
        root=state,
    )
    record = transcript.with_suffix("") / "workflows" / "wf_planning.json"
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(
        json.dumps(
            {
                "status": "completed",
                "result": {"status": "PLAN_READY", "route_plan": route_plan},
            }
        ),
        encoding="utf-8",
    )
    adaptive_core.session_status(session_id=session["session_id"], root=state)
    adaptive_core.bind_prepared_plan(
        session["session_id"],
        plan_id="a" * 32,
        workflow_id="bound-plan",
        plan_digest=adaptive_core.json_digest(route_plan),
        root=state,
    )
    return route_plan


def register_execution_contract(session: dict, state: Path) -> None:
    script = state / "compiled-execution.js"
    script.write_text("return { status: 'VERIFIED' }\n", encoding="utf-8")
    adaptive_core.register_compiled_workflow(
        session["session_id"],
        "execution",
        compilation_id="a" * 32,
        workflow_id="bound-plan",
        plan_id="a" * 32,
        script_path=str(script),
        script_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
        root=state,
    )


class ControllerHookTests(unittest.TestCase):
    def test_post_start_session_binds_controller_to_main_transcript(self) -> None:
        hook_input = {
            "tool_name": "mcp__plugin_ai-router_ai-router__start_session",
            "tool_response": {
                "structuredContent": {
                    "session_id": "a" * 32,
                    "state": "INSPECTING",
                }
            },
            "transcript_path": "/tmp/main-session.jsonl",
        }
        with mock.patch.object(controller_gate, "bind_controller_transcript") as bind:
            controller_gate.post_tool(hook_input)
        bind.assert_called_once_with("a" * 32, "/tmp/main-session.jsonl")

    def test_post_workflow_parses_structured_run_id(self) -> None:
        hook_input = {
            "tool_name": "Workflow",
            "tool_input": {"scriptPath": "/tmp/registered.js"},
            "tool_response": {
                "tool_use_result": {
                    "runId": "wf_structured-7c9",
                    "status": "async_launched",
                }
            },
            "cwd": "/tmp/worktree",
            "transcript_path": "/tmp/session.jsonl",
        }
        with mock.patch.object(controller_gate, "record_workflow_launch") as record:
            controller_gate.post_tool(hook_input)
        record.assert_called_once_with(
            working_directory="/tmp/worktree",
            script_path="/tmp/registered.js",
            transcript_path="/tmp/session.jsonl",
            run_id="wf_structured-7c9",
        )

    def test_post_workflow_keeps_text_run_id_compatibility(self) -> None:
        hook_input = {
            "tool_name": "Workflow",
            "tool_input": {"scriptPath": "/tmp/registered.js"},
            "tool_response": "Workflow launched\nRun ID: wf_text-123\n",
            "cwd": "/tmp/worktree",
            "transcript_path": "/tmp/session.jsonl",
        }
        with mock.patch.object(controller_gate, "record_workflow_launch") as record:
            controller_gate.post_tool(hook_input)
        self.assertEqual(record.call_args.kwargs["run_id"], "wf_text-123")


class AdaptiveSessionTests(unittest.TestCase):
    def test_architecture_contract_persists_across_intermediate_execution_wave(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session(
                "Implement a campaign in rolling waves",
                str(repo),
                state,
            )
            architecture_contract = {
                "schema_version": 1,
                "status": "LOCKED",
                "version": 1,
                "risk_level": "strong",
                "architecture_envelope": {
                    "invariants": ["kithara-file owns resource reads"]
                },
                "assumptions": [],
                "planner_route": "codex-sol",
                "grill": {
                    "verdict": "PASS",
                    "routes": ["codex-sol", "claude-opus"],
                    "roles": ["ownership-breaker", "contract-breaker"],
                    "rounds": 1,
                },
            }
            route_plan = {
                "workflow_id": "bound-plan",
                "planning": {
                    "architecture_contract": architecture_contract,
                    "future_milestones": ["next bounded wave"],
                },
            }
            complete_planning_contract(session, repo, state, route_plan)
            planned = adaptive_core.session_status(
                session_id=session["session_id"],
                root=state,
            )
            persisted = planned["controller"]["architecture_contract"]
            self.assertEqual(persisted["status"], "LOCKED")
            self.assertTrue(persisted["contract_digest"])

            adaptive_core.checkpoint_session(
                session["session_id"],
                "READY_FOR_APPROVAL",
                "wave plan prepared",
                {},
                state,
            )
            register_execution_contract(session, state)
            adaptive_core.checkpoint_session(
                session["session_id"],
                "EXECUTING",
                "wave execution started",
                {},
                state,
            )
            execution_script = state / "compiled-execution.js"
            transcript = state / "claude-session.jsonl"
            adaptive_core.record_workflow_launch(
                working_directory=str(repo),
                script_path=str(execution_script),
                transcript_path=str(transcript),
                run_id="wf_execution_wave",
                root=state,
            )
            record = (
                transcript.with_suffix("")
                / "workflows"
                / "wf_execution_wave.json"
            )
            record.parent.mkdir(parents=True, exist_ok=True)
            record.write_text(
                json.dumps(
                    {
                        "status": "completed",
                        "result": {
                            "status": "WAVE_COMPLETE",
                            "workflow_id": "bound-plan",
                            "calibration": {"verdict": "CONTINUE"},
                            "next_milestones": ["next bounded wave"],
                        },
                    }
                ),
                encoding="utf-8",
            )

            resumed = adaptive_core.session_status(
                session_id=session["session_id"],
                root=state,
            )
            self.assertEqual(resumed["state"], "CONTRACT_LOCKED")
            self.assertEqual(resumed["controller"]["wave_index"], 1)
            self.assertEqual(
                resumed["controller"]["architecture_contract"]["contract_digest"],
                persisted["contract_digest"],
            )
            self.assertIsNone(resumed["controller"]["planning"])
            self.assertIsNone(resumed["controller"]["execution"])
            policy = adaptive_core.planning_compilation_policy(
                session["session_id"],
                state,
            )
            self.assertEqual(policy["planning_mode"], "wave")
            self.assertEqual(policy["wave_index"], 1)
            self.assertEqual(
                policy["architecture_contract"]["contract_digest"],
                persisted["contract_digest"],
            )

    def test_planning_cycle_allows_one_question_then_forces_final_pass(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("Bound planning", str(repo), state)
            first_policy = adaptive_core.planning_compilation_policy(
                session["session_id"],
                state,
            )
            self.assertEqual(first_policy["planning_pass"], 1)
            self.assertEqual(
                first_policy["decision_policy"],
                "ask_once_for_user_authority",
            )

            script = state / "planning-1.js"
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text("return {}\n", encoding="utf-8")
            adaptive_core.register_compiled_workflow(
                session["session_id"],
                "planning",
                compilation_id="planning-1",
                workflow_id="planning-1",
                script_path=str(script),
                script_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                planning_pass=1,
                root=state,
            )
            transcript = state / "main.jsonl"
            adaptive_core.record_workflow_launch(
                working_directory=str(repo),
                script_path=str(script),
                transcript_path=str(transcript),
                run_id="wf_question",
                root=state,
            )
            record = transcript.with_suffix("") / "workflows" / "wf_question.json"
            record.parent.mkdir(parents=True, exist_ok=True)
            record.write_text(
                json.dumps(
                    {
                        "status": "completed",
                        "result": {
                            "status": "AWAITING_USER_DECISION",
                            "material_questions": ["Approve destructive migration?"],
                        },
                    }
                ),
                encoding="utf-8",
            )
            waiting = adaptive_core.session_status(
                session_id=session["session_id"],
                root=state,
            )
            self.assertEqual(waiting["state"], "AWAITING_USER_DECISION")
            final_policy = adaptive_core.planning_compilation_policy(
                session["session_id"],
                state,
            )
            self.assertEqual(final_policy["planning_pass"], 2)
            self.assertEqual(
                final_policy["decision_policy"],
                "finalize_with_assumptions",
            )

            final_script = state / "planning-2.js"
            final_script.write_text("return {}\n", encoding="utf-8")
            adaptive_core.register_compiled_workflow(
                session["session_id"],
                "planning",
                compilation_id="planning-2",
                workflow_id="planning-2",
                script_path=str(final_script),
                script_sha256=hashlib.sha256(final_script.read_bytes()).hexdigest(),
                planning_pass=2,
                decision_policy="finalize_with_assumptions",
                root=state,
            )
            adaptive_core.record_workflow_launch(
                working_directory=str(repo),
                script_path=str(final_script),
                transcript_path=str(transcript),
                run_id="wf_illegal_third_question",
                root=state,
            )
            final_record = (
                transcript.with_suffix("")
                / "workflows"
                / "wf_illegal_third_question.json"
            )
            final_record.write_text(
                json.dumps(
                    {
                        "status": "completed",
                        "result": {
                            "status": "AWAITING_USER_DECISION",
                            "material_questions": ["Ask again"],
                        },
                    }
                ),
                encoding="utf-8",
            )
            blocked = adaptive_core.session_status(
                session_id=session["session_id"],
                root=state,
            )
            self.assertEqual(blocked["state"], "BLOCKED")
            self.assertIn("PLANNING_CONVERGENCE_BUG", json.dumps(blocked))

    def test_provider_blocked_planning_is_recoverable_in_same_pass(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("Recover provider failure", str(repo), state)
            script = state / "planning.js"
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text("return {}\n", encoding="utf-8")
            adaptive_core.register_compiled_workflow(
                session["session_id"],
                "planning",
                compilation_id="planning-retry",
                workflow_id="planning-retry",
                script_path=str(script),
                script_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                root=state,
            )
            transcript = state / "main.jsonl"
            adaptive_core.record_workflow_launch(
                working_directory=str(repo),
                script_path=str(script),
                transcript_path=str(transcript),
                run_id="wf_provider_blocked",
                root=state,
            )
            record = transcript.with_suffix("") / "workflows" / "wf_provider_blocked.json"
            record.parent.mkdir(parents=True, exist_ok=True)
            record.write_text(
                json.dumps(
                    {
                        "status": "completed",
                        "result": {
                            "status": "BLOCKED",
                            "blocker": "PROVIDER_BLOCKED:discovery:no valid result",
                        },
                    }
                ),
                encoding="utf-8",
            )

            recovered = adaptive_core.session_status(
                session_id=session["session_id"],
                root=state,
            )
            self.assertEqual(recovered["state"], "PLANNING")
            self.assertEqual(recovered["controller"]["planning"]["status"], "failed")
            self.assertIn(
                "PROVIDER_BLOCKED",
                recovered["controller"]["planning"]["retryable_failure"],
            )
            policy = adaptive_core.planning_compilation_policy(
                session["session_id"],
                state,
            )
            self.assertEqual(policy["planning_pass"], 1)

    def test_old_provider_blocked_terminal_session_reopens_on_resume(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("Resume old failure", str(repo), state)
            session_path = state / "sessions" / f"{session['session_id']}.json"
            payload = json.loads(session_path.read_text(encoding="utf-8"))
            payload["state"] = "BLOCKED"
            payload["controller"]["planning"] = {
                "kind": "planning",
                "status": "completed",
                "result_status": "BLOCKED",
                "planning_pass": 2,
                "protocol_version": adaptive_core.CONTROLLER_PROTOCOL_VERSION,
            }
            payload["checkpoints"].append(
                {
                    "from": "PLANNING",
                    "to": "BLOCKED",
                    "at": "2026-07-27T11:36:39+00:00",
                    "summary": "old provider failure",
                    "data": {"blocker": "PROVIDER_BLOCKED:discovery"},
                    "automatic": True,
                }
            )
            session_path.write_text(json.dumps(payload), encoding="utf-8")

            resumed = adaptive_core.start_session(
                "A replacement prompt must not replace the campaign",
                str(repo),
                state,
            )
            self.assertTrue(resumed["resumed"])
            self.assertEqual(resumed["session_id"], session["session_id"])
            self.assertEqual(resumed["state"], "PLANNING")
            self.assertEqual(resumed["controller"]["planning_pass"], 2)

    def test_inactive_running_workflow_is_released_for_same_session_retry(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("Release stale workflow", str(repo), state)
            script = state / "planning.js"
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text("return {}\n", encoding="utf-8")
            adaptive_core.register_compiled_workflow(
                session["session_id"],
                "planning",
                compilation_id="planning-stale",
                workflow_id="planning-stale",
                script_path=str(script),
                script_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                root=state,
            )
            transcript = state / "main.jsonl"
            adaptive_core.record_workflow_launch(
                working_directory=str(repo),
                script_path=str(script),
                transcript_path=str(transcript),
                run_id="wf_stale",
                root=state,
            )
            record = transcript.with_suffix("") / "workflows" / "wf_stale.json"
            record.parent.mkdir(parents=True, exist_ok=True)
            record.write_text(json.dumps({"status": "running"}), encoding="utf-8")
            os.utime(record, (1, 1))
            session_path = state / "sessions" / f"{session['session_id']}.json"
            payload = json.loads(session_path.read_text(encoding="utf-8"))
            payload["controller"]["planning"]["launched_at"] = "1970-01-01T00:00:01+00:00"
            payload["controller"]["planning"]["compiled_at"] = "1970-01-01T00:00:01+00:00"
            session_path.write_text(json.dumps(payload), encoding="utf-8")

            policy = adaptive_core.planning_compilation_policy(
                session["session_id"],
                state,
            )
            self.assertEqual(policy["planning_pass"], 1)
            status = adaptive_core.session_status(
                session_id=session["session_id"],
                root=state,
            )
            planning = status["controller"]["planning"]
            self.assertEqual(planning["status"], "failed")
            self.assertEqual(planning["runtime_status"], "stale")
            self.assertEqual(planning["retryable_failure"], "STALE_WORKFLOW")

    def test_blocked_router_session_never_locks_direct_work_by_transcript(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            unrelated_cwd = root / "controller-cwd"
            unrelated_cwd.mkdir()
            state = root / "state"
            session = adaptive_core.start_session("Keep recovery non-blocking", str(repo), state)
            script = state / "planning.js"
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text("return {}\n", encoding="utf-8")
            adaptive_core.register_compiled_workflow(
                session["session_id"],
                "planning",
                compilation_id="planning-blocked",
                workflow_id="planning-blocked",
                script_path=str(script),
                script_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                root=state,
            )
            transcript = state / "controller.jsonl"
            adaptive_core.bind_controller_transcript(
                session["session_id"],
                str(transcript),
                root=state,
            )
            adaptive_core.checkpoint_session(
                session["session_id"],
                "BLOCKED",
                "external blocker",
                {},
                state,
            )
            decision = adaptive_core.controller_tool_decision(
                {
                    "cwd": str(unrelated_cwd),
                    "transcript_path": str(transcript),
                    "tool_name": "Bash",
                    "tool_input": {"command": "codex exec implement"},
                },
                state,
            )
            self.assertTrue(decision["allow"])
            self.assertIn("never blocks ordinary Claude tools", decision["reason"])
            recovery = adaptive_core.recovery_context(
                str(unrelated_cwd),
                state,
                transcript_path=str(transcript),
            )
            self.assertIsNotNone(recovery)
            self.assertIn(session["session_id"], recovery)
            compacted = adaptive_core.record_compaction(
                working_directory=str(unrelated_cwd),
                transcript_path=str(transcript),
                trigger="manual",
                compact_summary="resume the bound controller",
                root=state,
            )
            self.assertIsNotNone(compacted)
            self.assertEqual(compacted["session_id"], session["session_id"])

    def test_old_planning_protocol_recompiles_in_same_session(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("upgrade planning", str(repo), state)
            script = state / "old-planning.js"
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text("return {}\n", encoding="utf-8")

            adaptive_core.register_compiled_workflow(
                session["session_id"],
                "planning",
                compilation_id="old-planning",
                workflow_id="old-planning",
                script_path=str(script),
                script_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                protocol_version=adaptive_core.CONTROLLER_PROTOCOL_VERSION - 1,
                root=state,
            )
            stale = adaptive_core.session_status(
                session_id=session["session_id"],
                root=state,
            )
            self.assertTrue(stale["controller"]["needs_recompile"])
            self.assertIn("older AI Router protocol", stale["recovery_directive"])
            self.assertIn("same session", stale["recovery_directive"])

            adaptive_core.register_compiled_workflow(
                session["session_id"],
                "planning",
                compilation_id="new-planning",
                workflow_id="new-planning",
                script_path=str(script),
                script_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                root=state,
            )
            current = adaptive_core.session_status(
                session_id=session["session_id"],
                root=state,
            )
            self.assertFalse(current["controller"]["needs_recompile"])

    def test_state_root_falls_back_to_claude_plugin_data_for_hooks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plugin_data = Path(directory) / "plugin-data"
            with mock.patch.dict(
                os.environ,
                {
                    "AI_ROUTER_STATE_DIR": "",
                    "CLAUDE_PLUGIN_DATA": str(plugin_data),
                },
                clear=False,
            ):
                self.assertEqual(adaptive_core._state_root(), plugin_data)

    def test_start_resumes_active_session_for_same_worktree(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"

            first = adaptive_core.start_session("Implement feature", str(repo), state)
            resumed = adaptive_core.start_session("A different prompt", str(repo), state)

            self.assertFalse(first["resumed"])
            self.assertTrue(resumed["resumed"])
            self.assertEqual(resumed["session_id"], first["session_id"])
            self.assertEqual(resumed["objective"], "Implement feature")
            self.assertEqual(resumed["state"], "INSPECTING")

    def test_checkpoint_enforces_state_machine_and_redacts_data(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("Investigate", str(repo), state)

            updated = adaptive_core.checkpoint_session(
                session["session_id"],
                "DISCOVERING",
                "Found Authorization: Bearer sk-example-secret-value",
                {"decision": "token=super-secret-value"},
                state,
            )
            self.assertEqual(updated["state"], "DISCOVERING")
            raw = (state / "sessions" / f"{session['session_id']}.json").read_text(encoding="utf-8")
            self.assertNotIn("sk-example-secret-value", raw)
            self.assertNotIn("super-secret-value", raw)

            with self.assertRaisesRegex(ValueError, "invalid session transition"):
                adaptive_core.checkpoint_session(session["session_id"], "VERIFIED", "", {}, state)

    def test_terminal_session_allows_new_session_in_same_worktree(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            first = adaptive_core.start_session("First", str(repo), state)
            adaptive_core.checkpoint_session(first["session_id"], "BLOCKED", "real blocker", {}, state)
            second = adaptive_core.start_session("Second", str(repo), state)
            self.assertNotEqual(first["session_id"], second["session_id"])
            self.assertFalse(second["resumed"])

    def test_execution_checkpoint_holds_and_releases_one_worktree_lease(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("Build", str(repo), state)
            complete_planning_contract(session, repo, state)
            adaptive_core.checkpoint_session(
                session["session_id"], "READY_FOR_APPROVAL", "plan prepared", {}, state
            )
            register_execution_contract(session, state)
            adaptive_core.checkpoint_session(
                session["session_id"], "EXECUTING", "workflow compiled", {}, state
            )
            leases = list((state / "leases").glob("*.workflow.json"))
            self.assertEqual(len(leases), 1)
            lease = json.loads(leases[0].read_text(encoding="utf-8"))
            self.assertEqual(lease["session_id"], session["session_id"])

            adaptive_core.checkpoint_session(
                session["session_id"], "AWAITING_SCOPE_APPROVAL", "scope amendment required", {}, state
            )
            self.assertEqual(list((state / "leases").glob("*.workflow.json")), [])

    def test_complex_planning_can_grill_ask_and_resume_before_critique(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("Design a risky migration", str(repo), state)
            adaptive_core.checkpoint_session(
                session["session_id"], "PLANNING", "soft planning", {}, state
            )
            adaptive_core.checkpoint_session(
                session["session_id"], "CRITIQUING", "soft criticism", {}, state
            )
            with self.assertRaisesRegex(ValueError, "prepared plan"):
                adaptive_core.checkpoint_session(
                    session["session_id"], "READY_FOR_APPROVAL", "soft prompt only", {}, state
                )
            complete_planning_contract(session, repo, state)
            updated = adaptive_core.checkpoint_session(
                session["session_id"], "READY_FOR_APPROVAL", "registered plan ready", {}, state
            )
            self.assertEqual(updated["state"], "READY_FOR_APPROVAL")

    def test_registered_route_plan_loads_exact_native_workflow_result(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("Prepare without retranscription", str(repo), state)
            expected = {"workflow_id": "bound-plan", "commands": ["printf 'hello\\n'"]}
            complete_planning_contract(session, repo, state, expected)
            self.assertEqual(
                adaptive_core.registered_route_plan(session["session_id"], state),
                expected,
            )

            session_path = state / "sessions" / f"{session['session_id']}.json"
            payload = json.loads(session_path.read_text(encoding="utf-8"))
            payload["controller"]["planning"]["result_plan_digest"] = "0" * 64
            session_path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "digest changed"):
                adaptive_core.registered_route_plan(session["session_id"], state)

    def test_controller_gate_is_non_blocking_except_for_registered_router_actions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("Build visibly", str(repo), state)
            main_hook = {
                "cwd": str(repo),
                "transcript_path": str(root / "main.jsonl"),
                "tool_name": "Bash",
                "tool_input": {"command": "codex exec 'implement it'"},
            }
            direct = adaptive_core.controller_tool_decision(main_hook, state)
            self.assertTrue(direct["allow"])
            self.assertIn("never blocks ordinary Claude tools", direct["reason"])

            inline = adaptive_core.controller_tool_decision(
                {**main_hook, "tool_name": "Workflow", "tool_input": {"script": "return {}"}},
                state,
            )
            self.assertTrue(inline["allow"])
            self.assertIn("does not monopolize Workflow", inline["reason"])

            unregistered_delegate = adaptive_core.controller_tool_decision(
                {
                    **main_hook,
                    "tool_name": "mcp__plugin_ai-router_ai-router__delegate",
                    "tool_input": {
                        "workflow_id": "unregistered",
                        "task_id": "planner",
                        "role": "planner",
                        "route": "corporate-pro",
                        "profile": "review",
                        "working_directory": str(repo),
                        "prompt": "Plan the task.",
                    },
                },
                state,
            )
            self.assertFalse(unregistered_delegate["allow"])

            subagent = adaptive_core.controller_tool_decision(
                {
                    **main_hook,
                    "transcript_path": str(root / "main" / "subagents" / "workflows" / "agent.jsonl"),
                },
                state,
            )
            self.assertTrue(subagent["allow"])

            script = state / "planning.js"
            script.write_text("return {}\n", encoding="utf-8")
            adaptive_core.register_compiled_workflow(
                session["session_id"],
                "planning",
                compilation_id="planning-gate",
                workflow_id="planning-gate",
                script_path=str(script),
                script_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                root=state,
            )
            registered_delegate = adaptive_core.controller_tool_decision(
                {
                    **main_hook,
                    "tool_name": "mcp__plugin_ai-router_ai-router__delegate",
                    "tool_input": {
                        "workflow_id": "planning-gate",
                        "task_id": "planner",
                        "role": "planner",
                        "route": "corporate-pro",
                        "profile": "review",
                        "working_directory": str(repo),
                        "prompt": "Plan the task.",
                    },
                },
                state,
            )
            self.assertTrue(registered_delegate["allow"])
            wrong_worktree_delegate = adaptive_core.controller_tool_decision(
                {
                    **main_hook,
                    "tool_name": "mcp__plugin_ai-router_ai-router__delegate",
                    "tool_input": {
                        **registered_delegate,
                        "workflow_id": "planning-gate",
                        "task_id": "planner",
                        "role": "planner",
                        "route": "corporate-pro",
                        "profile": "review",
                        "working_directory": str(root),
                        "prompt": "Plan the task.",
                    },
                },
                state,
            )
            self.assertFalse(wrong_worktree_delegate["allow"])
            registered = adaptive_core.controller_tool_decision(
                {
                    **main_hook,
                    "tool_name": "Workflow",
                    "tool_input": {"scriptPath": str(script)},
                },
                state,
            )
            self.assertTrue(registered["allow"])
            auto_mode = adaptive_core.controller_tool_decision(
                {
                    **main_hook,
                    "permission_mode": "auto",
                    "tool_name": "Workflow",
                    "tool_input": {"scriptPath": str(script)},
                },
                state,
            )
            self.assertFalse(auto_mode["allow"])
            self.assertIn("did not launch", auto_mode["reason"])
            self.assertIn("same registered scriptPath", auto_mode["reason"])
            script.write_text("tampered\n", encoding="utf-8")
            tampered = adaptive_core.controller_tool_decision(
                {
                    **main_hook,
                    "tool_name": "Workflow",
                    "tool_input": {"scriptPath": str(script)},
                },
                state,
            )
            self.assertFalse(tampered["allow"])
            self.assertIn("digest changed", tampered["reason"])

    def test_compaction_recovery_restores_exact_controller_action(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("Long task", str(repo), state)
            recorded = adaptive_core.record_compaction(
                working_directory=str(repo),
                trigger="manual",
                compact_summary="secret-free compact summary",
                root=state,
            )
            self.assertEqual(recorded["session_id"], session["session_id"])
            context = adaptive_core.recovery_context(str(repo), state)
            self.assertIn(session["session_id"], context)
            self.assertIn("Compile and launch a registered Planning Workflow", context)

    def test_controller_gate_allows_exact_registered_execution_delegate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("Execute visibly", str(repo), state)
            complete_planning_contract(session, repo, state)
            adaptive_core.checkpoint_session(
                session["session_id"],
                "READY_FOR_APPROVAL",
                "registered plan ready",
                {},
                state,
            )
            register_execution_contract(session, state)

            decision = adaptive_core.controller_tool_decision(
                {
                    "cwd": str(repo),
                    "transcript_path": str(root / "main.jsonl"),
                    "tool_name": "mcp__plugin_ai-router_ai-router__delegate",
                    "tool_input": {
                        "workflow_id": "bound-plan",
                        "task_id": "task-1",
                        "role": "worker",
                        "route": "minimax",
                        "profile": "build",
                        "working_directory": str(repo),
                        "prompt": "Implement the bounded task.",
                    },
                },
                state,
            )
            self.assertTrue(decision["allow"])
            self.assertIn("registered execution", decision["reason"])

    def test_controller_gate_never_blocks_ordinary_tools_by_tool_use_id(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            state = root / "state"
            session = adaptive_core.start_session("Execute natively", str(repo), state)
            complete_planning_contract(session, repo, state)
            adaptive_core.checkpoint_session(
                session["session_id"],
                "READY_FOR_APPROVAL",
                "registered plan ready",
                {},
                state,
            )
            register_execution_contract(session, state)
            transcript = root / "main.jsonl"
            adaptive_core.record_workflow_launch(
                working_directory=str(repo),
                script_path=str(state / "compiled-execution.js"),
                transcript_path=str(transcript),
                run_id="wf_execution",
                root=state,
            )
            agent_directory = (
                transcript.with_suffix("")
                / "subagents"
                / "workflows"
                / "wf_execution"
            )
            agent_directory.mkdir(parents=True)
            (agent_directory / "agent-calibrator.jsonl").write_text(
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "content": [
                                {
                                    "type": "tool_use",
                                    "id": "toolu_registered_agent_123",
                                    "name": "Bash",
                                }
                            ]
                        },
                    },
                    separators=(",", ":"),
                ),
                encoding="utf-8",
            )
            main_hook = {
                "cwd": str(repo),
                "transcript_path": str(transcript),
                "tool_name": "Bash",
                "tool_input": {"command": "git status --short"},
            }
            registered_agent = adaptive_core.controller_tool_decision(
                {**main_hook, "tool_use_id": "toolu_registered_agent_123"},
                state,
            )
            self.assertTrue(registered_agent["allow"])
            self.assertIn(
                "never blocks ordinary Claude tools",
                registered_agent["reason"],
            )

            unregistered_main = adaptive_core.controller_tool_decision(
                {**main_hook, "tool_use_id": "toolu_unregistered_main_123"},
                state,
            )
            self.assertTrue(unregistered_main["allow"])
            self.assertIn(
                "never blocks ordinary Claude tools",
                unregistered_main["reason"],
            )


class WorkspaceInspectionTests(unittest.TestCase):
    def test_fingerprint_changes_with_tracked_content(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            init_repo(repo)
            before = adaptive_core.workspace_fingerprint(repo)
            (repo / "tracked.txt").write_text("changed\n", encoding="utf-8")
            after = adaptive_core.workspace_fingerprint(repo)
            self.assertNotEqual(before, after)

    def test_inspection_detects_candidate_commands_without_running_them(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            init_repo(repo)
            (repo / "package.json").write_text(
                json.dumps({"scripts": {"test": "vitest", "lint": "eslint .", "build": "vite build"}}),
                encoding="utf-8",
            )
            result = adaptive_core.inspect_workspace(
                str(repo),
                repo / ".router-state",
            )
            commands = {item["command"] for item in result["candidate_checks"]}
            self.assertIn("npm run test", commands)
            self.assertIn("npm run lint", commands)
            self.assertIn("npm run build", commands)
            self.assertEqual(result["working_directory"], str(repo.resolve()))
            self.assertTrue(result["head"])

    def test_repository_context_resolves_root_nested_and_referenced_rules(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            init_repo(repo)
            (repo / "AGENTS.md").write_text(
                "Root rules\n@docs/workflow.md\n",
                encoding="utf-8",
            )
            (repo / "CLAUDE.md").write_text("Claude root rules\n", encoding="utf-8")
            (repo / "docs").mkdir()
            (repo / "docs" / "workflow.md").write_text(
                "Mandatory workflow\n",
                encoding="utf-8",
            )
            (repo / "src").mkdir()
            (repo / "src" / "AGENTS.md").write_text(
                "Nested source rules\n",
                encoding="utf-8",
            )
            (repo / "src" / "CONTEXT.md").write_text(
                "Source architecture context\n",
                encoding="utf-8",
            )
            (repo / "src" / "lib.rs").write_text("pub fn value() {}\n", encoding="utf-8")

            contract = adaptive_core.resolve_repository_context(
                repo,
                ["src/lib.rs"],
                architecture_contract={"invariants": ["source owns value"]},
            )

            self.assertEqual(contract["schema_version"], 1)
            self.assertFalse(contract["rules_absent"])
            self.assertEqual(contract["target_paths"], ["src/lib.rs"])
            self.assertEqual(
                [source["path"] for source in contract["sources"]],
                [
                    "AGENTS.md",
                    "CLAUDE.md",
                    "docs/workflow.md",
                    "src/AGENTS.md",
                    "src/CONTEXT.md",
                ],
            )
            self.assertEqual(contract["sources"][-1]["scope"], "src")
            self.assertTrue(contract["architecture_contract_digest"])
            adaptive_core.validate_repository_context(contract)

    def test_repository_context_rejects_stale_rule_digest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            init_repo(repo)
            rule = repo / "AGENTS.md"
            rule.write_text("First rule\n", encoding="utf-8")
            contract = adaptive_core.resolve_repository_context(repo, ["."])
            rule.write_text("Changed rule\n", encoding="utf-8")

            with self.assertRaisesRegex(
                ValueError,
                "mandatory repository rule changed after planning",
            ):
                adaptive_core.validate_repository_context(contract)

    def test_inspection_returns_bounded_reference_and_hydrates_exact_context(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            init_repo(repo)
            (repo / "AGENTS.md").write_text("Never use unwrap\n", encoding="utf-8")
            (repo / "crate").mkdir()
            (repo / "crate" / "AGENTS.md").write_text(
                "Run crate checks\n",
                encoding="utf-8",
            )

            state = repo / ".router-state"
            result = adaptive_core.inspect_workspace(str(repo), state)
            self.assertNotIn("repository_context", result)
            self.assertNotIn(
                "Never use unwrap",
                json.dumps(result, ensure_ascii=False),
            )
            self.assertLess(len(json.dumps(result).encode("utf-8")), 64_000)

            hydrated = adaptive_core.hydrate_inspection_repository_context(
                result,
                state,
            )
            context = hydrated["repository_context"]

            self.assertEqual(context["source_count"], 2)
            self.assertIn(
                "Never use unwrap",
                "\n".join(source["content"] for source in context["sources"]),
            )
            adaptive_core.validate_repository_context(context)

    def test_large_descendant_rules_do_not_expand_inspection_tool_result(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            for index in range(27):
                scope = repo / f"crate-{index:02d}"
                scope.mkdir()
                (scope / "AGENTS.md").write_text(
                    f"Scoped rule {index}\n" + ("x" * 10_000),
                    encoding="utf-8",
                )

            state = root / "state"
            result = adaptive_core.inspect_workspace(str(repo), state)
            encoded = json.dumps(result, ensure_ascii=False).encode("utf-8")

            self.assertEqual(result["repository_context_ref"]["source_count"], 27)
            self.assertGreater(result["repository_context_ref"]["rule_bytes"], 270_000)
            self.assertLess(len(encoded), 64_000)
            hydrated = adaptive_core.hydrate_inspection_repository_context(
                result,
                state,
            )
            self.assertEqual(
                hydrated["repository_context"]["source_count"],
                27,
            )


class CheckRunnerTests(unittest.TestCase):
    def test_check_suite_runs_in_order_and_stops_at_first_failure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            result = adaptive_core.run_check_suite(
                checks=[
                    {"command": "test -f tracked.txt"},
                    {"command": "test -f missing.txt"},
                    {"command": "exit 0"},
                ],
                working_directory=str(repo),
                level="targeted",
                workflow_id="suite-workflow",
                task_id="suite-task",
                root=root / "state",
            )
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["checks_requested"], 3)
            self.assertEqual(result["checks_completed"], 2)
            self.assertEqual(len(result["results"]), 2)
            self.assertEqual(result["first_non_green"]["command"], "test -f missing.txt")

    def test_successful_check_records_stable_structured_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            result = adaptive_core.run_check(
                command="test -f tracked.txt",
                working_directory=str(repo),
                level="targeted",
                workflow_id="workflow-1",
                task_id="task-1",
                state_root=root / "state",
            )
            self.assertEqual(result["status"], "PASS")
            self.assertEqual(result["return_code"], 0)
            self.assertFalse(result["workspace_changed"])
            self.assertEqual(result["attempts"], 1)
            log_path = Path(result["log_path"])
            self.assertTrue(log_path.is_file())
            self.assertEqual(stat.S_IMODE(log_path.stat().st_mode), 0o600)

    def test_failure_runs_one_explicit_rerun_and_redacts_logs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            result = adaptive_core.run_check(
                command="printf 'Authorization: Bearer sk-example-secret-value\\n' >&2; exit 7",
                rerun_command="printf 'same assertion failed\\n' >&2; exit 7",
                working_directory=str(repo),
                level="targeted",
                workflow_id="workflow-1",
                task_id="task-1",
                state_root=root / "state",
            )
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["attempts"], 2)
            self.assertTrue(result["rerun_performed"])
            self.assertTrue(result["failure_signature"])
            payload = json.dumps(result)
            self.assertNotIn("sk-example-secret-value", payload)
            self.assertNotIn("sk-example-secret-value", Path(result["log_path"]).read_text(encoding="utf-8"))

    def test_source_change_during_check_invalidates_result(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            result = adaptive_core.run_check(
                command="printf 'mutated\\n' >> tracked.txt",
                working_directory=str(repo),
                level="affected",
                workflow_id="workflow-1",
                task_id="task-1",
                state_root=root / "state",
            )
            self.assertEqual(result["status"], "STALE")
            self.assertTrue(result["workspace_changed"])

    def test_dangerous_or_secret_reading_commands_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            init_repo(repo)
            for command in (
                "git reset --hard",
                "rm -rf build",
                "sed -n '1p' .env",
                "sed -n '1p' /tmp/project/.env.production",
            ):
                with self.subTest(command=command):
                    with self.assertRaisesRegex(ValueError, "forbidden"):
                        adaptive_core.run_check(
                            command=command,
                            working_directory=str(repo),
                            level="targeted",
                            workflow_id="workflow-1",
                            task_id="task-1",
                            state_root=repo / "state",
                        )

    def test_check_environment_does_not_expose_secret_values(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            init_repo(repo)
            secret = "unique-environment-secret-12345"
            with mock.patch.dict(os.environ, {"AI_ROUTER_TEST_API_TOKEN": secret}):
                result = adaptive_core.run_check(
                    command="printf '%s' \"$AI_ROUTER_TEST_API_TOKEN\"",
                    working_directory=str(repo),
                    level="targeted",
                    workflow_id="workflow-1",
                    task_id="task-1",
                    state_root=root / "state",
                )
            self.assertEqual(result["status"], "PASS")
            self.assertNotIn(secret, json.dumps(result))
            self.assertNotIn(secret, Path(result["log_path"]).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
