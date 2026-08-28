from typing import Any

from config import KUBERNETES_NAMESPACE
from tools.kubernetes.common import run_kubectl


def describe_pod(
    pod_name: str | None,
    namespace: str = KUBERNETES_NAMESPACE,
) -> dict[str, Any]:
    if not pod_name:
        return {
            "status": "NOT_PERFORMED",
            "reason": "Agent name was not provided.",
        }

    return run_kubectl([
        "describe",
        "pod",
        pod_name,
        "-n",
        namespace,
    ])