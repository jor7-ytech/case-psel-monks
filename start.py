"""Sobe Redis (Docker), FastAPI e Streamlit em um comando. Ctrl+C encerra."""

import signal
import subprocess
import sys
import time
from pathlib import Path

_HERE = Path(__file__).parent
_VENV_PYTHON = _HERE / ".venv" / "Scripts" / "python.exe"
PYTHON = str(_VENV_PYTHON) if _VENV_PYTHON.exists() else sys.executable

_REDIS_CONTAINER = "media-agent-redis"
_procs: list[subprocess.Popen] = []


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def _start_redis() -> None:
    print("Verificando Redis...", end=" ", flush=True)

    exists = _run(["docker", "inspect", "--format", "{{.State.Status}}", _REDIS_CONTAINER])
    if exists.returncode == 0:
        status = exists.stdout.strip()
        if status != "running":
            _run(["docker", "start", _REDIS_CONTAINER])
            print(f"container reiniciado (estava {status}).")
        else:
            print("ja rodando.")
        return

    result = _run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            _REDIS_CONTAINER,
            "-p",
            "6379:6379",
            "redis:alpine",
        ]
    )
    if result.returncode != 0:
        print(f"\nErro ao subir Redis:\n{result.stderr}")
        sys.exit(1)

    for _ in range(10):
        ping = _run(["docker", "exec", _REDIS_CONTAINER, "redis-cli", "ping"])
        if ping.stdout.strip() == "PONG":
            print("container criado e pronto.")
            return
        time.sleep(1)

    print("\nRedis demorou para responder. Verifique com: docker logs", _REDIS_CONTAINER)
    sys.exit(1)


def _shutdown(sig=None, frame=None) -> None:
    print("\nEncerrando servicos...")
    for p in _procs:
        p.terminate()
    for p in _procs:
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
    print("(Redis continua em background. Para parar: docker stop", _REDIS_CONTAINER, ")")
    sys.exit(0)


signal.signal(signal.SIGINT, _shutdown)
signal.signal(signal.SIGTERM, _shutdown)

_start_redis()

_procs.append(
    subprocess.Popen([PYTHON, "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000"])
)
_procs.append(subprocess.Popen([PYTHON, "-m", "streamlit", "run", "ui/app.py"]))

print("\nAPI:  http://localhost:8000/docs")
print("Chat: http://localhost:8501")
print("Ctrl+C para encerrar.\n")

try:
    for p in _procs:
        p.wait()
except KeyboardInterrupt:
    _shutdown()
