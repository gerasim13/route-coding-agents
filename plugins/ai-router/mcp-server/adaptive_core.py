from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None


SESSION_STATES = {
    "INSPECTING",
    "DISCOVERING",
    "AWAITING_USER_DECISION",
    "PLANNING",
    "GRILLING",
    "CRITIQUING",
    "CONTRACT_LOCKED",
    "ARCHITECTURE_AMENDMENT_REQUIRED",
    "READY_FOR_APPROVAL",
    "EXECUTING",
    "AWAITING_SCOPE_APPROVAL",
    "VERIFIED",
    "BLOCKED",
}
TERMINAL_STATES = {"VERIFIED", "BLOCKED"}
ACTIVE_STATES = SESSION_STATES.difference(TERMINAL_STATES)
PLANNING_STATES = {
    "INSPECTING",
    "DISCOVERING",
    "AWAITING_USER_DECISION",
    "PLANNING",
    "GRILLING",
    "CRITIQUING",
    "CONTRACT_LOCKED",
    "ARCHITECTURE_AMENDMENT_REQUIRED",
}
TRANSITIONS = {
    "INSPECTING": {"DISCOVERING", "PLANNING", "BLOCKED"},
    "DISCOVERING": {"AWAITING_USER_DECISION", "PLANNING", "BLOCKED"},
    "AWAITING_USER_DECISION": {"DISCOVERING", "GRILLING", "PLANNING", "BLOCKED"},
    "PLANNING": {"GRILLING", "CRITIQUING", "BLOCKED"},
    "GRILLING": {"AWAITING_USER_DECISION", "PLANNING", "CRITIQUING", "BLOCKED"},
    "CRITIQUING": {"PLANNING", "READY_FOR_APPROVAL", "BLOCKED"},
    "CONTRACT_LOCKED": {"PLANNING", "BLOCKED"},
    "ARCHITECTURE_AMENDMENT_REQUIRED": {"PLANNING", "BLOCKED"},
    "READY_FOR_APPROVAL": {"EXECUTING", "BLOCKED"},
    "EXECUTING": {
        "CONTRACT_LOCKED",
        "ARCHITECTURE_AMENDMENT_REQUIRED",
        "AWAITING_SCOPE_APPROVAL",
        "VERIFIED",
        "BLOCKED",
    },
    "AWAITING_SCOPE_APPROVAL": {"PLANNING", "EXECUTING", "BLOCKED"},
    "VERIFIED": set(),
    "BLOCKED": set(),
}
CHECK_LEVELS = {"targeted", "affected", "regression"}
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
SENSITIVE_PATH_RE = re.compile(
    r"(^|/)(?:\.env(?:\.[^/]*)?|[^/]*(?:credential|secret)[^/]*)($|/)",
    re.IGNORECASE,
)
PROTECTED_COMMAND_PATH_RE = re.compile(
    r"(?:^|[\s'\"=])(?:[^\s'\";&|]*/)?(?:"
    r"\.env(?:\.[A-Za-z0-9_.-]+)?|"
    r"(?:credentials?|secrets?)(?:\.[A-Za-z0-9_.-]+)?"
    r")(?:$|[\s'\";|&])",
    re.IGNORECASE,
)
SENSITIVE_ENV_NAME_RE = re.compile(
    r"(?:^|_)(?:api_?key|auth|cookie|credential|key|pass(?:word)?|secret|token)(?:_|$)",
    re.IGNORECASE,
)
FORBIDDEN_CHECK_RE = re.compile(
    r"(?:"
    r"\brm\s+-[A-Za-z]*r[A-Za-z]*f\b|"
    r"\bgit\s+(?:reset|clean|checkout|restore|stash|commit|push|merge|rebase)\b|"
    r"\b(?:sudo|shutdown|reboot|mkfs)\b"
    r")",
    re.IGNORECASE,
)
REDACTIONS: list[tuple[re.Pattern[str], bool]] = [
    (re.compile(r"(?i)(authorization\s*:\s*bearer\s+)[^\s\"']+"), True),
    (re.compile(r"(?i)\bsk-[A-Za-z0-9_-]{8,}\b"), False),
    (re.compile(r"(?i)\bAIza[A-Za-z0-9_-]{8,}\b"), False),
    (re.compile(r"(?i)\b((?:api[_-]?key|token|password|secret)\s*[=:]\s*)[^\s\"']+"), True),
]
GENERATED_DIRS = {
    ".git",
    ".gradle",
    ".pytest_cache",
    ".swiftpm",
    "build",
    "dist",
    "node_modules",
    "target",
}
CONTROLLER_MODE = "non-blocking-workflow"
CONTROLLER_PROTOCOL_VERSION = 13
MAX_PLANNING_PASSES = 2
WORKFLOW_STALE_AFTER_SECONDS = 15 * 60
RETRYABLE_WORKFLOW_BLOCKER_PREFIXES = (
    "CONTEXT_OVERFLOW",
    "CONTEXT_TOO_LARGE",
    "MODEL_UNAVAILABLE",
    "NATIVE_AGENT_OUTPUT_MISSING",
    "PROVIDER_BLOCKED",
    "PROVIDER_UNAVAILABLE",
    "STALE_WORKFLOW",
)
ROUTER_MCP_PREFIX = "mcp__plugin_ai-router_ai-router__"

REPOSITORY_RULE_NAMES = ("AGENTS.md", "CLAUDE.md", "CONTEXT.md")
MAX_REPOSITORY_RULE_BYTES = 262_144
MAX_REPOSITORY_CONTEXT_BYTES = 1_048_576
REPOSITORY_CONTEXT_ARTIFACT_VERSION = 2
RULE_REFERENCE_RE = re.compile(
    r"(?m)(?:^|[\s(])@(?P<at>/[^\s)]+\.md|[A-Za-z0-9_./-]+\.md)"
    r"|(?:^|[\s])\((?P<link>[^)\s]+\.md)\)"
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _state_root(root: Path | None = None) -> Path:
    if root is None:
        configured = os.environ.get("AI_ROUTER_STATE_DIR", "")
        if not configured or "${" in configured:
            configured = os.environ.get("CLAUDE_PLUGIN_DATA", "")
        if not configured or "${" in configured:
            configured = str(Path.home() / ".local" / "state" / "ai-router")
        root = Path(configured).expanduser()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        root.chmod(0o700)
    except OSError:
        pass
    return root


def _atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def json_digest(value: Any) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def redact_text(value: str, *, limit: int | None = None) -> str:
    redacted = value
    for pattern, preserve_prefix in REDACTIONS:
        replacement = (lambda match: f"{match.group(1)}[REDACTED]") if preserve_prefix else "[REDACTED]"
        redacted = pattern.sub(replacement, redacted)
    if limit is not None and len(redacted) > limit:
        return redacted[: limit // 2] + "\n...[TRUNCATED]...\n" + redacted[-limit // 2 :]
    return redacted


def _sanitize_json(value: Any, *, depth: int = 0) -> Any:
    if depth > 8:
        return "[TRUNCATED]"
    if isinstance(value, str):
        return redact_text(value, limit=20_000)
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in list(value.items())[:200]:
            safe_key = redact_text(str(key), limit=200)
            result[safe_key] = _sanitize_json(item, depth=depth + 1)
        return result
    if isinstance(value, list):
        return [_sanitize_json(item, depth=depth + 1) for item in value[:500]]
    if isinstance(value, (bool, int, float)) or value is None:
        return value
    return redact_text(str(value), limit=2_000)


def _git(path: Path, *arguments: str, timeout: int = 30) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(path), *arguments],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
        timeout=timeout,
    )


def _git_text(path: Path, *arguments: str) -> str:
    completed = _git(path, *arguments)
    if completed.returncode != 0:
        return ""
    return completed.stdout.decode("utf-8", errors="replace").strip()


def _worktree_identity(working_directory: str | Path) -> dict[str, str]:
    path = Path(working_directory).expanduser().resolve()
    if not path.is_dir():
        raise ValueError("working_directory must be an existing directory")
    top_level = _git_text(path, "rev-parse", "--show-toplevel")
    canonical = Path(top_level).resolve() if top_level else path
    common_dir = _git_text(canonical, "rev-parse", "--git-common-dir")
    if common_dir:
        common_path = Path(common_dir)
        if not common_path.is_absolute():
            common_path = (canonical / common_path).resolve()
        common_dir = str(common_path)
    branch = _git_text(canonical, "branch", "--show-current")
    head = _git_text(canonical, "rev-parse", "HEAD")
    return {
        "working_directory": str(path),
        "worktree": str(canonical),
        "git_common_directory": common_dir,
        "branch": branch,
        "head": head,
    }


def _is_generated_path(relative: str) -> bool:
    parts = Path(relative).parts
    return any(part in GENERATED_DIRS for part in parts)


def workspace_fingerprint(working_directory: str | Path) -> str:
    identity = _worktree_identity(working_directory)
    root = Path(identity["worktree"])
    hasher = hashlib.sha256()
    hasher.update(json.dumps(identity, sort_keys=True).encode("utf-8"))
    if identity["head"]:
        for arguments in (
            ("diff", "--binary", "--no-ext-diff"),
            ("diff", "--cached", "--binary", "--no-ext-diff"),
        ):
            completed = _git(root, *arguments, timeout=120)
            hasher.update(completed.stdout)
            hasher.update(completed.stderr)
        untracked = _git(root, "ls-files", "--others", "--exclude-standard", "-z", timeout=60)
        for raw_path in sorted(item for item in untracked.stdout.split(b"\0") if item):
            relative = raw_path.decode("utf-8", errors="replace")
            if _is_generated_path(relative) or SENSITIVE_PATH_RE.search(relative):
                continue
            file_path = root / relative
            try:
                metadata = file_path.stat()
            except OSError:
                continue
            hasher.update(relative.encode("utf-8"))
            hasher.update(f"{metadata.st_size}:{metadata.st_mtime_ns}".encode("ascii"))
            if file_path.is_file() and metadata.st_size <= 1_000_000:
                try:
                    hasher.update(file_path.read_bytes())
                except OSError:
                    pass
    else:
        for file_path in sorted(root.rglob("*")):
            if not file_path.is_file():
                continue
            relative = str(file_path.relative_to(root))
            if _is_generated_path(relative) or SENSITIVE_PATH_RE.search(relative):
                continue
            metadata = file_path.stat()
            hasher.update(relative.encode("utf-8"))
            hasher.update(f"{metadata.st_size}:{metadata.st_mtime_ns}".encode("ascii"))
    return hasher.hexdigest()


