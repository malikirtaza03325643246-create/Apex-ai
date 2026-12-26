"""Run AI-written Python in a locked-down container: no network, no secrets, read-only."""
import os, shutil, subprocess, tempfile
from pathlib import Path

IMAGE = "python:3.12-slim"

def run(solution, check, runner=subprocess.run):
    """Returns (True|False|None, detail). None means it could not be run."""
    if not shutil.which("docker"):
        return None, "no container runtime; code not executed"
    with tempfile.TemporaryDirectory() as d:
        os.chmod(d, 0o755)
        Path(d, "solution.py").write_text(solution)
        Path(d, "check.py").write_text(check)
        try:
            if runner(["docker", "pull", "-q", IMAGE], capture_output=True, timeout=120).returncode:
                return None, "could not pull the sandbox image"
            done = runner(["docker", "run", "--rm", "--network", "none", "--read-only", "--cap-drop", "ALL",
                           "--security-opt", "no-new-privileges", "--user", "65534", "--memory", "256m",
                           "--cpus", "1", "--pids-limit", "64", "-v", f"{d}:/work:ro", "-w", "/work",
                           IMAGE, "timeout", "30", "python", "-B", "check.py"],
                          capture_output=True, text=True, timeout=90)
        except subprocess.TimeoutExpired:
            return False, "timed out"
    return done.returncode == 0, (done.stdout + done.stderr)[-600:]
