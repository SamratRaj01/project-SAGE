# Starts the API and the frontend dev server together; Ctrl+C stops both. Run with the venv python.

import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WAIT_SECONDS = 180


def api_ready(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2):
            return True
    except OSError:
        return False


def stop(proc: subprocess.Popen[bytes]) -> None:
    if proc.poll() is not None:
        return
    # On Windows npm runs node as a child process; only taskkill /T stops the whole tree.
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def main() -> int:
    npm = shutil.which("npm")
    if npm is None:
        print("npm not found. Install Node.js first.", file=sys.stderr)
        return 1
    if not (ROOT / "frontend" / "node_modules").is_dir():
        subprocess.run([npm, "--prefix", "frontend", "install"], cwd=ROOT, check=True)

    port = os.environ.get("API_PORT", "8000")
    health = f"http://127.0.0.1:{port}/api/health"
    procs: list[subprocess.Popen[bytes]] = []
    try:
        api = subprocess.Popen(
            [sys.executable, "-m", "sustaincheck", "serve", "--port", port], cwd=ROOT
        )
        procs.append(api)

        print("Waiting for the API (loading the embedding model)...")
        deadline = time.monotonic() + WAIT_SECONDS
        while not api_ready(health):
            if api.poll() is not None:
                print("The API exited during startup.", file=sys.stderr)
                return 1
            if time.monotonic() > deadline:
                print(f"The API didn't answer within {WAIT_SECONDS} s.", file=sys.stderr)
                return 1
            time.sleep(1)

        print(f"API ready on :{port}. Starting the frontend...")
        env = {**os.environ, "VITE_API_TARGET": f"http://127.0.0.1:{port}"}
        web = subprocess.Popen([npm, "--prefix", "frontend", "run", "dev"], cwd=ROOT, env=env)
        procs.append(web)

        while all(p.poll() is None for p in procs):
            time.sleep(0.5)
        return 1
    except KeyboardInterrupt:
        return 130
    finally:
        for p in reversed(procs):
            stop(p)


if __name__ == "__main__":
    sys.exit(main())
