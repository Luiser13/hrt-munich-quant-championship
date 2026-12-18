"""Read one-file submissions by Git object ID without checking out another branch."""

import ast
import hashlib
import os
from pathlib import Path
import subprocess

from engine import TEAM

MAX_BYTES = 64 * 1024
MODULES = {"math", "statistics", "collections", "datetime", "bisect", "itertools", "typing"}


def git(root: Path, *args: str) -> str:
    try:
        result = subprocess.run(
            [os.environ.get("GIT_EXE", "git"), *args], cwd=root,
            capture_output=True, timeout=30, check=True,
        )
    except FileNotFoundError as exc:
        raise ValueError("Install Git or set GIT_EXE to the Git executable.") from exc
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"Git {args[0]} failed. Check your branch and repository.") from exc
    return result.stdout.decode("utf-8").rstrip("\n")


def digest(source: bytes) -> str:
    return hashlib.sha256(source).hexdigest()


def create_from_template(folder: Path, branch: str, name: str) -> Path:
    root = folder.parents[1]
    output = folder / name
    if output.exists() or output.is_symlink():
        raise ValueError(f"{name} already exists. Keep editing it on the original branch.")
    content = (root / "templates" / name).read_bytes()
    current = git(root, "branch", "--show-current")
    if current != branch:
        if current != "main" or git(root, "status", "--porcelain"):
            raise ValueError(f"Start from a clean main or switch to {branch}.")
        git(root, "switch", "-c", branch)
    folder.mkdir(exist_ok=True, parents=True)
    with output.open("xb") as file:
        file.write(content.replace(b"Day XX", f"Day {folder.name[-2:]}".encode()))
    return output


def start_bot(folder: Path, user: str) -> Path:
    if user not in TEAM:
        raise ValueError("Unknown teammate.")
    return create_from_template(folder, f"{folder.name}/{user}", "bot.py")


def read_submission(folder: Path, base: str, commit: str) -> bytes:
    root = folder.parents[1]
    path = (folder / "bot.py").relative_to(root).as_posix()
    if git(root, "merge-base", base, commit) != base:
        raise ValueError("Branch does not include the agreed main commit.")
    if git(root, "diff", "--no-renames", "--name-only", base, commit) != path:
        raise ValueError(f"Change only {path}.")
    entry = git(root, "ls-tree", commit, "--", path)
    if not entry.startswith("100644 blob "):
        raise ValueError("Expected one regular bot.py file.")
    blob = entry.split()[2]
    if int(git(root, "cat-file", "-s", blob)) > MAX_BYTES:
        raise ValueError("Bot exceeds 64 KiB.")
    # Preserve the exact blob, including its final newline, for the deployment check.
    return subprocess.check_output(
        [os.environ.get("GIT_EXE", "git"), "cat-file", "blob", blob], cwd=root, timeout=10,
    )


def branch_commit(folder: Path, user: str, fetch: bool) -> str:
    if user not in TEAM:
        raise ValueError("Unknown teammate.")
    root = folder.parents[1]
    ref = f"refs/heads/{folder.name}/{user}"
    if fetch:
        git(root, "fetch", "--no-tags", "--no-recurse-submodules", "origin", ref)
        ref = "FETCH_HEAD"
    return git(root, "rev-parse", "--verify", ref + "^{commit}")


def inspect_bot(source: bytes) -> None:
    """Catch common mistakes before execution. Human review is still required."""
    if len(source) > MAX_BYTES:
        raise ValueError("Bot exceeds 64 KiB.")
    try:
        tree = ast.parse(source.decode("utf-8-sig"), filename="bot.py")
    except (UnicodeError, SyntaxError) as exc:
        raise ValueError(f"Check bot.py syntax and UTF-8 encoding, line {getattr(exc, 'lineno', '?')}.") from exc
    forbidden = {"open", "input", "exec", "eval", "compile", "globals", "locals", "vars",
                 "getattr", "setattr", "delattr", "breakpoint", "print", "exit", "quit"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(alias.name not in MODULES for alias in node.names):
                raise ValueError("Bot uses an unsupported import. See docs/RESEARCH.md.")
        if isinstance(node, ast.ImportFrom):
            names = [alias.name for alias in node.names]
            allowed = (node.module in MODULES or
                       (node.module == "engine.strategy" and names == ["State"]) or
                       (node.module == "__future__" and names == ["annotations"]))
            if node.level or not allowed or any(name.startswith("_") or name == "*" for name in names):
                raise ValueError("Bot uses an unsupported import. See docs/RESEARCH.md.")
        if isinstance(node, (ast.Global, ast.Nonlocal)):
            raise ValueError("Keep decisions self-contained.")
        if isinstance(node, ast.Name) and (node.id in forbidden or node.id.startswith("__")):
            raise ValueError(f"Unsupported name {node.id} in bot.py.")
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            raise ValueError("Private attributes are unavailable to bots.")
