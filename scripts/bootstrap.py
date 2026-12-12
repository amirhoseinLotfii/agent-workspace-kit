"""Health checks, planning, apply, and rollback for Agent Workspace Kit."""
from __future__ import annotations
import argparse, hashlib, json, os, sys, tempfile
from pathlib import Path, PurePosixPath
from typing import Any
KIT_ROOT = Path(__file__).resolve().parent.parent
AGENTS = ("claude-code", "codex", "vscode-copilot")
TEMPLATE_NAMES = ("AGENTS.md", "CLAUDE.md")
TEMPLATE_DIR = "templates/instructions"
class UsageError(Exception): pass
class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        raise UsageError(message)
def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read JSON file {path}: {exc}") from exc
def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise ValueError(f"Cannot read file {path}: {exc}") from exc
    return digest.hexdigest()
def hash_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()
def inside_root(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"Path escapes the kit root: {relative}") from exc
    return candidate
def command_on_path(command: str) -> bool:
    extensions = os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(";") if os.name == "nt" else [""]
    return any((Path(directory) / f"{command}{ext}").is_file()
               and (os.name == "nt" or os.access(Path(directory) / f"{command}{ext}", os.X_OK))
               for directory in os.environ.get("PATH", "").split(os.pathsep) if directory for ext in extensions)
def result(check: str, status: str, detail: str) -> dict[str, str]:
    return {"check": check, "status": status, "detail": detail}
def template_entries(lockfile: dict[str, Any]) -> dict[str, tuple[Path, str]]:
    try:
        groups = [entry for entry in lockfile.get("templates", []) if entry["id"] == "project-instructions"]
        if len(groups) != 1: raise ValueError("Expected one project-instructions template group.")
        files = groups[0]["files"]
        entries = {item["path"]: item["sha256"].lower() for item in files}
        if len(files) != 2 or set(entries) != {f"{TEMPLATE_DIR}/{n}" for n in TEMPLATE_NAMES}:
            raise ValueError("Expected both instruction template paths in the lockfile.")
        return {name: (inside_root(KIT_ROOT, f"{TEMPLATE_DIR}/{name}"), entries[f"{TEMPLATE_DIR}/{name}"])
                for name in TEMPLATE_NAMES}
    except (AttributeError, KeyError, TypeError) as exc:
        raise ValueError("Invalid instruction template lock entries.") from exc