def _path_is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True


def _safe_rule_reference(path: Path, worktree: Path) -> bool:
    if path.suffix.lower() != ".md" or SENSITIVE_PATH_RE.search(str(path)):
        return False
    if _path_is_within(path, worktree):
        return True
    home = Path.home().resolve()
    return any(
        _path_is_within(path, allowed)
        for allowed in (home / ".codex", home / ".claude")
    )


def _rule_scope(path: Path, worktree: Path, inherited_scope: str = ".") -> str:
    if not _path_is_within(path, worktree):
        return inherited_scope
    relative_parent = path.parent.relative_to(worktree)
    value = relative_parent.as_posix()
    return value if value != "." else "."


def _instruction_directories(worktree: Path, target: Path) -> list[Path]:
    directory = target if target.is_dir() else target.parent
    if not target.exists() and not target.suffix:
        directory = target
    if not _path_is_within(directory, worktree):
        raise ValueError(f"repository context target escapes the worktree: {target}")
    directories: list[Path] = []
    current = directory
    while _path_is_within(current, worktree):
        directories.append(current)
        if current == worktree:
            break
        current = current.parent
    return list(reversed(directories))


def _referenced_rule_paths(source: Path, content: str, worktree: Path) -> list[Path]:
    references: list[Path] = []
    for match in RULE_REFERENCE_RE.finditer(content):
        raw = match.group("at") or match.group("link")
        if not raw or "://" in raw:
            continue
        raw = raw.split("#", 1)[0]
        candidate = Path(raw).expanduser()
        if not candidate.is_absolute():
            candidate = source.parent / candidate
        try:
            candidate = candidate.resolve()
        except OSError:
            continue
        if candidate.is_file() and _safe_rule_reference(candidate, worktree):
            references.append(candidate)
    return references


def _repository_context_manifest_payload(
    *,
    worktree: Path,
    target_paths: list[str],
    sources: list[dict[str, Any]],
    architecture_contract_digest: str | None,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "worktree": str(worktree),
        "target_paths": target_paths,
        "architecture_contract_digest": architecture_contract_digest,
        "sources": [
            {
                "path": source["path"],
                "scope": source["scope"],
                "precedence": source["precedence"],
                "sha256": source["sha256"],
            }
            for source in sources
        ],
    }


def resolve_repository_context(
    working_directory: str | Path,
    allowed_paths: list[str] | None = None,
    *,
    include_descendants: bool = False,
    architecture_contract: dict[str, Any] | None = None,
) -> dict[str, Any]:
    identity = _worktree_identity(working_directory)
    worktree = Path(identity["worktree"]).resolve()
    requested = allowed_paths or ["."]
    target_paths: list[str] = []
    candidates: list[tuple[Path, str, int]] = []

    for raw in requested:
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("repository context paths must be non-empty strings")
        relative = Path(raw)
        if relative.is_absolute():
            raise ValueError(f"repository context path must be relative: {raw}")
        target = (worktree / relative).resolve()
        if not _path_is_within(target, worktree):
            raise ValueError(f"repository context path escapes the worktree: {raw}")
        normalized = target.relative_to(worktree).as_posix()
        target_paths.append(normalized if normalized != "." else ".")
        for directory in _instruction_directories(worktree, target):
            depth = len(directory.relative_to(worktree).parts)
            for name in REPOSITORY_RULE_NAMES:
                candidate = directory / name
                if candidate.is_file():
                    candidates.append(
                        (candidate.resolve(), _rule_scope(candidate, worktree), depth)
                    )

    if include_descendants:
        for name in REPOSITORY_RULE_NAMES:
            for candidate in worktree.rglob(name):
                relative = candidate.relative_to(worktree).as_posix()
                if _is_generated_path(relative) or SENSITIVE_PATH_RE.search(relative):
                    continue
                depth = len(candidate.parent.relative_to(worktree).parts)
                candidates.append(
                    (candidate.resolve(), _rule_scope(candidate, worktree), depth)
                )

    queue = sorted(
        candidates,
        key=lambda item: (item[2], item[0].as_posix()),
    )
    sources: list[dict[str, Any]] = []
    seen: set[Path] = set()
    total_bytes = 0
    while queue:
        path, inherited_scope, precedence = queue.pop(0)
        if path in seen:
            continue
        seen.add(path)
        try:
            raw = path.read_bytes()
        except OSError as error:
            raise ValueError(f"mandatory repository rule is unreadable: {path}") from error
        if len(raw) > MAX_REPOSITORY_RULE_BYTES:
            raise ValueError(f"mandatory repository rule is too large: {path}")
        total_bytes += len(raw)
        if total_bytes > MAX_REPOSITORY_CONTEXT_BYTES:
            raise ValueError("applicable repository rules exceed the context safety limit")
        decoded = raw.decode("utf-8", errors="replace")
        content = redact_text(decoded)
        scope = _rule_scope(path, worktree, inherited_scope)
        display_path = (
            path.relative_to(worktree).as_posix()
            if _path_is_within(path, worktree)
            else str(path)
        )
        source = {
            "path": display_path,
            "absolute_path": str(path),
            "scope": scope,
            "precedence": precedence,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "content": content,
        }
        sources.append(source)
        for referenced in _referenced_rule_paths(path, decoded, worktree):
            queue.append((referenced, scope, precedence + 1))

    sources.sort(key=lambda item: (item["precedence"], item["path"]))
    architecture_digest = (
        json_digest(architecture_contract)
        if isinstance(architecture_contract, dict)
        else None
    )
    manifest_payload = _repository_context_manifest_payload(
        worktree=worktree,
        target_paths=sorted(set(target_paths)),
        sources=sources,
        architecture_contract_digest=architecture_digest,
    )
    manifest_digest = json_digest(manifest_payload)
    return {
        **manifest_payload,
        "manifest_digest": manifest_digest,
        "source_count": len(sources),
        "sources": sources,
        "rules_absent": not sources,
    }


def validate_repository_context(contract: Any) -> dict[str, Any]:
    if not isinstance(contract, dict) or contract.get("schema_version") != 1:
        raise ValueError("repository context contract is missing or invalid")
    worktree_raw = contract.get("worktree")
    if not isinstance(worktree_raw, str):
        raise ValueError("repository context worktree is missing")
    worktree = Path(worktree_raw).resolve()
    sources = contract.get("sources")
    if not isinstance(sources, list):
        raise ValueError("repository context sources must be an array")
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError("repository context source is invalid")
        absolute = source.get("absolute_path")
        expected = source.get("sha256")
        if not isinstance(absolute, str) or not isinstance(expected, str):
            raise ValueError("repository context source digest is missing")
        path = Path(absolute).resolve()
        try:
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError as error:
            raise ValueError(f"mandatory repository rule is unavailable: {path}") from error
        if actual != expected:
            raise ValueError(f"mandatory repository rule changed after planning: {path}")
    manifest_payload = _repository_context_manifest_payload(
        worktree=worktree,
        target_paths=list(contract.get("target_paths") or []),
        sources=sources,
        architecture_contract_digest=contract.get("architecture_contract_digest"),
    )
    if json_digest(manifest_payload) != contract.get("manifest_digest"):
        raise ValueError("repository context manifest digest does not match")
    return contract


def persist_repository_context(
    contract: dict[str, Any],
    root: Path | None = None,
) -> dict[str, Any]:
    validated = validate_repository_context(contract)
    state = _state_root(root)
    artifact_id = str(validated["manifest_digest"])
    _atomic_json(
        state / "repository-context" / f"{artifact_id}.json",
        {
            "schema_version": REPOSITORY_CONTEXT_ARTIFACT_VERSION,
            "artifact_id": artifact_id,
            "repository_context": validated,
        },
    )
    rule_bytes = sum(
        len(str(source.get("content") or "").encode("utf-8"))
        for source in validated["sources"]
    )
    return {
        "schema_version": REPOSITORY_CONTEXT_ARTIFACT_VERSION,
        "artifact_id": artifact_id,
        "manifest_digest": validated["manifest_digest"],
        "source_count": len(validated["sources"]),
        "rule_bytes": rule_bytes,
        "estimated_rule_tokens": (rule_bytes + 2) // 3,
        "rules_absent": not validated["sources"],
        "sources": [
            {
                "path": source["path"],
                "scope": source["scope"],
                "precedence": source["precedence"],
                "sha256": source["sha256"],
            }
            for source in validated["sources"]
        ],
    }


