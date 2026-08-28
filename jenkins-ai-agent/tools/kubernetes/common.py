import subprocess
from typing import Any

from config import KUBECTL_TIMEOUT


def run_kubectl(args: list[str]) -> dict[str, Any]:
    command = ["kubectl", *args]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=KUBECTL_TIMEOUT,
        )
    except FileNotFoundError:
        return {
            "status": "KUBECTL_NOT_FOUND",
            "command": command,
            "return_code": None,
            "stdout": "",
            "stderr": "kubectl was not found.",
        }
    except subprocess.TimeoutExpired:
        return {
            "status": "TIMEOUT",
            "command": command,
            "return_code": None,
            "stdout": "",
            "stderr": "kubectl command timed out.",
        }
    except Exception as exc:
        return {
            "status": "ERROR",
            "command": command,
            "return_code": None,
            "stdout": "",
            "stderr": str(exc),
        }

    stdout = result.stdout.strip()
    stderr = result.stderr.strip()

    if result.returncode != 0:
        return {
            "status": "KUBECTL_ERROR",
            "command": command,
            "return_code": result.returncode,
            "stdout": stdout,
            "stderr": stderr,
        }

    return {
        "status": "COMMAND_SUCCEEDED",
        "command": command,
        "return_code": 0,
        "stdout": stdout,
        "stderr": stderr,
    }