def doctor() -> tuple[dict[str, Any], int]:
    checks: list[dict[str, str]] = []
    required = ["README.md", "AGENTS.md", "CLAUDE.md", "catalog", "profiles", "skills", "adapters", "scripts"]
    missing = [item for item in required if not (KIT_ROOT / item).exists()]
    checks.append(result("kit_root_layout", "error" if missing else "ok",
                         "Missing: " + ", ".join(missing) if missing else "Required paths exist."))
    catalog: dict[str, Any] = {}
    lockfile: dict[str, Any] = {}
    try:
        catalog = load_json(KIT_ROOT / "catalog/skills.json")
        if not isinstance(catalog, dict) or not isinstance(catalog.get("skills"), list):
            raise ValueError("Expected an object with a skills list.")
        checks.append(result("catalog_parse", "ok", "Catalog parsed."))
    except ValueError as exc:
        checks.append(result("catalog_parse", "error", str(exc)))
    try:
        lockfile = load_json(KIT_ROOT / "catalog/skills.lock.json")
        if not isinstance(lockfile, dict) or not isinstance(lockfile.get("skills"), list):
            raise ValueError("Expected an object with a skills list.")
        checks.append(result("lockfile_parse", "ok", "Lockfile parsed."))
    except ValueError as exc:
        checks.append(result("lockfile_parse", "error", str(exc)))
    catalog_skills = {item.get("id"): item for item in catalog.get("skills", [])
                      if isinstance(item, dict) and isinstance(item.get("id"), str)}
    lock_skills = {item.get("id"): item for item in lockfile.get("skills", [])
                   if isinstance(item, dict) and isinstance(item.get("id"), str)}
    for skill_id, skill in catalog_skills.items():
        try:
            folder = inside_root(KIT_ROOT, skill["path"])
            if not folder.is_dir():
                raise ValueError(f"Skill folder is missing: {folder}")
            checks.append(result(f"skill_folder:{skill_id}", "ok", str(folder)))
        except (KeyError, TypeError, ValueError) as exc:
            checks.append(result(f"skill_folder:{skill_id}", "error", str(exc)))
        entry = lock_skills.get(skill_id)
        if entry is None:
            checks.append(result(f"skill_hash:{skill_id}", "error", "No lockfile entry."))
            continue
        for locked in entry.get("files", []):
            label = f"skill_hash:{skill_id}:{locked.get('path', '?')}"
            try:
                actual = sha256(inside_root(KIT_ROOT, locked["path"]))
                expected = locked["sha256"].lower()
                if actual != expected:
                    raise ValueError(f"SHA-256 mismatch: expected {expected}, got {actual}")
                checks.append(result(label, "ok", actual))
            except (KeyError, AttributeError, TypeError, ValueError) as exc:
                checks.append(result(label, "error", str(exc)))
    try:
        templates = template_entries(lockfile)
    except ValueError as exc:
        checks.extend(result(f"template_hash:{name}", "error", str(exc)) for name in TEMPLATE_NAMES)
    else:
        for name, (source, expected) in templates.items():
            label = f"template_hash:{TEMPLATE_DIR}/{name}"
            try:
                actual = sha256(source)
                if actual != expected: raise ValueError(f"SHA-256 mismatch: expected {expected}, got {actual}")
                checks.append(result(label, "ok", actual))
            except ValueError as exc:
                checks.append(result(label, "error", str(exc)))
    profile_errors: list[str] = []
    try:
        for path in sorted((KIT_ROOT / "profiles").glob("*.json")):
            for skill_id in load_json(path).get("skills", []):
                if skill_id not in catalog_skills:
                    profile_errors.append(f"{path.name}: unknown skill {skill_id}")
        checks.append(result("profile_skills", "error" if profile_errors else "ok",
                             "; ".join(profile_errors) if profile_errors else "Profile skills exist in catalog."))
    except (OSError, ValueError, AttributeError) as exc:
        checks.append(result("profile_skills", "error", str(exc)))
    version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    compatible = sys.version_info >= (3, 10)
    checks.append(result("python_version", "ok" if compatible else "error",
                         f"Python {version}; requires 3.10 or newer."))
    available = command_on_path("claude")
    checks.append(result("claude_cli", "ok" if available else "warn",
                         "claude is available on PATH." if available else "claude is not available on PATH."))
    code = 1 if any(item["status"] == "error" for item in checks) else 0
    return {"command": "doctor", "kit_root": str(KIT_ROOT), "checks": checks, "exit_code": code}, code
def safe_relative(value: str) -> PurePosixPath:
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "\\" in value:
        raise ValueError(f"Invalid relative path: {value}")
    return path