def load_repository_context(
    reference: dict[str, Any],
    root: Path | None = None,
) -> dict[str, Any]:
    if (
        not isinstance(reference, dict)
        or reference.get("schema_version") != REPOSITORY_CONTEXT_ARTIFACT_VERSION
    ):
        raise ValueError("repository context reference is missing or invalid")
    artifact_id = reference.get("artifact_id")
    if not isinstance(artifact_id, str) or not re.fullmatch(r"[a-f0-9]{64}", artifact_id):
        raise ValueError("repository context artifact id is invalid")
    artifact_path = _state_root(root) / "repository-context" / f"{artifact_id}.json"
    try:
        artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("repository context artifact is unavailable") from error
    if (
        artifact.get("schema_version") != REPOSITORY_CONTEXT_ARTIFACT_VERSION
        or artifact.get("artifact_id") != artifact_id
    ):
        raise ValueError("repository context artifact metadata is invalid")
    contract = validate_repository_context(artifact.get("repository_context"))
    if (
        contract.get("manifest_digest") != reference.get("manifest_digest")
        or contract.get("manifest_digest") != artifact_id
    ):
        raise ValueError("repository context reference digest does not match")
    return contract


def hydrate_inspection_repository_context(
    inspection: dict[str, Any],
    root: Path | None = None,
) -> dict[str, Any]:
    if not isinstance(inspection, dict):
        raise ValueError("inspection must be an object")
    hydrated = dict(inspection)
    reference = hydrated.get("repository_context_ref")
    if isinstance(reference, dict):
        hydrated["repository_context"] = load_repository_context(reference, root)
    return hydrated


