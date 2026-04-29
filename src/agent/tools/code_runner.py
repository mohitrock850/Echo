# src/agent/tools/code_runner.py — Phase 4
# FIX: validate + auto-fix unbalanced parentheses before running

import os, sys, subprocess, tempfile, textwrap
from pathlib import Path
from langchain_core.tools import tool
from src.utils.logger import logger

EXECUTION_TIMEOUT = 30
MAX_OUTPUT_CHARS  = 1000


def _truncate(text: str) -> str:
    if len(text) > MAX_OUTPUT_CHARS:
        return text[:MAX_OUTPUT_CHARS] + f"\n... (truncated at {MAX_OUTPUT_CHARS} chars)"
    return text


def _balance_parens(code: str) -> str:
    """Auto-fix unbalanced parentheses — most common LLM code generation error."""
    opens  = code.count("(")
    closes = code.count(")")
    if opens > closes:
        code += ")" * (opens - closes)
    return code


def _validate_code(code: str) -> tuple[bool, str]:
    """Compile-check the code before running. Returns (ok, error_msg)."""
    try:
        compile(code, "<string>", "exec")
        return True, ""
    except SyntaxError as e:
        return False, f"Syntax error on line {e.lineno}: {e.msg}"


@tool
def run_python_code(code: str) -> str:
    """
    Execute a Python code snippet and return the output.
    Auto-fixes common syntax issues before running.
    code: valid Python code to execute
    """
    logger.info(f"[CodeRunner] Executing Python snippet ({len(code)} chars)")

    # Auto-fix unbalanced parentheses
    code = _balance_parens(textwrap.dedent(code).strip())

    # Validate before running
    ok, err = _validate_code(code)
    if not ok:
        return f"Code has a syntax error and couldn't run: {err}"

    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write(code)
            tmp_path = f.name

        result = subprocess.run(
            [sys.executable, tmp_path],
            capture_output=True, text=True,
            timeout=EXECUTION_TIMEOUT, cwd=os.getcwd(),
        )

        stdout = result.stdout.strip()
        stderr = result.stderr.strip()

        if result.returncode == 0:
            return f"Result: {_truncate(stdout or '(no output)')}"
        lines = (stderr or stdout).splitlines()
        short = "\n".join(lines[-5:]) if len(lines) > 5 else (stderr or stdout)
        return f"Code failed: {_truncate(short)}"

    except subprocess.TimeoutExpired:
        return f"Code timed out after {EXECUTION_TIMEOUT} seconds."
    except Exception as e:
        return f"Could not run code: {e}"
    finally:
        try: os.unlink(tmp_path)
        except Exception: pass


@tool
def run_python_file(file_path: str, args: str = "") -> str:
    """Run an existing Python script file."""
    p = Path(file_path)
    if not p.exists():
        p2 = Path(os.getcwd()) / file_path
        if p2.exists(): p = p2
        else: return f"File not found: {file_path}"
    if p.suffix != ".py":
        return f"'{p.name}' is not a Python file."
    logger.info(f"[CodeRunner] Running file: {p}")
    cmd = [sys.executable, str(p)] + (args.split() if args else [])
    try:
        result = subprocess.run(cmd, capture_output=True, text=True,
                                timeout=EXECUTION_TIMEOUT, cwd=str(p.parent))
        stdout = result.stdout.strip()
        stderr = result.stderr.strip()
        if result.returncode == 0:
            return f"'{p.name}' ran successfully:\n{_truncate(stdout or '(no output)')}"
        lines = (stderr or stdout).splitlines()
        short = "\n".join(lines[-5:]) if len(lines) > 5 else (stderr or stdout)
        return f"'{p.name}' failed:\n{_truncate(short)}"
    except subprocess.TimeoutExpired:
        return f"Script timed out after {EXECUTION_TIMEOUT} seconds."
    except Exception as e:
        return f"Could not run file: {e}"


@tool
def run_shell_command(command: str, working_dir: str = "") -> str:
    """Run a shell command. e.g. 'pip list', 'dir', 'echo hello'"""
    logger.info(f"[CodeRunner] Shell: {command}")
    BLOCKED = ["rm -rf","del /f /s","format c","shutdown /s","mkfs",":(){:|:&};:"]
    for b in BLOCKED:
        if b.lower() in command.lower():
            return "That command is blocked for safety."
    try:
        result = subprocess.run(command, shell=True, capture_output=True,
                                text=True, timeout=30, cwd=working_dir or None)
        output = (result.stdout or result.stderr or "").strip()
        status = "succeeded" if result.returncode == 0 else "failed"
        return f"Command {status}:\n{_truncate(output)}" if output else "Command completed (no output)."
    except subprocess.TimeoutExpired:
        return "Command timed out after 30 seconds."
    except Exception as e:
        return f"Command failed: {e}"