def build_plan(target_arg: str, profile_name: str, agent: str) -> tuple[dict[str, Any], list[dict[str, Any]], int]:
    target = Path(target_arg).expanduser().resolve()
    if target.exists() and not target.is_dir():
        raise ValueError(f"Target is not a directory: {target}")
    if not target.exists() and not target.parent.is_dir():
        raise ValueError(f"Target parent does not exist: {target.parent}")
    if Path(profile_name).name != profile_name or profile_name in (".", ".."):
        raise ValueError(f"Invalid profile name: {profile_name}")
    agents = list(AGENTS) if agent == "all" else list(dict.fromkeys(part.strip() for part in agent.split(",")))
    for name in agents:
        if name not in AGENTS: raise ValueError(f"Unknown agent: {name!r}. Choose {', '.join(AGENTS)} or all.")
    profile_path = KIT_ROOT / "profiles" / f"{profile_name}.json"
    if not profile_path.is_file():
        raise ValueError(f"Unknown profile: {profile_name}")
    profile = load_json(profile_path)
    catalog = load_json(KIT_ROOT / "catalog/skills.json")
    lockfile = load_json(KIT_ROOT / "catalog/skills.lock.json")
    by_id = {item["id"]: item for item in catalog["skills"]}
    locked = {item["id"]: item for item in lockfile["skills"]}
    layouts = []
    for name in agents:
        adapter = load_json(KIT_ROOT / "adapters" / f"{name}.json")
        project = adapter.get("project")
        if not isinstance(project, dict) or not isinstance(project.get("skills_dir"), str):
            raise ValueError(f"Project skills directory is missing from the {name} adapter.")
        layouts.append(safe_relative(project["skills_dir"]))
    sources = [{"item": "project-instructions", "source": source, "destination": target / name,
                "lock_sha256": expected} for name, (source, expected) in template_entries(lockfile).items()
               if name == "AGENTS.md" or "claude-code" in agents]
    for skill_id in profile.get("skills", []):
        if skill_id not in by_id:
            raise ValueError(f"Profile references unknown skill: {skill_id}")
        skill = by_id[skill_id]
        if len(safe_relative(skill["name"]).parts) != 1:
            raise ValueError(f"Invalid skill name: {skill['name']}")
        skill_root, lock = inside_root(KIT_ROOT, skill["path"]), locked.get(skill_id)
        if lock is None:
            raise ValueError(f"No lockfile entry for skill: {skill_id}")
        for item in lock.get("files", []):
            source = inside_root(KIT_ROOT, item["path"])
            if not source.is_file():
                raise ValueError(f"Locked skill file is missing: {source}")
            try:
                relative = source.relative_to(skill_root)
            except ValueError as exc:
                raise ValueError(f"Locked file is outside skill folder: {source}") from exc
            for skill_dir in layouts:
                destination = target.joinpath(*skill_dir.parts, skill["name"], *relative.parts)
                sources.append({"item": skill_id, "source": source, "destination": destination, "lock_sha256": item["sha256"].lower()})
    unique = {}
    for item in sources:
        previous = unique.setdefault(item["destination"], item)
        if previous != item: raise ValueError(f"Multiple sources for destination: {item['destination']}")
    sources = list(unique.values())
    entries: list[dict[str, str]] = []
    for item in sources:
        source, destination = item["source"], item["destination"]
        if not source.is_file(): raise ValueError(f"Kit source file is missing: {source}")
        status = "conflict" if (destination.is_symlink() and not destination.exists()) or destination.is_dir() else "create"
        if destination.exists(): status = "same" if sha256(source) == sha256(destination) else "conflict"
        entries.append({"item": item["item"], "path": str(destination), "status": status})
    state = "existing" if target.exists() and any(target.iterdir()) else "empty"
    code = 2 if any(item["status"] == "conflict" for item in entries) else 0
    report = {"command": "plan", "target": str(target), "target_state": state, "profile": profile_name,
              "instruction_note": "Plans instruction templates and skills for " + ", ".join(agents) + ".", "agents": agents,
              "files": entries, "exit_code": code}
    return report, sources, code
def plan(target_arg: str, profile_name: str, agent: str) -> tuple[dict[str, Any], int]:
    report, _, code = build_plan(target_arg, profile_name, agent)
    return report, code
def relpath(path: Path, target: Path) -> str:
    relative = path.relative_to(target)
    return relative.as_posix() if relative.parts else "."
def target_path(target: Path, value: str) -> Path:
    relative = safe_relative(value)
    candidate = target.joinpath(*relative.parts) if relative.parts else target
    try: (candidate if candidate == target else candidate.parent).resolve().relative_to(target.resolve())
    except ValueError as exc: raise ValueError(f"Manifest path escapes target: {value}") from exc
    return candidate
def create_exclusive(path: Path, content: bytes) -> None:
    with path.open("xb") as output:
        output.write(content)
def make_parents(target: Path, parent: Path, created: list[str]) -> None:
    try: parent.resolve().relative_to(target.resolve())
    except ValueError as exc: raise ValueError(f"Destination parent escapes target: {parent}") from exc
    missing: list[Path] = []
    current = parent
    while not current.exists():
        try: current.relative_to(target)
        except ValueError as exc: raise ValueError(f"Destination parent escapes target: {parent}") from exc
        missing.append(current)
        if current == target: break
        current = current.parent
    if current.exists() and not current.is_dir(): raise ValueError(f"Destination parent is not a directory: {current}")
    for path in reversed(missing):
        try: path.mkdir(); created.append(relpath(path, target))
        except FileExistsError:
            if not path.is_dir(): raise
def atomic_replace(path: Path, content: bytes) -> None:
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile("wb", dir=path.parent, prefix=".agent-kit-", suffix=".tmp", delete=False) as out:
            temporary = Path(out.name); out.write(content); out.flush(); os.fsync(out.fileno())
        os.replace(temporary, path)
    except OSError:
        if temporary is not None and temporary.exists(): temporary.unlink()
        raise