def attach_repository_context(plan: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(plan, dict):
        raise ValueError("plan must be an object")
    enriched = json.loads(json.dumps(plan))
    working_directory = enriched.get("working_directory")
    planning = enriched.get("planning")
    architecture = (
        planning.get("architecture_contract")
        if isinstance(planning, dict)
        else None
    )
    if not isinstance(architecture, dict) and isinstance(planning, dict):
        envelope = planning.get("architecture_envelope")
        architecture = envelope if isinstance(envelope, dict) else None
    tasks = enriched.get("tasks")
    if not isinstance(tasks, list):
        raise ValueError("plan tasks must be an array")
    all_allowed_paths: list[str] = []
    for task in tasks:
        if not isinstance(task, dict):
            continue
        allowed_paths = list(task.get("allowed_paths") or ["."])
        all_allowed_paths.extend(allowed_paths)
        task["repository_context"] = resolve_repository_context(
            working_directory,
            allowed_paths,
            architecture_contract=architecture,
        )
    enriched["repository_context"] = resolve_repository_context(
        working_directory,
        list(dict.fromkeys(all_allowed_paths)) or ["."],
        architecture_contract=architecture,
    )
    return enriched


def _candidate_checks(root: Path) -> list[dict[str, str]]:
    candidates: list[dict[str, str]] = []

    def add(level: str, command: str, source: str) -> None:
        if not any(item["command"] == command for item in candidates):
            candidates.append({"level": level, "command": command, "source": source})

    package_json = root / "package.json"
    if package_json.is_file():
        try:
            scripts = json.loads(package_json.read_text(encoding="utf-8")).get("scripts", {})
        except (OSError, json.JSONDecodeError, AttributeError):
            scripts = {}
        if isinstance(scripts, dict):
            for name, level in (("test", "regression"), ("lint", "affected"), ("typecheck", "affected"), ("build", "affected")):
                if isinstance(scripts.get(name), str):
                    add(level, f"npm run {name}", "package.json")
    if (root / "Cargo.toml").is_file():
        add("regression", "cargo test", "Cargo.toml")
        add("affected", "cargo clippy --all-targets --all-features", "Cargo.toml")
    if (root / "pyproject.toml").is_file() or (root / "pytest.ini").is_file():
        add("regression", "python3 -m pytest", "Python test configuration")
    if (root / "go.mod").is_file():
        add("regression", "go test ./...", "go.mod")
    if (root / "Package.swift").is_file():
        add("regression", "swift test", "Package.swift")
    if (root / "gradlew").is_file():
        add("regression", "./gradlew test", "gradlew")
    if (root / "justfile").is_file() or (root / "Justfile").is_file():
        add("regression", "just test", "justfile")
    if (root / "Makefile").is_file():
        try:
            makefile = (root / "Makefile").read_text(encoding="utf-8", errors="replace")
        except OSError:
            makefile = ""
        if re.search(r"(?m)^test\s*:", makefile):
            add("regression", "make test", "Makefile")
    return candidates


def inspect_workspace(
    working_directory: str,
    state_root: Path | None = None,
) -> dict[str, Any]:
    identity = _worktree_identity(working_directory)
    worktree = Path(identity["worktree"])
    status = _git_text(worktree, "status", "--short", "--untracked-files=all")
    changed_files = []
    for line in status.splitlines():
        candidate = line[3:].strip() if len(line) > 3 else ""
        if candidate and not SENSITIVE_PATH_RE.search(candidate):
            changed_files.append(candidate)
    tracked_count = 0
    extension_counts: dict[str, int] = {}
    tracked_paths: list[str] = []
    tracked = _git(worktree, "ls-files", "-z")
    if tracked.returncode == 0:
        tracked_paths = [
            item.decode("utf-8", errors="replace")
            for item in tracked.stdout.split(b"\0")
            if item
        ]
        tracked_count = len(tracked_paths)
        for relative in tracked_paths:
            if SENSITIVE_PATH_RE.search(relative):
                continue
            suffix = Path(relative).suffix.lower() or "[no-extension]"
            extension_counts[suffix] = extension_counts.get(suffix, 0) + 1
    manifest_names = {
        "AGENTS.md",
        "CLAUDE.md",
        "Cargo.toml",
        "Package.swift",
        "README.md",
        "go.mod",
        "package.json",
        "pyproject.toml",
    }
    repository_markers = [
        relative
        for relative in tracked_paths
        if Path(relative).name in manifest_names
        or relative.startswith(".github/workflows/")
        or relative.startswith(".gitlab-ci")
    ][:200]
    language_extensions = sorted(
        extension_counts.items(), key=lambda item: (-item[1], item[0])
    )[:20]
    repository_context = resolve_repository_context(
        worktree,
        ["."],
        include_descendants=True,
    )
    repository_context_ref = persist_repository_context(
        repository_context,
        state_root,
    )
    return {
        **identity,
        "workspace_fingerprint": workspace_fingerprint(worktree),
        "changed_files": changed_files[:500],
        "changed_file_count": len(changed_files),
        "tracked_file_count": tracked_count,
        "repository_markers": repository_markers,
        "extension_counts": [
            {"extension": extension, "count": count}
            for extension, count in language_extensions
        ],
        "repository_context_ref": repository_context_ref,
        "repository_rule_manifest": {
            "schema_version": repository_context["schema_version"],
            "manifest_digest": repository_context["manifest_digest"],
            "source_count": repository_context["source_count"],
            "sources": repository_context_ref["sources"],
        },
        "candidate_checks": _candidate_checks(worktree),
        "inspection_is_non_generating": True,
    }


def _session_paths(session_id: str, root: Path) -> tuple[Path, Path]:
    if not re.fullmatch(r"[a-f0-9]{32}", session_id):
        raise ValueError("session_id is invalid")
    session_path = root / "sessions" / f"{session_id}.json"
    return session_path, root / "sessions" / "by-worktree"


def _controller_state() -> dict[str, Any]:
    return {
        "mode": CONTROLLER_MODE,
        "architecture_contract": None,
        "wave_index": 0,
        "wave_history": [],
        "last_calibration": None,
        "planning": None,
        "planning_cycle": 1,
        "prepared_plan": None,
        "execution": None,
        "compactions": [],
        "transcript_paths": [],
    }


def _upgrade_session(payload: dict[str, Any]) -> bool:
    changed = False
    if payload.get("schema_version") != 3:
        payload["schema_version"] = 3
        changed = True
    controller = payload.get("controller")
    if not isinstance(controller, dict):
        payload["controller"] = _controller_state()
        return True
    defaults = _controller_state()
    for key, value in defaults.items():
        if key not in controller:
            controller[key] = value
            changed = True
    if controller.get("mode") != CONTROLLER_MODE:
        controller["mode"] = CONTROLLER_MODE
        changed = True
    return changed


def _workflow_lease_path(payload: dict[str, Any], root: Path) -> Path:
    worktree = str(payload["identity"]["worktree"])
    key = hashlib.sha256(worktree.encode("utf-8")).hexdigest()
    return root / "leases" / f"{key}.workflow.json"


def _acquire_workflow_lease(payload: dict[str, Any], root: Path) -> None:
    path = _workflow_lease_path(payload, root)
    if path.is_file():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = {}
        if existing.get("session_id") != payload["session_id"]:
            raise ValueError(
                "another adaptive build workflow already owns this worktree; "
                "resume or reconcile that session first"
            )
    _atomic_json(
        path,
        {
            "session_id": payload["session_id"],
            "worktree": payload["identity"]["worktree"],
            "acquired_at": _utc_now(),
            "owner_pid": os.getpid(),
        },
    )


def _release_workflow_lease(payload: dict[str, Any], root: Path) -> None:
    path = _workflow_lease_path(payload, root)
    if not path.is_file():
        return
    try:
        existing = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    if existing.get("session_id") == payload["session_id"]:
        path.unlink(missing_ok=True)


def _session_summary(payload: dict[str, Any], *, resumed: bool) -> dict[str, Any]:
    controller = payload.get("controller") or {}
    planning = controller.get("planning")
    execution = controller.get("execution")
    active_contract = (
        execution
        if payload.get("state") in {"READY_FOR_APPROVAL", "EXECUTING"}
        else planning
    )
    active_protocol_version = (
        active_contract.get("protocol_version")
        if isinstance(active_contract, dict)
        else None
    )
    return {
        "session_id": payload["session_id"],
        "resumed": resumed,
        "objective": payload["objective"],
        "state": payload["state"],
        "working_directory": payload["identity"]["working_directory"],
        "worktree": payload["identity"]["worktree"],
        "branch": payload["identity"]["branch"],
        "head": payload["identity"]["head"],
        "workspace_fingerprint": payload["workspace_fingerprint"],
        "updated_at": payload["updated_at"],
        "last_checkpoint": payload["checkpoints"][-1] if payload["checkpoints"] else None,
        "controller": {
            "mode": controller.get("mode"),
            "protocol_version": CONTROLLER_PROTOCOL_VERSION,
            "architecture_contract": controller.get("architecture_contract"),
            "wave_index": int(controller.get("wave_index") or 0),
            "wave_history": list(controller.get("wave_history") or [])[-20:],
            "last_calibration": controller.get("last_calibration"),
            "active_workflow_protocol_version": active_protocol_version,
            "needs_recompile": (
                isinstance(active_contract, dict)
                and active_protocol_version != CONTROLLER_PROTOCOL_VERSION
            ),
            "planning": planning,
            "planning_cycle": controller.get("planning_cycle"),
            "planning_pass": (
                planning.get("planning_pass")
                if isinstance(planning, dict)
                else None
            ),
            "max_planning_passes": MAX_PLANNING_PASSES,
            "transcript_bound": bool(controller.get("transcript_paths")),
            "prepared_plan": controller.get("prepared_plan"),
            "execution": execution,
        },
        "recovery_directive": _recovery_directive(payload),
    }


def start_session(objective: str, working_directory: str, root: Path | None = None) -> dict[str, Any]:
    if not isinstance(objective, str) or not objective.strip():
        raise ValueError("objective must be non-empty")
    state = _state_root(root)
    identity = _worktree_identity(working_directory)
    worktree_key = hashlib.sha256(
        f"{identity['worktree']}\0{identity['git_common_directory']}".encode("utf-8")
    ).hexdigest()
    index_path = state / "sessions" / "by-worktree" / f"{worktree_key}.json"
    if index_path.is_file():
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
            existing_path, _ = _session_paths(str(index.get("session_id", "")), state)
            existing = json.loads(existing_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, ValueError):
            existing = {}
        upgraded = _upgrade_session(existing)
        recovered = _recover_retryable_terminal(existing)
        if existing.get("state") in ACTIVE_STATES:
            if upgraded or recovered:
                existing["updated_at"] = _utc_now()
                _atomic_json(existing_path, existing)
            return _session_summary(existing, resumed=True)

    session_id = uuid.uuid4().hex
    now = _utc_now()
    payload = {
        "schema_version": 3,
        "session_id": session_id,
        "objective": redact_text(objective.strip(), limit=20_000),
        "state": "INSPECTING",
        "identity": identity,
        "workspace_fingerprint": workspace_fingerprint(identity["worktree"]),
        "created_at": now,
        "updated_at": now,
        "checkpoints": [],
        "controller": _controller_state(),
    }
    session_path, _ = _session_paths(session_id, state)
    _atomic_json(session_path, payload)
    _atomic_json(index_path, {"session_id": session_id, "updated_at": now})
    return _session_summary(payload, resumed=False)


def _load_session(session_id: str, state: Path) -> tuple[Path, dict[str, Any]]:
    session_path, _ = _session_paths(session_id, state)
    if not session_path.is_file():
        raise ValueError("adaptive session was not found")
    payload = json.loads(session_path.read_text(encoding="utf-8"))
    upgraded = _upgrade_session(payload)
    recovered = _recover_retryable_terminal(payload)
    if upgraded or recovered:
        payload["updated_at"] = _utc_now()
        _atomic_json(session_path, payload)
    return session_path, payload


def _append_automatic_checkpoint(
    payload: dict[str, Any],
    next_state: str,
    summary: str,
    data: dict[str, Any] | None = None,
) -> None:
    current = str(payload.get("state"))
    now = _utc_now()
    payload["state"] = next_state
    payload["updated_at"] = now
    payload.setdefault("checkpoints", []).append(
        {
            "from": current,
            "to": next_state,
            "at": now,
            "summary": redact_text(summary, limit=20_000),
            "data": _sanitize_json(data or {}),
            "automatic": True,
        }
    )
    payload["checkpoints"] = payload["checkpoints"][-200:]


def _retryable_workflow_blocker(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    blocker = value.strip().upper()
    return any(
        blocker == prefix or blocker.startswith(f"{prefix}:")
        for prefix in RETRYABLE_WORKFLOW_BLOCKER_PREFIXES
    )


def _recover_retryable_terminal(payload: dict[str, Any]) -> bool:
    if payload.get("state") != "BLOCKED":
        return False
    controller = payload.get("controller")
    if not isinstance(controller, dict):
        return False
    planning = controller.get("planning")
    if not isinstance(planning, dict) or planning.get("result_status") != "BLOCKED":
        return False
    blocker = planning.get("blocker")
    if not _retryable_workflow_blocker(blocker):
        checkpoints = payload.get("checkpoints")
        last_checkpoint = checkpoints[-1] if isinstance(checkpoints, list) and checkpoints else {}
        data = last_checkpoint.get("data") if isinstance(last_checkpoint, dict) else {}
        blocker = data.get("blocker") if isinstance(data, dict) else None
    if not _retryable_workflow_blocker(blocker):
        return False
    planning["status"] = "failed"
    planning["retryable_failure"] = str(blocker)
    planning["failed_at"] = _utc_now()
    _append_automatic_checkpoint(
        payload,
        "PLANNING",
        "reopened a recoverable planning workflow failure in the same session",
        {
            "run_id": planning.get("run_id"),
            "blocker": blocker,
            "recovery": "recompile the same planning pass after correcting runtime availability",
        },
    )
    return True


def _workflow_record_path(contract: dict[str, Any]) -> Path | None:
    transcript_path = contract.get("transcript_path")
    run_id = contract.get("run_id")
    if not isinstance(transcript_path, str) or not isinstance(run_id, str):
        return None
    transcript = Path(transcript_path)
    if transcript.suffix == ".jsonl":
        transcript = transcript.with_suffix("")
    return transcript / "workflows" / f"{run_id}.json"


def _workflow_agent_directory(contract: dict[str, Any]) -> Path | None:
    transcript_path = contract.get("transcript_path")
    run_id = contract.get("run_id")
    if not isinstance(transcript_path, str) or not isinstance(run_id, str):
        return None
    transcript = Path(transcript_path)
    if transcript.suffix == ".jsonl":
        transcript = transcript.with_suffix("")
    return transcript / "subagents" / "workflows" / run_id


def _iso_timestamp(value: Any) -> float | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _workflow_last_activity(
    contract: dict[str, Any],
    record_path: Path | None,
) -> float | None:
    timestamps = [
        timestamp
        for timestamp in (
            _iso_timestamp(contract.get("launched_at")),
            _iso_timestamp(contract.get("compiled_at")),
        )
        if timestamp is not None
    ]
    candidates = [record_path, _workflow_agent_directory(contract)]
    for candidate in candidates:
        if candidate is None or not candidate.exists():
            continue
        try:
            timestamps.append(candidate.stat().st_mtime)
            if candidate.is_dir():
                for child in list(candidate.iterdir())[:512]:
                    if child.is_file():
                        timestamps.append(child.stat().st_mtime)
        except OSError:
            continue
    return max(timestamps) if timestamps else None


def _mark_stale_workflow(
    payload: dict[str, Any],
    contract: dict[str, Any],
    kind: str,
    state: Path,
) -> None:
    contract["status"] = "failed"
    contract["runtime_status"] = "stale"
    contract["result_status"] = "RETRYABLE_FAILURE"
    contract["retryable_failure"] = "STALE_WORKFLOW"
    contract["failed_at"] = _utc_now()
    _append_automatic_checkpoint(
        payload,
        "PLANNING" if kind == "planning" else "EXECUTING",
        f"registered {kind} workflow became inactive and was released for same-session retry",
        {
            "run_id": contract.get("run_id"),
            "blocker": "STALE_WORKFLOW",
            "inactivity_seconds": WORKFLOW_STALE_AFTER_SECONDS,
        },
    )
    if kind == "execution":
        _release_workflow_lease(payload, state)


def _reconcile_controller(payload: dict[str, Any], state: Path) -> bool:
    changed = False
    controller = payload["controller"]
    for kind in ("planning", "execution"):
        contract = controller.get(kind)
        if not isinstance(contract, dict) or contract.get("status") not in {
            "launched",
            "running",
        }:
            continue
        record_path = _workflow_record_path(contract)
        last_activity = _workflow_last_activity(contract, record_path)
        stale = (
            last_activity is not None
            and time.time() - last_activity > WORKFLOW_STALE_AFTER_SECONDS
        )
        if record_path is None or not record_path.is_file():
            if stale:
                _mark_stale_workflow(payload, contract, kind, state)
                changed = True
            continue
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            if stale:
                _mark_stale_workflow(payload, contract, kind, state)
                changed = True
            continue
        runtime_status = str(record.get("status", "")).lower()
        if runtime_status not in {"completed", "failed", "cancelled", "canceled"}:
            if stale:
                _mark_stale_workflow(payload, contract, kind, state)
                changed = True
                continue
            if contract.get("status") != "running":
                contract["status"] = "running"
                changed = True
            continue
        result = record.get("result")
        result_status = result.get("status") if isinstance(result, dict) else None
        contract["runtime_status"] = runtime_status
        contract["result_status"] = result_status
        contract["completed_at"] = record.get("timestamp") or _utc_now()
        contract["status"] = "completed" if runtime_status == "completed" else "failed"
        changed = True
        if runtime_status != "completed" or not isinstance(result, dict):
            continue
        if kind == "planning":
            route_plan = result.get("route_plan")
            if isinstance(route_plan, dict):
                contract["result_plan_digest"] = json_digest(route_plan)
                planning_data = route_plan.get("planning")
                architecture = (
                    planning_data.get("architecture_contract")
                    if isinstance(planning_data, dict)
                    else None
                )
                if isinstance(architecture, dict):
                    existing_architecture = controller.get("architecture_contract")
                    incoming_digest = architecture.get("contract_digest")
                    if (
                        isinstance(existing_architecture, dict)
                        and incoming_digest
                        and existing_architecture.get("contract_digest") == incoming_digest
                    ):
                        persisted_architecture = existing_architecture
                    else:
                        persisted_architecture = json.loads(json.dumps(architecture))
                        persisted_architecture["schema_version"] = 1
                        persisted_architecture["status"] = "LOCKED"
                        persisted_architecture["contract_digest"] = json_digest(architecture)
                        persisted_architecture["locked_at"] = _utc_now()
                        persisted_architecture["workspace_fingerprint"] = (
                            payload.get("workspace_fingerprint")
                        )
                    controller["architecture_contract"] = persisted_architecture
            if result_status == "PLAN_READY" and payload.get("state") in PLANNING_STATES:
                _append_automatic_checkpoint(
                    payload,
                    "CRITIQUING",
                    "registered planning workflow completed with an accepted RoutePlan",
                    {"run_id": contract.get("run_id")},
                )
            elif result_status == "AWAITING_USER_DECISION":
                if contract.get("planning_pass", 1) >= MAX_PLANNING_PASSES:
                    _append_automatic_checkpoint(
                        payload,
                        "BLOCKED",
                        "final planning pass violated the convergence contract",
                        {
                            "run_id": contract.get("run_id"),
                            "blocker": "PLANNING_CONVERGENCE_BUG",
                        },
                    )
                else:
                    _append_automatic_checkpoint(
                        payload,
                        "AWAITING_USER_DECISION",
                        "registered planning workflow requires one consolidated user-authority decision",
                        {
                            "run_id": contract.get("run_id"),
                            "questions": result.get("material_questions", []),
                        },
                    )
            elif result_status == "BLOCKED":
                blocker = result.get("blocker")
                contract["blocker"] = _sanitize_json(blocker)
                if _retryable_workflow_blocker(blocker):
                    contract["status"] = "failed"
                    contract["retryable_failure"] = str(blocker)
                    contract["failed_at"] = _utc_now()
                    _append_automatic_checkpoint(
                        payload,
                        "PLANNING",
                        "registered planning workflow failed recoverably and may be recompiled in the same session",
                        {
                            "run_id": contract.get("run_id"),
                            "blocker": blocker,
                        },
                    )
                else:
                    _append_automatic_checkpoint(
                        payload,
                        "BLOCKED",
                        "registered planning workflow exhausted its evidence-based planning path",
                        {"run_id": contract.get("run_id"), "blocker": blocker},
                    )
        else:
            if result_status == "VERIFIED":
                _append_automatic_checkpoint(
                    payload,
                    "VERIFIED",
                    "registered execution workflow completed the mandatory final gate",
                    {"run_id": contract.get("run_id")},
                )
                _release_workflow_lease(payload, state)
            elif result_status in {"WAVE_COMPLETE", "WAVE_REPLAN_REQUIRED"}:
                controller["wave_index"] = int(controller.get("wave_index") or 0) + 1
                controller["last_calibration"] = _sanitize_json(
                    result.get("calibration") or result.get("calibrations") or {}
                )
                history = controller.setdefault("wave_history", [])
                history.append(
                    {
                        "wave_index": controller["wave_index"],
                        "status": result_status,
                        "workflow_id": result.get("workflow_id"),
                        "completed_at": contract.get("completed_at"),
                        "result_digest": json_digest(result),
                    }
                )
                controller["wave_history"] = history[-100:]
                _append_automatic_checkpoint(
                    payload,
                    "CONTRACT_LOCKED",
                    "execution wave completed and calibrated against the persistent architecture contract",
                    {
                        "run_id": contract.get("run_id"),
                        "wave_index": controller["wave_index"],
                        "result_status": result_status,
                    },
                )
                controller["planning"] = None
                controller["prepared_plan"] = None
                controller["execution"] = None
                _release_workflow_lease(payload, state)
            elif result_status == "ARCHITECTURE_AMENDMENT_REQUIRED":
                architecture = controller.get("architecture_contract")
                if isinstance(architecture, dict):
                    architecture["status"] = "AMENDMENT_REQUIRED"
                    architecture["contradiction"] = _sanitize_json(
                        result.get("architecture_contradiction") or result
                    )
                controller["last_calibration"] = _sanitize_json(
                    result.get("calibration") or result.get("calibrations") or {}
                )
                _append_automatic_checkpoint(
                    payload,
                    "ARCHITECTURE_AMENDMENT_REQUIRED",
                    "execution evidence contradicted a named architecture invariant",
                    {"run_id": contract.get("run_id"), "result": result},
                )
                controller["planning"] = None
                controller["prepared_plan"] = None
                controller["execution"] = None
                _release_workflow_lease(payload, state)
            elif result_status == "AWAITING_SCOPE_APPROVAL":
                _append_automatic_checkpoint(
                    payload,
                    "AWAITING_SCOPE_APPROVAL",
                    "registered execution workflow requires an approved scope amendment",
                    {"run_id": contract.get("run_id"), "result": result},
                )
                _release_workflow_lease(payload, state)
            elif result_status == "BLOCKED":
                _append_automatic_checkpoint(
                    payload,
                    "BLOCKED",
                    "registered execution workflow exhausted its evidence-based repair path",
                    {"run_id": contract.get("run_id"), "result": result},
                )
                _release_workflow_lease(payload, state)
    return changed


def _recovery_directive(payload: dict[str, Any]) -> str:
    state = str(payload.get("state"))
    controller = payload.get("controller") or {}
    prefix = (
        f"AI Router session {payload.get('session_id')} is {state}. "
        "The registered graph may be resumed as described below. Ordinary Claude "
        "tools and unrelated native Workflows remain available; work completed "
        "outside the registered graph must not be reported as router-verified. "
    )
    if state == "VERIFIED":
        return f"AI Router session is {state}; no controller gate remains active."
    if state == "BLOCKED":
        return (
            prefix
            + "The router stopped on a concrete blocker. Continue natively if that is "
            "the user's choice, or start a replacement AI Router session to retry the "
            "registered protocol. The plugin never locks the worktree."
        )
    if state == "AWAITING_USER_DECISION":
        return (
            prefix
            + "Ask the one consolidated user-authority question, then compile the final "
            "registered Planning Workflow. That pass must resolve technical uncertainty "
            "with explicit assumptions and cannot ask another planning question."
        )
    if state == "CONTRACT_LOCKED":
        return (
            prefix
            + "Reuse the persistent locked ArchitectureContract. Compile the next rolling "
            "wave only; do not draft or grill the full architecture again."
        )
    if state == "ARCHITECTURE_AMENDMENT_REQUIRED":
        return (
            prefix
            + "Compile a bounded architecture amendment for only the contradicted named "
            "invariants, then grill only those changed clauses."
        )
    if state in PLANNING_STATES:
        planning = controller.get("planning") or {}
        if (
            isinstance(planning, dict)
            and bool(planning)
            and planning.get("protocol_version") != CONTROLLER_PROTOCOL_VERSION
        ):
            return (
                prefix
                + "The registered Planning Workflow uses an older AI Router protocol. "
                "Do not relaunch it. Re-inspect the worktree, compile a replacement "
                "Planning Workflow in this same session, and launch its registered "
                "scriptPath. No new user command or session is required."
            )
        if planning.get("status") in {"launched", "running"}:
            return prefix + "Wait for the registered Planning Workflow and inspect it through /workflows."
        if planning.get("status") == "failed" and planning.get("retryable_failure"):
            return (
                prefix
                + "The previous Planning Workflow failed recoverably. Recompile the same "
                "planning pass in this session after correcting runtime availability; "
                "do not restart the campaign or bypass the graph."
            )
        if planning.get("status") == "completed" and planning.get("result_status") == "PLAN_READY":
            return prefix + "Prepare the exact returned RoutePlan; its digest must match the registered result."
        return prefix + "Compile and launch a registered Planning Workflow through MCP."
    if state == "READY_FOR_APPROVAL":
        execution = controller.get("execution") or {}
        if (
            isinstance(execution, dict)
            and bool(execution)
            and execution.get("protocol_version") != CONTROLLER_PROTOCOL_VERSION
        ):
            return (
                prefix
                + "The compiled Execution Workflow uses an older AI Router protocol. "
                "Recompile the already prepared plan and launch the replacement "
                "registered scriptPath in this same session."
            )
        if execution.get("status") == "compiled":
            return prefix + "Checkpoint EXECUTING and launch the registered execution scriptPath."
        return prefix + "Compile the prepared RoutePlan, then checkpoint EXECUTING."
    if state == "EXECUTING":
        execution = controller.get("execution") or {}
        if (
            isinstance(execution, dict)
            and bool(execution)
            and execution.get("protocol_version") != CONTROLLER_PROTOCOL_VERSION
        ):
            return (
                prefix
                + "The registered Execution Workflow uses an older AI Router protocol. "
                "Do not relaunch the old script. Recompile the bound prepared plan and "
                "launch the replacement registered scriptPath in this same session."
            )
        if execution.get("status") in {"launched", "running"}:
            return prefix + "Wait for the registered Execution Workflow and inspect it through /workflows."
        return (
            prefix
            + "Recompile or resume the registered Execution Workflow to preserve "
            "router verification, or continue natively if the user chooses."
        )
    if state == "AWAITING_SCOPE_APPROVAL":
        return prefix + "Present the exact scope amendment; after approval, replan through a registered Planning Workflow."
    return prefix + "Call session_status and follow the registered controller state."


def active_session_for_directory(
    working_directory: str,
    root: Path | None = None,
) -> tuple[Path, dict[str, Any]] | None:
    state = _state_root(root)
    identity = _worktree_identity(working_directory)
    worktree_key = hashlib.sha256(
        f"{identity['worktree']}\0{identity['git_common_directory']}".encode("utf-8")
    ).hexdigest()
    index_path = state / "sessions" / "by-worktree" / f"{worktree_key}.json"
    if not index_path.is_file():
        return None
    try:
        index = json.loads(index_path.read_text(encoding="utf-8"))
        session_path, payload = _load_session(str(index.get("session_id", "")), state)
    except (OSError, json.JSONDecodeError, ValueError):
        return None
    if payload.get("state") not in ACTIVE_STATES:
        return None
    if _reconcile_controller(payload, state):
        _atomic_json(session_path, payload)
    return session_path, payload


def _controller_session_for_hook(
    working_directory: str,
    transcript_path: str,
    root: Path | None = None,
) -> tuple[Path, dict[str, Any]] | None:
    active = active_session_for_directory(working_directory, root)
    if active is not None:
        return active
    state = _state_root(root)
    canonical_transcript = ""
    if transcript_path:
        try:
            canonical_transcript = str(Path(transcript_path).expanduser().resolve())
        except (OSError, RuntimeError):
            canonical_transcript = ""
    candidates: list[tuple[Path, dict[str, Any]]] = []
    for session_path in (state / "sessions").glob("*.json"):
        try:
            payload = json.loads(session_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        _upgrade_session(payload)
        if payload.get("state") not in ACTIVE_STATES | {"BLOCKED"}:
            continue
        controller = payload.get("controller") or {}
        contracts = (controller.get("planning"), controller.get("execution"))
        transcript_matches = canonical_transcript in set(
            controller.get("transcript_paths") or []
        )
        contract_matches = any(
            isinstance(contract, dict)
            and contract.get("transcript_path") == canonical_transcript
            for contract in contracts
        )
        if canonical_transcript and (transcript_matches or contract_matches):
            candidates.append((session_path, payload))
    if not candidates:
        return None
    session_path, payload = max(
        candidates,
        key=lambda item: str(item[1].get("updated_at") or ""),
    )
    if _reconcile_controller(payload, state):
        _atomic_json(session_path, payload)
    return session_path, payload


def bind_controller_transcript(
    session_id: str,
    transcript_path: str,
    root: Path | None = None,
) -> dict[str, Any]:
    if not transcript_path:
        raise ValueError("transcript_path is required")
    state = _state_root(root)
    session_path, payload = _load_session(session_id, state)
    canonical_transcript = str(Path(transcript_path).expanduser().resolve())
    transcripts = payload["controller"].setdefault("transcript_paths", [])
    if canonical_transcript not in transcripts:
        transcripts.append(canonical_transcript)
        payload["controller"]["transcript_paths"] = transcripts[-8:]
        payload["updated_at"] = _utc_now()
        _atomic_json(session_path, payload)
    return _session_summary(payload, resumed=True)


def planning_compilation_policy(
    session_id: str,
    root: Path | None = None,
) -> dict[str, Any]:
    state = _state_root(root)
    session_path, payload = _load_session(session_id, state)
    if _reconcile_controller(payload, state):
        _atomic_json(session_path, payload)
    current = str(payload.get("state"))
    if current not in PLANNING_STATES:
        raise ValueError(f"planning workflow cannot be compiled while session is {current}")
    planning = payload["controller"].get("planning")
    planning_pass = 1
    if isinstance(planning, dict):
        previous_pass = int(planning.get("planning_pass") or 1)
        status = planning.get("status")
        protocol_is_stale = planning.get("protocol_version") != CONTROLLER_PROTOCOL_VERSION
        if status in {"compiled", "launched", "running"} and not protocol_is_stale:
            raise ValueError("the registered Planning Workflow is still active")
        if status == "completed":
            result_status = planning.get("result_status")
            if result_status == "PLAN_READY":
                raise ValueError("the registered Planning Workflow already returned PLAN_READY")
            if result_status != "AWAITING_USER_DECISION":
                raise ValueError(
                    "a completed planning workflow may be replaced only after AWAITING_USER_DECISION"
                )
            planning_pass = previous_pass + 1
        else:
            planning_pass = previous_pass
    if planning_pass > MAX_PLANNING_PASSES:
        raise ValueError(
            "planning pass limit reached; start execution from the best current plan "
            "or start a replacement AI Router session after a concrete blocker"
        )
    architecture_contract = payload["controller"].get("architecture_contract")
    if current == "ARCHITECTURE_AMENDMENT_REQUIRED":
        planning_mode = "amendment"
    elif (
        isinstance(architecture_contract, dict)
        and architecture_contract.get("status") == "LOCKED"
    ):
        planning_mode = "wave"
    else:
        planning_mode = "architecture"
    return {
        "planning_cycle": int(payload["controller"].get("planning_cycle") or 1),
        "planning_pass": planning_pass,
        "max_planning_passes": MAX_PLANNING_PASSES,
        "planning_mode": planning_mode,
        "wave_index": int(payload["controller"].get("wave_index") or 0),
        "architecture_contract": architecture_contract,
        "calibration_evidence": payload["controller"].get("last_calibration"),
        "decision_policy": (
            "finalize_with_assumptions"
            if planning_pass == MAX_PLANNING_PASSES
            else "ask_once_for_user_authority"
        ),
    }


def register_compiled_workflow(
    session_id: str,
    kind: str,
    *,
    compilation_id: str,
    workflow_id: str,
    script_path: str,
    script_sha256: str,
    plan_id: str | None = None,
    planning_pass: int | None = None,
    decision_policy: str | None = None,
    protocol_version: int = CONTROLLER_PROTOCOL_VERSION,
    root: Path | None = None,
) -> dict[str, Any]:
    if kind not in {"planning", "execution"}:
        raise ValueError("workflow kind must be planning or execution")
    if not ID_RE.fullmatch(compilation_id) or not ID_RE.fullmatch(workflow_id):
        raise ValueError("compilation_id and workflow_id must be safe identifiers")
    path = Path(script_path).expanduser().resolve()
    if not path.is_file():
        raise ValueError("compiled workflow script was not found")
    actual_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual_sha256 != script_sha256:
        raise ValueError("compiled workflow script digest does not match")
    state = _state_root(root)
    session_path, payload = _load_session(session_id, state)
    _reconcile_controller(payload, state)
    current = str(payload.get("state"))
    if kind == "planning":
        if current not in PLANNING_STATES:
            raise ValueError(f"planning workflow cannot be registered while session is {current}")
        if current != "PLANNING":
            _append_automatic_checkpoint(
                payload,
                "PLANNING",
                "registered Planning Workflow compiled",
                {"compilation_id": compilation_id},
            )
        if planning_pass is None:
            planning_pass = 1
        if (
            not isinstance(planning_pass, int)
            or isinstance(planning_pass, bool)
            or planning_pass not in range(1, MAX_PLANNING_PASSES + 1)
        ):
            raise ValueError("planning_pass exceeds the controller planning limit")
    elif current not in {"READY_FOR_APPROVAL", "EXECUTING"}:
        raise ValueError(f"execution workflow cannot be registered while session is {current}")
    contract = {
        "kind": kind,
        "compilation_id": compilation_id,
        "workflow_id": workflow_id,
        "plan_id": plan_id,
        "protocol_version": protocol_version,
        "script_path": str(path),
        "script_sha256": actual_sha256,
        "status": "compiled",
        "compiled_at": _utc_now(),
        "run_id": None,
        "transcript_path": None,
    }
    if kind == "planning":
        contract["planning_pass"] = planning_pass
        contract["decision_policy"] = decision_policy or (
            "finalize_with_assumptions"
            if planning_pass == MAX_PLANNING_PASSES
            else "ask_once_for_user_authority"
        )
    payload["controller"][kind] = contract
    payload["updated_at"] = _utc_now()
    _atomic_json(session_path, payload)
    return _session_summary(payload, resumed=True)


def record_workflow_launch(
    *,
    working_directory: str,
    script_path: str,
    transcript_path: str,
    run_id: str,
    root: Path | None = None,
) -> dict[str, Any]:
    if not re.fullmatch(r"wf_[A-Za-z0-9._-]+", run_id):
        raise ValueError("workflow run_id is invalid")
    active = _controller_session_for_hook(
        working_directory,
        transcript_path,
        root,
    )
    if active is None:
        raise ValueError("no active adaptive session exists for this worktree")
    session_path, payload = active
    canonical_script = str(Path(script_path).expanduser().resolve())
    contract = next(
        (
            value
            for value in (
                payload["controller"].get("planning"),
                payload["controller"].get("execution"),
            )
            if isinstance(value, dict) and value.get("script_path") == canonical_script
        ),
        None,
    )
    if contract is None:
        raise ValueError("workflow launch does not match a registered script")
    contract["status"] = "launched"
    contract["run_id"] = run_id
    contract["transcript_path"] = str(Path(transcript_path).expanduser().resolve())
    contract["launched_at"] = _utc_now()
    payload["updated_at"] = _utc_now()
    _atomic_json(session_path, payload)
    return _session_summary(payload, resumed=True)


def bind_prepared_plan(
    session_id: str,
    *,
    plan_id: str,
    workflow_id: str,
    plan_digest: str,
    root: Path | None = None,
) -> dict[str, Any]:
    state = _state_root(root)
    session_path, payload = _load_session(session_id, state)
    _reconcile_controller(payload, state)
    planning = payload["controller"].get("planning")
    if not isinstance(planning, dict) or planning.get("status") != "completed":
        raise ValueError("a completed registered Planning Workflow is required")
    if planning.get("result_status") != "PLAN_READY":
        raise ValueError("registered Planning Workflow did not return PLAN_READY")
    if planning.get("result_plan_digest") != plan_digest:
        raise ValueError("prepared RoutePlan does not match the registered planning result")
    if payload.get("state") != "CRITIQUING":
        raise ValueError("prepared RoutePlan requires the CRITIQUING state")
    payload["controller"]["prepared_plan"] = {
        "plan_id": plan_id,
        "workflow_id": workflow_id,
        "plan_digest": plan_digest,
        "prepared_at": _utc_now(),
    }
    payload["updated_at"] = _utc_now()
    _atomic_json(session_path, payload)
    return _session_summary(payload, resumed=True)


def registered_route_plan(
    session_id: str,
    root: Path | None = None,
) -> dict[str, Any]:
    state = _state_root(root)
    session_path, payload = _load_session(session_id, state)
    if _reconcile_controller(payload, state):
        _atomic_json(session_path, payload)
    planning = payload["controller"].get("planning")
    if not isinstance(planning, dict) or planning.get("status") != "completed":
        raise ValueError("a completed registered Planning Workflow is required")
    if planning.get("result_status") != "PLAN_READY":
        raise ValueError("registered Planning Workflow did not return PLAN_READY")
    record_path = _workflow_record_path(planning)
    if record_path is None or not record_path.is_file():
        raise ValueError("registered Planning Workflow result record was not found")
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("registered Planning Workflow result record is invalid") from error
    result = record.get("result")
    route_plan = result.get("route_plan") if isinstance(result, dict) else None
    if not isinstance(route_plan, dict):
        raise ValueError("registered Planning Workflow result has no RoutePlan")
    if json_digest(route_plan) != planning.get("result_plan_digest"):
        raise ValueError("registered Planning Workflow RoutePlan digest changed")
    return route_plan


def record_compaction(
    *,
    working_directory: str,
    trigger: str,
    compact_summary: str,
    transcript_path: str = "",
    root: Path | None = None,
) -> dict[str, Any] | None:
    active = _controller_session_for_hook(
        working_directory,
        transcript_path,
        root,
    )
    if active is None:
        return None
    session_path, payload = active
    payload["controller"].setdefault("compactions", []).append(
        {
            "at": _utc_now(),
            "trigger": trigger if trigger in {"manual", "auto"} else "unknown",
            "summary_digest": hashlib.sha256(compact_summary.encode("utf-8")).hexdigest(),
        }
    )
    payload["controller"]["compactions"] = payload["controller"]["compactions"][-20:]
    payload["updated_at"] = _utc_now()
    _atomic_json(session_path, payload)
    return _session_summary(payload, resumed=True)


def controller_tool_decision(
    hook_input: dict[str, Any],
    root: Path | None = None,
) -> dict[str, Any]:
    transcript_path = str(hook_input.get("transcript_path") or "")
    normalized_transcript = transcript_path.replace("\\", "/")
    if "/subagents/" in normalized_transcript:
        return {"allow": True, "reason": "visible workflow agent"}
    working_directory = str(hook_input.get("cwd") or "")
    if not working_directory:
        return {"allow": True, "reason": "hook input has no cwd"}
    active = _controller_session_for_hook(
        working_directory,
        transcript_path,
        root,
    )
    if active is None:
        return {"allow": True, "reason": "no active AI Router controller"}
    _, payload = active
    tool_name = str(hook_input.get("tool_name") or "")
    tool_input = hook_input.get("tool_input")
    if not isinstance(tool_input, dict):
        tool_input = {}
    if tool_name == "Workflow":
        script_path = tool_input.get("scriptPath")
        if not isinstance(script_path, str) or not script_path:
            return {
                "allow": True,
                "reason": "non-router native Workflow; AI Router does not monopolize Workflow",
            }
        canonical_script = str(Path(script_path).expanduser().resolve())
        matching = next(
            (
                (kind, contract)
                for kind in ("planning", "execution")
                for contract in (payload["controller"].get(kind),)
                if isinstance(contract, dict)
                and contract.get("script_path") == canonical_script
            ),
            None,
        )
        if matching is None:
            return {
                "allow": True,
                "reason": "unrelated native Workflow; AI Router does not monopolize Workflow",
            }
        kind, contract = matching
        if contract.get("status") not in {"compiled", "launched", "running", "failed"}:
            return {
                "allow": False,
                "reason": f"Registered {kind} workflow is not launchable in its current state.",
            }
        path = Path(canonical_script)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != contract.get(
            "script_sha256"
        ):
            return {
                "allow": False,
                "reason": "Registered Workflow script is missing or its digest changed; recompile it through MCP.",
            }
        if str(hook_input.get("permission_mode") or "").lower() == "auto":
            return {
                "allow": False,
                "reason": (
                    "AI Router did not launch this Workflow because Claude Auto mode "
                    "can block visible Agent-to-external-MCP delegation after work starts. "
                    "Switch only this Claude session out of Auto mode (for example with "
                    "Shift+Tab), then launch the same registered scriptPath again. "
                    "No replanning, new session, or router bypass is required."
                ),
            }
        return {"allow": True, "reason": f"registered {kind} workflow"}
    direct_router_delegate = tool_name == f"{ROUTER_MCP_PREFIX}delegate"
    if direct_router_delegate:
        delegate_workflow_id = tool_input.get("workflow_id")
        delegate_working_directory = tool_input.get("working_directory")
        expected_worktree = str(payload["identity"]["worktree"])
        try:
            canonical_delegate_directory = str(
                Path(str(delegate_working_directory)).expanduser().resolve()
            )
        except (OSError, RuntimeError):
            canonical_delegate_directory = ""
        matching_kind = None
        for kind in ("planning", "execution"):
            contract = payload["controller"].get(kind)
            if not isinstance(contract, dict) or contract.get("status") not in {
                "compiled",
                "launched",
                "running",
            }:
                continue
            registered_workflow_id = str(contract.get("workflow_id") or "")
            workflow_matches = delegate_workflow_id == registered_workflow_id
            if kind == "planning":
                workflow_matches = workflow_matches or registered_workflow_id.startswith(
                    f"{delegate_workflow_id}-r"
                )
            if workflow_matches:
                matching_kind = kind
                break
        delegate_shape_is_valid = all(
            isinstance(tool_input.get(field), str) and bool(tool_input[field].strip())
            for field in ("workflow_id", "task_id", "role", "route", "profile", "prompt")
        )
        if (
            matching_kind is not None
            and delegate_shape_is_valid
            and canonical_delegate_directory == expected_worktree
        ):
            return {
                "allow": True,
                "reason": f"registered {matching_kind} workflow delegate",
            }
        return {
            "allow": False,
            "reason": (
                "AI Router permits routed model delegation only from the exact "
                "registered Workflow contract for this worktree."
            ),
        }
    return {"allow": True, "reason": "AI Router never blocks ordinary Claude tools"}


def recovery_context(
    working_directory: str,
    root: Path | None = None,
    transcript_path: str = "",
) -> str | None:
    active = _controller_session_for_hook(
        working_directory,
        transcript_path,
        root,
    )
    if active is None:
        return None
    _, payload = active
    return _recovery_directive(payload)


def session_status(
    *,
    session_id: str | None = None,
    working_directory: str | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    state = _state_root(root)
    if session_id is None:
        if not working_directory:
            raise ValueError("session_id or working_directory is required")
        identity = _worktree_identity(working_directory)
        worktree_key = hashlib.sha256(
            f"{identity['worktree']}\0{identity['git_common_directory']}".encode("utf-8")
        ).hexdigest()
        index_path = state / "sessions" / "by-worktree" / f"{worktree_key}.json"
        if not index_path.is_file():
            return {"found": False}
        index = json.loads(index_path.read_text(encoding="utf-8"))
        session_id = str(index.get("session_id", ""))
    session_path, _ = _session_paths(session_id, state)
    if not session_path.is_file():
        return {"found": False}
    payload = json.loads(session_path.read_text(encoding="utf-8"))
    changed = _upgrade_session(payload)
    changed = _reconcile_controller(payload, state) or changed
    if changed:
        _atomic_json(session_path, payload)
    summary = _session_summary(payload, resumed=True)
    summary["found"] = True
    summary["workspace_changed"] = (
        workspace_fingerprint(payload["identity"]["worktree"]) != payload["workspace_fingerprint"]
    )
    return summary


def checkpoint_session(
    session_id: str,
    next_state: str,
    summary: str,
    data: dict[str, Any] | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    state = _state_root(root)
    session_path, payload = _load_session(session_id, state)
    _reconcile_controller(payload, state)
    current = payload.get("state")
    if next_state not in SESSION_STATES:
        raise ValueError("next_state is invalid")
    if next_state not in TRANSITIONS.get(str(current), set()):
        raise ValueError(f"invalid session transition: {current} -> {next_state}")
    if next_state == "READY_FOR_APPROVAL":
        prepared = payload["controller"].get("prepared_plan")
        if not isinstance(prepared, dict) or not prepared.get("plan_id"):
            raise ValueError("READY_FOR_APPROVAL requires a prepared plan bound to the planning workflow")
    if next_state == "EXECUTING":
        execution = payload["controller"].get("execution")
        prepared = payload["controller"].get("prepared_plan")
        if not isinstance(execution, dict) or execution.get("status") != "compiled":
            raise ValueError("EXECUTING requires a registered compiled execution workflow")
        if not isinstance(prepared, dict) or execution.get("plan_id") != prepared.get("plan_id"):
            raise ValueError("compiled execution workflow does not match the prepared plan")
        _acquire_workflow_lease(payload, state)
    if current == "AWAITING_SCOPE_APPROVAL" and next_state == "PLANNING":
        payload["controller"]["planning_cycle"] = (
            int(payload["controller"].get("planning_cycle") or 1) + 1
        )
        payload["controller"]["planning"] = None
        payload["controller"]["prepared_plan"] = None
        payload["controller"]["execution"] = None
    now = _utc_now()
    checkpoint = {
        "from": current,
        "to": next_state,
        "at": now,
        "summary": redact_text(summary or "", limit=20_000),
        "data": _sanitize_json(data or {}),
    }
    payload["state"] = next_state
    payload["updated_at"] = now
    payload["workspace_fingerprint"] = workspace_fingerprint(payload["identity"]["worktree"])
    payload.setdefault("checkpoints", []).append(checkpoint)
    payload["checkpoints"] = payload["checkpoints"][-200:]
    _atomic_json(session_path, payload)
    if current == "EXECUTING" and next_state in {
        "CONTRACT_LOCKED",
        "ARCHITECTURE_AMENDMENT_REQUIRED",
        "AWAITING_SCOPE_APPROVAL",
        "VERIFIED",
        "BLOCKED",
    }:
        _release_workflow_lease(payload, state)
    return _session_summary(payload, resumed=True)


def _validate_check_command(command: str) -> str:
    if not isinstance(command, str) or not command.strip():
        raise ValueError("check command must be non-empty")
    command = command.strip()
    if len(command.encode("utf-8")) > 16_000:
        raise ValueError("check command is too large")
    if "\x00" in command or FORBIDDEN_CHECK_RE.search(command) or PROTECTED_COMMAND_PATH_RE.search(command):
        raise ValueError("check command contains a forbidden operation or protected path")
    return command


def _safe_check_environment() -> tuple[dict[str, str], list[str]]:
    safe: dict[str, str] = {}
    removed_values: list[str] = []
    for name, value in os.environ.items():
        proxy_with_credentials = "PROXY" in name.upper() and "@" in value
        if SENSITIVE_ENV_NAME_RE.search(name) or proxy_with_credentials:
            if len(value) >= 4:
                removed_values.append(value)
            continue
        safe[name] = value
    return safe, removed_values


def _redact_command_output(value: str, removed_values: list[str]) -> str:
    redacted = redact_text(value)
    for secret in sorted(set(removed_values), key=len, reverse=True):
        redacted = redacted.replace(secret, "[REDACTED]")
    return redacted


def _run_command(command: str, working_directory: Path, timeout_seconds: int) -> dict[str, Any]:
    started = time.monotonic()
    environment, removed_values = _safe_check_environment()
    try:
        completed = subprocess.run(
            ["/bin/zsh", "-dfc", command],
            cwd=working_directory,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout_seconds,
            check=False,
            env=environment,
        )
        return {
            "return_code": completed.returncode,
            "timed_out": False,
            "duration_ms": int((time.monotonic() - started) * 1000),
            "stdout": _redact_command_output(completed.stdout, removed_values),
            "stderr": _redact_command_output(completed.stderr, removed_values),
        }
    except subprocess.TimeoutExpired as error:
        stdout = error.stdout or ""
        stderr = error.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", errors="replace")
        return {
            "return_code": None,
            "timed_out": True,
            "duration_ms": int((time.monotonic() - started) * 1000),
            "stdout": _redact_command_output(stdout, removed_values),
            "stderr": _redact_command_output(stderr, removed_values),
        }


def _failure_signature(attempts: list[dict[str, Any]]) -> str | None:
    failed = [attempt for attempt in attempts if attempt["return_code"] not in {0}]
    if not failed:
        return None
    value = "\n".join(
        f"{attempt['return_code']}:{attempt['stderr'][-8_000:]}:{attempt['stdout'][-4_000:]}"
        for attempt in failed
    )
    normalized = re.sub(r"\b\d+(?:\.\d+)?(?:ms|s)?\b", "#", value.lower())
    normalized = re.sub(r"/[^\s:]+", "<path>", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _write_check_log(
    root: Path,
    workflow_id: str,
    task_id: str,
    attempts: list[dict[str, Any]],
) -> Path:
    directory = root / "check-logs" / workflow_id
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = directory / f"{task_id}-{uuid.uuid4().hex}.log"
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        for index, attempt in enumerate(attempts, start=1):
            handle.write(
                f"attempt={index} return_code={attempt['return_code']} "
                f"timed_out={str(attempt['timed_out']).lower()} duration_ms={attempt['duration_ms']}\n"
            )
            handle.write("[stdout]\n")
            handle.write(attempt["stdout"])
            handle.write("\n[stderr]\n")
            handle.write(attempt["stderr"])
            handle.write("\n")
    return path


def run_check(
    *,
    command: str,
    working_directory: str,
    level: str,
    workflow_id: str,
    task_id: str,
    timeout_seconds: int = 3600,
    rerun_command: str | None = None,
    state_root: Path | None = None,
) -> dict[str, Any]:
    command = _validate_check_command(command)
    if rerun_command is not None:
        rerun_command = _validate_check_command(rerun_command)
    if level not in CHECK_LEVELS:
        raise ValueError("level must be targeted, affected, or regression")
    if not ID_RE.fullmatch(workflow_id) or not ID_RE.fullmatch(task_id):
        raise ValueError("workflow_id and task_id must be safe identifiers")
    if not isinstance(timeout_seconds, int) or isinstance(timeout_seconds, bool) or not 1 <= timeout_seconds <= 14_400:
        raise ValueError("timeout_seconds must be between 1 and 14400")
    directory = Path(working_directory).expanduser().resolve()
    if not directory.is_dir():
        raise ValueError("working_directory must be an existing directory")
    root = _state_root(state_root)
    lease_directory = root / "leases"
    lease_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    lease_key = hashlib.sha256(str(directory).encode("utf-8")).hexdigest()
    lease_path = lease_directory / f"{lease_key}.test.lock"
    lease_descriptor = os.open(lease_path, os.O_RDWR | os.O_CREAT, 0o600)
    attempts: list[dict[str, Any]] = []
    before = workspace_fingerprint(directory)
    try:
        if fcntl is not None:
            fcntl.flock(lease_descriptor, fcntl.LOCK_EX)
        attempts.append(_run_command(command, directory, timeout_seconds))
        if attempts[0]["return_code"] != 0 and not attempts[0]["timed_out"] and rerun_command:
            attempts.append(_run_command(rerun_command, directory, timeout_seconds))
    finally:
        if fcntl is not None:
            fcntl.flock(lease_descriptor, fcntl.LOCK_UN)
        os.close(lease_descriptor)
    after = workspace_fingerprint(directory)
    workspace_changed = before != after
    first = attempts[0]
    last = attempts[-1]
    if workspace_changed:
        status = "STALE"
    elif first["timed_out"] or last["timed_out"]:
        status = "TIMED_OUT"
    elif first["return_code"] == 0:
        status = "PASS"
    elif len(attempts) > 1 and last["return_code"] == 0:
        status = "SUSPECTED_FLAKY"
    else:
        status = "FAIL"
    log_path = _write_check_log(root, workflow_id, task_id, attempts)
    combined_stdout = "\n".join(attempt["stdout"] for attempt in attempts)
    combined_stderr = "\n".join(attempt["stderr"] for attempt in attempts)
    return {
        "status": status,
        "level": level,
        "command": redact_text(command, limit=16_000),
        "rerun_command": redact_text(rerun_command, limit=16_000) if rerun_command else None,
        "attempts": len(attempts),
        "rerun_performed": len(attempts) > 1,
        "return_code": last["return_code"],
        "duration_ms": sum(int(attempt["duration_ms"]) for attempt in attempts),
        "workspace_fingerprint_before": before,
        "workspace_fingerprint_after": after,
        "workspace_changed": workspace_changed,
        "failure_signature": _failure_signature(attempts),
        "stdout_excerpt": redact_text(combined_stdout, limit=12_000),
        "stderr_excerpt": redact_text(combined_stderr, limit=12_000),
        "log_path": str(log_path),
        "zero_tolerance": True,
    }


def run_check_suite(
    *,
    checks: list[dict[str, Any]],
    working_directory: str,
    level: str,
    workflow_id: str,
    task_id: str,
    root: Path | None = None,
) -> dict[str, Any]:
    if not isinstance(checks, list) or not checks or len(checks) > 100:
        raise ValueError("checks must contain between 1 and 100 check objects")
    if not ID_RE.fullmatch(task_id):
        raise ValueError("task_id is invalid")
    results: list[dict[str, Any]] = []
    for index, check in enumerate(checks, start=1):
        if not isinstance(check, dict):
            raise ValueError("each suite check must be an object")
        suite_task_id = f"{task_id[:54]}-{index}"
        result = run_check(
            command=check.get("command", ""),
            rerun_command=check.get("rerun_command"),
            working_directory=working_directory,
            level=level,
            workflow_id=workflow_id,
            task_id=suite_task_id,
            timeout_seconds=check.get("timeout_seconds", 3600),
            state_root=root,
        )
        results.append(result)
        if result["status"] != "PASS":
            break
    first_non_green = next(
        (result for result in results if result["status"] != "PASS"),
        None,
    )
    return {
        "status": first_non_green["status"] if first_non_green else "PASS",
        "level": level,
        "checks_requested": len(checks),
        "checks_completed": len(results),
        "results": results,
        "first_non_green": first_non_green,
        "duration_ms": sum(int(result["duration_ms"]) for result in results),
        "zero_tolerance": True,
    }
