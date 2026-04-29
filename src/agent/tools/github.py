# src/agent/tools/github.py — Phase 3
# FIX BUG 1: Git safe.directory for Windows ownership errors
# FIX BUG 2: create_branch duplicate call guard

import os
import subprocess
import requests
from pathlib import Path
from langchain_core.tools import tool
from src.utils.logger import logger

GITHUB_TOKEN      = os.getenv("GITHUB_TOKEN", "").strip()
DEFAULT_CLONE_DIR = Path(os.getenv("DEFAULT_CLONE_DIR", str(Path.home() / "Projects")))
DEFAULT_CLONE_DIR.mkdir(parents=True, exist_ok=True)

GITHUB_API = "https://api.github.com"
HEADERS = {
    "Authorization": f"Bearer {GITHUB_TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
} if GITHUB_TOKEN else {}


def _fix_git_ownership(path: Path) -> None:
    """
    FIX BUG 1: On Windows, git refuses to run in directories owned by a
    different user (e.g. cloned as admin, running as user).
    Adding the path to safe.directory fixes all git commands instantly.
    """
    try:
        subprocess.run(
            ["git", "config", "--global", "--add",
             "safe.directory", str(path).replace("\\", "/")],
            capture_output=True, timeout=10
        )
        logger.debug(f"[GitHub] Added safe.directory: {path}")
    except Exception as e:
        logger.debug(f"[GitHub] safe.directory fix skipped: {e}")


def _run(cmd: list[str], cwd: str | Path | None = None) -> tuple[bool, str]:
    """Run a shell command. Auto-fixes ownership errors on first failure."""
    try:
        result = subprocess.run(
            cmd, cwd=str(cwd) if cwd else None,
            capture_output=True, text=True, timeout=60,
        )
        if result.returncode == 0:
            return True, result.stdout.strip()

        err = result.stderr.strip() or result.stdout.strip()

        # FIX BUG 1: auto-fix ownership and retry once
        if "unsafe repository" in err or "dubious ownership" in err:
            logger.info(f"[GitHub] Git ownership error detected — fixing safe.directory...")
            if cwd:
                _fix_git_ownership(Path(cwd))
            # Also add global wildcard as fallback
            subprocess.run(
                ["git", "config", "--global", "--add", "safe.directory", "*"],
                capture_output=True, timeout=10
            )
            # Retry the command
            result2 = subprocess.run(
                cmd, cwd=str(cwd) if cwd else None,
                capture_output=True, text=True, timeout=60,
            )
            if result2.returncode == 0:
                return True, result2.stdout.strip()
            return False, result2.stderr.strip()

        return False, err

    except FileNotFoundError:
        return False, f"'{cmd[0]}' not found. Is git installed and on PATH?"
    except subprocess.TimeoutExpired:
        return False, "Command timed out after 60 seconds."
    except Exception as e:
        return False, str(e)