def write_manifest(path: Path, manifest: dict[str, Any]) -> None:
    atomic_replace(path, (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
def remove_created(files: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    for item in reversed(files):
        try:
            if item["path"].is_file() and sha256(item["path"]) == item["sha256"]: item["path"].unlink()
        except OSError as exc: errors.append(f"Could not remove {item['path']}: {exc}")
    return errors
def remove_empty_dirs(created: list[str], target: Path) -> list[str]:
    kept: list[str] = []
    for relative in sorted(set(created), key=lambda value: len(PurePosixPath(value).parts), reverse=True):
        path = target_path(target, relative)
        if not path.exists(): continue
        if path.is_dir() and not path.is_symlink() and not any(path.iterdir()): path.rmdir()
        else: kept.append(relative)
    return kept
def apply_install(target_arg: str, profile: str, confirm: bool, agent: str) -> tuple[dict[str, Any], int]:
    report, sources, code = build_plan(target_arg, profile, agent)
    if not confirm: return report, code
    report["command"] = "apply"
    target = Path(report["target"])
    if code == 2:
        report["message"], report["exit_code"] = "Conflicts found; nothing was written.", 2
        return report, 2
    state, ignore = target / ".agent-kit-state", target / ".gitignore"
    manifest_path = state / "install.json"
    if manifest_path.exists() or manifest_path.is_symlink():
        report["message"], report["exit_code"] = "already installed; run rollback first", 2
        return report, 2
    if state.is_symlink() or state.exists() and not state.is_dir():
        return {"command": "apply", "target": str(target), "profile": profile,
                "message": "Install state path is not a directory; nothing was written.", "exit_code": 1}, 1
    templates = template_entries(load_json(KIT_ROOT / "catalog/skills.lock.json"))
    locked_sources = list(templates.values()) + [(item["source"], item["lock_sha256"]) for item in sources
                                               if item["item"] != "project-instructions"]
    for source, expected in locked_sources:
        if sha256(source) != expected:
            return {"command": "apply", "target": str(target), "profile": profile,
                    "message": f"SHA-256 mismatch for {source}; nothing was written.", "exit_code": 1}, 1
    dirs: list[str] = []; owned: list[dict[str, Any]] = []; original: bytes | None = None
    ignore_changed, ignore_entry = False, None
    try:
        for entry, item in zip(report["files"], sources):
            if entry["status"] != "create": continue
            content, path = item["source"].read_bytes(), item["destination"]
            make_parents(target, path.parent, dirs)
            owner = {"path": path, "sha256": hash_bytes(content)}
            create_exclusive(path, content)
            owned.append(owner)
        make_parents(target, target, dirs)
        if ignore.is_symlink() or ignore.exists() and not ignore.is_file(): raise ValueError("Target .gitignore is not a regular file.")
        if ignore.exists():
            original = ignore.read_bytes(); pre_hash = hash_bytes(original)
            lines = [line[:-1] if line.endswith(b"\r") else line for line in original.split(b"\n")]
            if b".agent-kit-state/" in lines: appended, updated = b"", original
            else:
                appended = (b"" if original.endswith(b"\n") else b"\n") + b".agent-kit-state/\n"
                updated = original + appended; atomic_replace(ignore, updated); ignore_changed = True
            ignore_entry = {"path": ".gitignore", "created": False, "appended": appended.decode("ascii"),
                            "pre_sha256": pre_hash, "post_sha256": hash_bytes(updated)}
        else:
            appended = b".agent-kit-state/\n"; create_exclusive(ignore, appended); ignore_changed = True
            ignore_entry = {"path": ".gitignore", "created": True, "appended": appended.decode("ascii"),
                            "pre_sha256": None, "post_sha256": hash_bytes(appended)}
        make_parents(target, state, dirs)
        manifest = {"schema_version": 1, "kit_version": load_json(KIT_ROOT / "catalog/skills.json")["kit_version"],
                    "profile": profile, "agents": report["agents"], "created_dirs": list(dict.fromkeys(dirs)),
                    "files": [{"path": relpath(item["path"], target), "sha256": item["sha256"]} for item in owned],
                    "gitignore": ignore_entry}
        write_manifest(manifest_path, manifest)
    except Exception as exc:
        errors = remove_created(owned)
        try:
            if ignore_changed:
                if original is None: ignore.unlink(missing_ok=True)
                else: atomic_replace(ignore, original)
        except OSError as error: errors.append(f"Could not restore .gitignore: {error}")
        try: errors.extend(f"Could not remove directory {path}" for path in remove_empty_dirs(dirs, target))
        except OSError as error: errors.append(f"Could not remove created directories: {error}")
        message = str(exc) + (" Cleanup issues: " + "; ".join(errors) if errors else "")
        return {"command": "apply", "target": str(target), "profile": profile, "message": message, "exit_code": 1}, 1
    return {"command": "apply", "target": str(target), "profile": profile,
            "files": report["files"], "manifest": str(manifest_path), "exit_code": 0}, 0
def load_manifest(target: Path) -> tuple[dict[str, Any], Path]:
    path = target / ".agent-kit-state" / "install.json"; manifest = load_json(path)
    valid = (isinstance(manifest, dict) and manifest.get("schema_version") == 1
             and isinstance(manifest.get("files"), list) and isinstance(manifest.get("created_dirs"), list)
             and isinstance(manifest.get("gitignore"), dict))
    if not valid: raise ValueError(f"Invalid install manifest: {path}")
    def valid_hash(value: Any) -> bool:
        return isinstance(value, str) and len(value) == 64 and all(char in "0123456789abcdef" for char in value)
    for entry in manifest["files"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str) or not valid_hash(entry.get("sha256")):
            raise ValueError(f"Invalid file entry in install manifest: {path}")
        relative = safe_relative(entry["path"])
        if not entry["path"] or relative.as_posix() != entry["path"] or relative.as_posix() == ".":
            raise ValueError(f"Invalid file path in install manifest: {entry['path']}")
    for relative in manifest["created_dirs"]:
        if not isinstance(relative, str) or safe_relative(relative).as_posix() != relative:
            raise ValueError(f"Invalid directory path in install manifest: {relative}")
    info = manifest["gitignore"]
    if (info.get("path") != ".gitignore" or not isinstance(info.get("created"), bool)
            or not isinstance(info.get("appended"), str) or not valid_hash(info.get("post_sha256"))
            or (info.get("pre_sha256") is not None and not valid_hash(info.get("pre_sha256")))
            or (info.get("created") and info.get("pre_sha256") is not None)
            or (not info.get("created") and not valid_hash(info.get("pre_sha256")))):
        raise ValueError(f"Invalid .gitignore entry in install manifest: {path}")
    return manifest, path
def rollback_plan(target: Path, manifest: dict[str, Any]) -> list[dict[str, str]]:
    actions: list[dict[str, str]] = []
    for entry in manifest["files"]:
        path = target_path(target, entry["path"])
        status = "already-missing" if not path.exists() and not path.is_symlink() else (
            "would-remove" if path.is_file() and sha256(path) == entry["sha256"] else "would-keep:user-modified")
        actions.append({"path": entry["path"], "status": status})
    info = manifest["gitignore"]; path = target_path(target, info["path"])
    if not path.exists() and not path.is_symlink(): status = "already-missing"
    else:
        current = path.read_bytes() if path.is_file() else b""; suffix = info.get("appended", "").encode("utf-8")
        valid = hash_bytes(current) == info.get("post_sha256") and current.endswith(suffix)
        status = ("would-remove" if info.get("created") else "would-restore") if valid else "would-keep:gitignore-user-modified"
    actions.append({"path": info["path"], "status": status}); return actions
def rollback_install(target_arg: str, confirm: bool) -> tuple[dict[str, Any], int]:
    target = Path(target_arg).expanduser().resolve()
    if not target.is_dir(): raise ValueError(f"Target directory does not exist: {target}")
    manifest, manifest_path = load_manifest(target); actions = rollback_plan(target, manifest)
    if not confirm: return {"command": "rollback", "target": str(target), "actions": actions, "exit_code": 0}, 0
    modified, errors = False, []; kept: list[dict[str, str]] = []
    for entry in manifest["files"]:
        path = target_path(target, entry["path"])
        if not path.exists() and not path.is_symlink(): continue
        action = next(a for a in actions if a["path"] == entry["path"])
        if path.is_file() and sha256(path) == entry["sha256"]: path.unlink(); action["status"] = "removed"
        else: modified = True; kept.append(entry); action["status"] = "user-modified"
    info = manifest["gitignore"]; path = target_path(target, info["path"]); action = next(a for a in actions if a["path"] == info["path"])
    kept_ignore: dict[str, Any] | None = None
    if not path.exists() and not path.is_symlink(): action["status"] = "already-missing"
    elif not path.is_file(): modified = True; kept_ignore = info; action["status"] = "gitignore-user-modified"
    else:
        current = path.read_bytes(); suffix = info.get("appended", "").encode("utf-8")
        valid = hash_bytes(current) == info.get("post_sha256") and current.endswith(suffix)
        if not valid: modified = True; kept_ignore = info; action["status"] = "gitignore-user-modified"
        elif info.get("created"): path.unlink(); action["status"] = "removed"
        else:
            restored = current[:-len(suffix)] if suffix else current
            if hash_bytes(restored) != info.get("pre_sha256"):
                atomic_replace(path, current); errors.append("Restored .gitignore hash does not match the recorded pre-install hash.")
            else:
                atomic_replace(path, restored)
                if sha256(path) != info.get("pre_sha256"):
                    atomic_replace(path, current); errors.append("Restored .gitignore verification failed; original bytes were restored.")
                else: action["status"] = "restored"
    dirs = remove_empty_dirs(manifest["created_dirs"], target); remaining = bool(kept or kept_ignore or errors)
    if remaining:
        updated = dict(manifest); updated.update(files=kept, gitignore=kept_ignore or info, created_dirs=dirs)
        write_manifest(manifest_path, updated)
    else:
        manifest_path.unlink()
        for relative in sorted(manifest["created_dirs"], key=lambda value: len(PurePosixPath(value).parts), reverse=True):
            path = target_path(target, relative)
            if path.is_dir() and not path.is_symlink() and not any(path.iterdir()): path.rmdir()
    code = 1 if errors else 2 if modified else 0
    return {"command": "rollback", "target": str(target), "actions": actions, "errors": errors, "exit_code": code}, code
def print_result(data: dict[str, Any], as_json: bool) -> None:
    if as_json: print(json.dumps(data, ensure_ascii=False)); return
    command = data["command"]
    if command == "doctor":
        print(f"Kit root: {data['kit_root']}")
        for item in data["checks"]: print(f"[{item['status'].upper()}] {item['check']}: {item['detail']}")
    elif command == "plan":
        print(f"Target: {data['target']} ({data['target_state']})")
        print(f"Profile: {data['profile']}\n{data['instruction_note']}")
        for item in data["files"]: print(f"{item['status']}  {item['path']}")
    elif command == "apply":
        print(data.get("message", f"Applied profile {data['profile']} to {data['target']}"))
        for item in data.get("files", []): print(f"{item['status']}  {item['path']}")
        if "manifest" in data: print(f"Manifest: {data['manifest']}")
    else:
        for item in data["actions"]: print(f"{item['status']}  {item['path']}")
        for error in data.get("errors", []): print(f"error  {error}")
    print(f"Exit code: {data['exit_code']}")
def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"): stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = Parser(description="Agent Workspace Kit commands.")
    commands = parser.add_subparsers(dest="command", required=True, parser_class=Parser)
    doctor_parser = commands.add_parser("doctor"); doctor_parser.add_argument("--json", action="store_true", dest="as_json")
    for name in ("plan", "apply", "rollback"):
        sub = commands.add_parser(name); sub.add_argument("--target", required=True)
        if name != "rollback":
            sub.add_argument("--profile", required=True)
            sub.add_argument("--agent", default=AGENTS[0], help="Agent name, comma-separated names, or all.")
        if name in ("apply", "rollback"): sub.add_argument("--confirm", action="store_true")
        sub.add_argument("--json", action="store_true", dest="as_json")
    args = None
    try:
        args = parser.parse_args()
        if args.command == "doctor": data, code = doctor()
        elif args.command == "plan": data, code = plan(args.target, args.profile, args.agent)
        elif args.command == "apply": data, code = apply_install(args.target, args.profile, args.confirm, args.agent)
        else: data, code = rollback_install(args.target, args.confirm)
        print_result(data, args.as_json); return code
    except (UsageError, ValueError, OSError) as exc:
        if args is not None and getattr(args, "as_json", False): print(json.dumps({"command": args.command, "error": str(exc), "exit_code": 1}))
        else: print(f"Error: {exc}", file=sys.stderr)
        return 1
if __name__ == "__main__": raise SystemExit(main())
