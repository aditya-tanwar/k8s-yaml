from typing import Any

from tools.kubernetes.common import run_kubectl


def check_rbac(
    service_account: str | None,
    service_account_namespace: str,
    target_namespace: str,
    resources: list[str],
) -> dict[str, Any]:
    """
    Verify Kubernetes RBAC permissions for a ServiceAccount.

    kubectl auth can-i has three relevant outcomes:

        exit code 0 + "yes" -> permission allowed
        exit code 1 + "no"  -> permission denied
        anything else       -> actual command/check error

    The "no" result is therefore a valid authorization result and must
    not be treated as a generic kubectl failure.
    """

    if not service_account:
        return {
            "status": "NOT_PERFORMED",
            "reason": "ServiceAccount was not provided.",
        }

    if not service_account_namespace:
        return {
            "status": "NOT_PERFORMED",
            "reason": "ServiceAccount namespace was not provided.",
        }

    if not target_namespace:
        return {
            "status": "NOT_PERFORMED",
            "reason": "Target namespace was not provided.",
        }

    identity = (
        f"system:serviceaccount:"
        f"{service_account_namespace}:"
        f"{service_account}"
    )

    permissions: dict[str, Any] = {}

    for resource in resources:
        normalized_resource = _normalize_resource(resource)

        result = run_kubectl([
            "auth",
            "can-i",
            "create",
            normalized_resource,
            "--as",
            identity,
            "-n",
            target_namespace,
        ])

        key = f"create_{normalized_resource}"

        return_code = result.get("return_code")
        stdout = (result.get("stdout") or "").strip().lower()

        if return_code == 0 and stdout == "yes":
            permissions[key] = {
                "allowed": True,
                "raw": stdout,
                "return_code": return_code,
            }

        elif return_code == 1 and stdout == "no":
            permissions[key] = {
                "allowed": False,
                "raw": stdout,
                "return_code": return_code,
            }

        else:
            permissions[key] = {
                "allowed": None,
                "raw": stdout,
                "status": "AUTHORIZATION_CHECK_ERROR",
                "return_code": return_code,
                "stderr": result.get("stderr"),
            }

    return {
        "status": "RBAC_CHECK_COMPLETE",
        "identity": identity,
        "service_account": service_account,
        "service_account_namespace": service_account_namespace,
        "target_namespace": target_namespace,
        "permissions": permissions,
    }


def _normalize_resource(resource: str) -> str:
    """
    Normalize common Kubernetes resource names.

    deployments.apps -> deployments
    deployment.apps  -> deployments
    services          -> services
    """

    resource = resource.strip().lower()

    aliases = {
        "deployment": "deployments",
        "deployment.apps": "deployments",
        "deployments.apps": "deployments",
        "deployments": "deployments",

        "service": "services",
        "services": "services",

        "pod": "pods",
        "pods": "pods",

        "configmap": "configmaps",
        "configmaps": "configmaps",

        "secret": "secrets",
        "secrets": "secrets",
    }

    return aliases.get(resource, resource)