def _gh_get(endpoint: str) -> dict | list | None:
    if not GITHUB_TOKEN:
        return None
    try:
        r = requests.get(f"{GITHUB_API}{endpoint}", headers=HEADERS, timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        logger.error(f"[GitHub API] {e}")
        return None


def _resolve(path: str, repo_name: str = "") -> Path:
    """Resolve path or repo name to absolute Path."""
    p = Path(path) if path else Path("")
    if p.is_absolute() and p.exists():
        return p
    # Try by repo name in DEFAULT_CLONE_DIR
    name = repo_name or path
    candidate = DEFAULT_CLONE_DIR / name
    if candidate.exists():
        return candidate
    # Try path as-is relative to DEFAULT_CLONE_DIR
    candidate2 = DEFAULT_CLONE_DIR / path
    if candidate2.exists():
        return candidate2
    return p


# ── Tools ──────────────────────────────────────────────────────────────────────

@tool
def clone_repo(url: str, target_dir: str = "") -> str:
    """Clone a GitHub repository. url: full GitHub URL."""
    repo_name  = url.rstrip("/").split("/")[-1].removesuffix(".git")
    clone_path = Path(target_dir) / repo_name if target_dir else DEFAULT_CLONE_DIR / repo_name

    if clone_path.exists():
        return f"'{repo_name}' already exists at {clone_path}. Want me to open it in VSCode?"

    logger.info(f"[GitHub] Cloning {url} → {clone_path}")
    ok, out = _run(["git", "clone", url, str(clone_path)])
    if ok:
        _fix_git_ownership(clone_path)  # pre-fix before any future git ops
        return f"Cloned '{repo_name}' to {clone_path}. Want me to open it in VSCode?"
    return f"Clone failed: {out}"


@tool
def open_in_vscode(path: str) -> str:
    """Open a folder or file in Visual Studio Code."""
    p = _resolve(path)
    if not p.exists():
        return f"Path not found: {p}. Please provide the full path."

    logger.info(f"[VSCode] Opening {p}")
    ok, out = _run(["code", str(p)])
    if ok or out == "":
        return f"Opening '{p.name}' in VSCode."

    # Windows fallback paths
    for vsc in [
        Path(os.environ.get("LOCALAPPDATA","")) / "Programs/Microsoft VS Code/bin/code.cmd",
        Path("C:/Program Files/Microsoft VS Code/bin/code.cmd"),
    ]:
        if vsc.exists():
            _run([str(vsc), str(p)])
            return f"Opening '{p.name}' in VSCode."

    return f"Could not launch VSCode automatically. Try: code \"{p}\""


@tool
def git_status(path: str = "") -> str:
    """Show git status of a repository."""
    p = _resolve(path)
    if not p.exists() or not (p / ".git").exists():
        # Search for any git repo in DEFAULT_CLONE_DIR
        git_dirs = list(DEFAULT_CLONE_DIR.glob("*/.git"))
        if git_dirs:
            p = git_dirs[0].parent
        else:
            return f"No git repository found at '{path}'. Is it cloned locally?"

    _fix_git_ownership(p)
    ok, out = _run(["git", "status", "--short", "--branch"], cwd=p)
    if not ok:
        return f"Git status failed: {out}"
    return f"Status for '{p.name}':\n{out}" if out.strip() else f"'{p.name}' is clean."


@tool
def git_commit(path: str, message: str, stage_all: bool = True) -> str:
    """Stage and commit changes. path: repo path. message: commit message."""
    p = _resolve(path)
    if not p.exists():
        return f"Repository not found: {path}"
    _fix_git_ownership(p)
    if stage_all:
        ok, out = _run(["git", "add", "-A"], cwd=p)
        if not ok:
            return f"git add failed: {out}"
    ok, out = _run(["git", "commit", "-m", message], cwd=p)
    if ok:
        return f"Committed in '{p.name}': \"{message}\""
    if "nothing to commit" in out:
        return f"Nothing to commit in '{p.name}' — working tree clean."
    return f"Commit failed: {out}"


@tool
def git_push(path: str, branch: str = "") -> str:
    """Push commits to GitHub."""
    p = _resolve(path)
    if not p.exists():
        return f"Repository not found: {path}"
    _fix_git_ownership(p)
    cmd = ["git", "push"] + (["origin", branch] if branch else [])
    ok, out = _run(cmd, cwd=p)
    if ok:
        return f"Pushed '{p.name}' to GitHub."
    if "upstream" in out:
        ok2, out2 = _run(["git", "push", "--set-upstream", "origin",
                           branch or "HEAD"], cwd=p)
        if ok2:
            return f"Pushed '{p.name}' and set upstream."
        return f"Push failed: {out2}"
    return f"Push failed: {out}"


@tool
def git_pull(path: str) -> str:
    """Pull latest changes from remote."""
    p = _resolve(path)
    if not p.exists():
        return f"Repository not found: {path}"
    _fix_git_ownership(p)
    ok, out = _run(["git", "pull"], cwd=p)
    return f"Pulled '{p.name}': {out or 'already up to date'}" if ok else f"Pull failed: {out}"


@tool
def create_branch(path: str, branch_name: str, checkout: bool = True) -> str:
    """
    Create a new git branch.
    FIX BUG 2: returns early with clear message if branch already exists,
    preventing the LLM from retrying and causing duplicate calls.
    """
    p = _resolve(path)
    if not p.exists():
        return f"Repository not found: {path}"
    _fix_git_ownership(p)

    # Check if branch already exists to prevent duplicate creation
    ok_check, existing = _run(["git", "branch", "--list", branch_name], cwd=p)
    if ok_check and existing.strip():
        return f"Branch '{branch_name}' already exists in '{p.name}'."

    cmd = ["git", "checkout", "-b", branch_name] if checkout else ["git", "branch", branch_name]
    ok, out = _run(cmd, cwd=p)
    if ok:
        action = "Created and switched to" if checkout else "Created"
        return f"{action} branch '{branch_name}' in '{p.name}'."
    return f"Branch creation failed: {out}"


@tool
def list_branches(path: str) -> str:
    """List all branches in a git repository."""
    p = _resolve(path)
    if not p.exists():
        return f"Repository not found: {path}"
    _fix_git_ownership(p)
    ok, out = _run(["git", "branch", "-a"], cwd=p)
    if not ok:
        return f"Failed to list branches: {out}"
    branches = [b.strip() for b in out.splitlines() if b.strip()]
    current  = next((b[2:] for b in branches if b.startswith("* ")), "unknown")
    local    = [b.lstrip("* ") for b in branches if not b.startswith("remotes/")]
    return f"Current: {current}\nAll local branches: {', '.join(local)}"


@tool
def git_log(path: str, limit: int = 5) -> str:
    """Show last N commits. If no path given, uses most recently updated local repo."""
    # If no path, find most recently modified repo in DEFAULT_CLONE_DIR
    if not path:
        repos = [d for d in DEFAULT_CLONE_DIR.iterdir()
                 if d.is_dir() and (d / ".git").exists()]
        if not repos:
            return "No local repositories found. Clone one first."
        p = max(repos, key=lambda d: d.stat().st_mtime)
        logger.info(f"[GitHub] git_log using most recent repo: {p.name}")
    else:
        p = _resolve(path)
        if not p.exists():
            return f"Repository not found: {path}"

    _fix_git_ownership(p)
    ok, out = _run(
        ["git", "log", f"--max-count={limit}", "--pretty=format:%h  %s  (%ar)"],
        cwd=p
    )
    if not ok:
        return f"git log failed: {out}"
    return f"Last {limit} commits in '{p.name}':\n{out}"


@tool
def github_search_repos(query: str, limit: int = 5) -> str:
    """Search GitHub for public repositories."""
    if not GITHUB_TOKEN:
        return "Requires GITHUB_TOKEN in .env — get free at github.com/settings/tokens"
    try:
        r = requests.get(
            f"{GITHUB_API}/search/repositories",
            headers=HEADERS,
            params={"q": query, "sort": "stars", "per_page": limit},
            timeout=10,
        )
        r.raise_for_status()
        items = r.json().get("items", [])
        if not items:
            return f"No repositories found for '{query}'."
        lines = []
        for repo in items:
            lines.append(
                f"• {repo['full_name']} ⭐{repo.get('stargazers_count',0)}\n"
                f"  {repo.get('description') or 'No description'}\n"
                f"  {repo.get('clone_url','')}"
            )
        return f"Top results for '{query}':\n\n" + "\n\n".join(lines)
    except Exception as e:
        return f"Search error: {e}"


@tool
def list_my_repos(limit: int = 8) -> str:
    """List your GitHub repositories (requires GITHUB_TOKEN)."""
    if not GITHUB_TOKEN:
        return "Requires GITHUB_TOKEN in .env."
    data = _gh_get(f"/user/repos?sort=updated&per_page={limit}")
    if not data:
        return "Could not fetch repos. Check GITHUB_TOKEN."
    lines = []
    for repo in data:
        private = "🔒" if repo.get("private") else "🌐"
        lang    = repo.get("language") or "—"
        lines.append(
            f"{private} {repo['full_name']}  [{lang}]\n"
            f"   {repo.get('clone_url','')}"
        )
    return f"Your {len(lines)} most recent repos:\n\n" + "\n\n".join(lines)


@tool
def list_repo_structure(path: str, max_depth: int = 2) -> str:
    """Show the folder/file tree of a cloned repository."""
    p = _resolve(path)
    if not p.exists():
        return f"Repository not found: {path}"

    lines = [f"📁 {p.name}/"]
    SKIP  = {".git","__pycache__","node_modules",".venv","venv",".pytest_cache"}

    def _tree(folder: Path, prefix: str, depth: int):
        if depth > max_depth:
            return
        try:
            items = sorted(folder.iterdir(),
                           key=lambda x: (x.is_file(), x.name.lower()))
        except PermissionError:
            return
        items = [i for i in items if i.name not in SKIP]
        for i, item in enumerate(items[:30]):
            conn = "└── " if i == len(items)-1 else "├── "
            icon = "📁" if item.is_dir() else "📄"
            lines.append(f"{prefix}{conn}{icon} {item.name}")
            if item.is_dir():
                ext = "    " if i == len(items)-1 else "│   "
                _tree(item, prefix + ext, depth + 1)

    _tree(p, "", 1)
    if len(lines) > 50:
        lines = lines[:50] + ["  … (truncated)"]
    return "\n".join(lines)


@tool
def github_repo_info(repo_full_name: str) -> str:
    """
    Get info about a GitHub repo by full name (e.g. 'mohitrock850/YAHOO-Finance-News-Scraper').
    Use when user asks about a repo not cloned locally.
    """
    if not GITHUB_TOKEN:
        return "Requires GITHUB_TOKEN in .env."
    data = _gh_get(f"/repos/{repo_full_name}")
    if not data:
        return f"Could not find '{repo_full_name}' on GitHub."

    commits_data = _gh_get(f"/repos/{repo_full_name}/commits?per_page=3") or []
    commits = []
    for c in commits_data:
        msg = c.get("commit", {}).get("message", "").splitlines()[0]
        sha = c.get("sha", "")[:7]
        commits.append(f"  {sha} — {msg}")

    result = (
        f"Repo: {repo_full_name}\n"
        f"Description: {data.get('description') or 'No description'}\n"
        f"Language: {data.get('language','—')} | "
        f"Stars: {data.get('stargazers_count',0)} | "
        f"Open issues: {data.get('open_issues_count',0)}\n"
        f"Default branch: {data.get('default_branch','main')} | "
        f"Last updated: {data.get('updated_at','')[:10]}\n"
    )
    if commits:
        result += "Recent commits:\n" + "\n".join(commits)

    clone_path = DEFAULT_CLONE_DIR / repo_full_name.split("/")[-1]
    if not clone_path.exists():
        result += "\n\nNot cloned locally. Say 'clone it' to download."
    return result