import json
from typing import Any

from config import KUBERNETES_NAMESPACE
from tools.kubernetes.common import run_kubectl


def inspect_pod(
    pod_name: str | None,
    namespace: str = KUBERNETES_NAMESPACE,
) -> dict[str, Any]:
    if not pod_name:
        return {
            "status": "NOT_PERFORMED",
            "reason": "Agent name was not provided.",
        }

    result = run_kubectl([
        "get",
        "pod",
        pod_name,
        "-n",
        namespace,
        "-o",
        "json",
    ])

    if result["status"] == "KUBECTL_ERROR":
        error = result.get("stderr", "").lower()

        if "notfound" in error or "not found" in error:
            return {
                "status": "POD_NOT_FOUND",
                "pod": pod_name,
                "namespace": namespace,
                "causal_significance": "NONE_ESTABLISHED",
                "message": (
                    "The ephemeral Jenkins agent pod is no longer available."
                ),
            }

    if result["status"] != "COMMAND_SUCCEEDED":
        return result

    try:
        pod = json.loads(result["stdout"])
    except json.JSONDecodeError:
        return {
            "status": "PARSE_ERROR",
            "pod": pod_name,
            "namespace": namespace,
        }

    status = pod.get("status", {})
    spec = pod.get("spec", {})

    containers = []

    for container in status.get("containerStatuses", []):
        containers.append({
            "name": container.get("name"),
            "image": container.get("image"),
            "ready": container.get("ready"),
            "restart_count": container.get("restartCount"),
            "state": container.get("state", {}),
            "last_state": container.get("lastState", {}),
        })

    return {
        "status": "INSPECTION_SUCCEEDED",
        "pod": pod_name,
        "namespace": namespace,
        "pod_phase": status.get("phase"),
        "service_account": spec.get("serviceAccountName"),
        "containers": containers,
        "conditions": status.get("conditions", []),
    }