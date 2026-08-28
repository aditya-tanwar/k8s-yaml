import json
import re
from typing import Any

from openai import OpenAI

from config import (
    MODEL,
    MODEL_RUNNER_URL,
    KUBERNETES_NAMESPACE,
)

from tools.jenkins.console_log import fetch_console_log
from tools.kubernetes.pod import inspect_pod
from tools.kubernetes.describe import describe_pod
from tools.kubernetes.events import get_pod_events
from tools.kubernetes.rbac import check_rbac


class DevOpsAgent:
    """
    Evidence-first Jenkins/Kubernetes troubleshooting agent.

    The agent separates:

      1. Jenkins build evidence
      2. Kubernetes runtime evidence
      3. Kubernetes authorization evidence

    Kubernetes agents are ephemeral, so live evidence is collected
    while the agent pod exists.

    IMPORTANT:

    Full evidence is kept internally for diagnosis.

    Only compact facts are returned to FastAPI/Jenkins.
    This prevents the API response from containing the complete
    Jenkins console log, kubectl describe output, and Kubernetes events.
    """

    def __init__(self) -> None:

        self.client = OpenAI(
            base_url=MODEL_RUNNER_URL,
            api_key="not-needed",
        )

    # ================================================================
    # MAIN INVESTIGATION
    # ================================================================

    def investigate(
        self,
        request: Any,
    ) -> dict[str, Any]:

        print("\n========================================")
        print("JENKINS AI DEVOPS AGENT")
        print("========================================")

        print(f"Job: {request.job_name}")
        print(f"Build: {request.build_number}")
        print(f"Agent: {request.agent_name}")
        print(f"Failed stage: {request.failed_stage}")

        # ------------------------------------------------------------
        # 1. Jenkins console
        # ------------------------------------------------------------

        console = fetch_console_log(
            request.job_name,
            request.build_number,
        )

        print("\n========================================")
        print("JENKINS CONSOLE LOG")
        print("========================================")

        print(f"Status: {console.get('status')}")
        print(f"URL: {console.get('url')}")
        print(f"Log size: {console.get('size', 0)}")

        # ------------------------------------------------------------
        # If Jenkins console cannot be retrieved, stop here.
        # ------------------------------------------------------------

        if console.get("status") != "SUCCESS":

            diagnosis = self._insufficient_evidence(
                request,
                console,
            )

            return {
                "facts": self._build_compact_facts(
                    request=request,
                    console=console,
                    pod=None,
                    rbac=None,
                ),
                "agent_analysis": diagnosis,
            }

        console_log = console.get(
            "console_log",
            "",
        )

        # ------------------------------------------------------------
        # 2. Kubernetes investigation
        # ------------------------------------------------------------

        print("\n========================================")
        print("KUBERNETES INVESTIGATION")
        print("========================================")

        pod = inspect_pod(
            request.agent_name,
            KUBERNETES_NAMESPACE,
        )

        print(
            f"[Tool] inspect_pod -> "
            f"{pod.get('status')}"
        )

        describe = describe_pod(
            request.agent_name,
            KUBERNETES_NAMESPACE,
        )

        print(
            f"[Tool] describe_pod -> "
            f"{describe.get('status')}"
        )

        events = get_pod_events(
            request.agent_name,
            KUBERNETES_NAMESPACE,
        )

        print(
            f"[Tool] get_pod_events -> "
            f"{events.get('status')}"
        )

        # ------------------------------------------------------------
        # 3. RBAC investigation
        # ------------------------------------------------------------

        rbac = self._maybe_check_rbac(
            console_log,
            pod,
        )

        if rbac is not None:

            print(
                f"[Tool] check_rbac -> "
                f"{rbac.get('status')}"
            )

        # ------------------------------------------------------------
        # 4. FULL INTERNAL EVIDENCE
        #
        # This is what Qwen receives.
        #
        # It is NOT returned directly to Jenkins.
        # ------------------------------------------------------------

        evidence = {
            "jenkins_console": {
                "status": console.get("status"),
                "url": console.get("url"),
                "job_name": request.job_name,
                "build_number": request.build_number,
                "build_url": request.build_url,
                "build_result": request.build_result,
                "agent_name": request.agent_name,
                "failed_stage": request.failed_stage,
                "failure_message": request.failure_message,
                "console_log": console_log,
            },

            "kubernetes_pod_inspection": pod,

            "kubernetes_pod_description": describe,

            "kubernetes_pod_events": events,

            "kubernetes_rbac_check": rbac,
        }

        # ------------------------------------------------------------
        # 5. LLM diagnosis
        # ------------------------------------------------------------

        print("\n========================================")
        print("SENDING EVIDENCE TO QWEN")
        print("========================================")

        diagnosis = self._diagnose(
            evidence,
        )

        print("\n========================================")
        print("AGENT DIAGNOSIS")
        print("========================================")

        print(diagnosis)

        # ------------------------------------------------------------
        # 6. COMPACT API RESPONSE
        #
        # Full evidence stays internal.
        # Jenkins gets only useful facts.
        # ------------------------------------------------------------

        compact_facts = self._build_compact_facts(
            request=request,
            console=console,
            pod=pod,
            rbac=rbac,
        )

        return {
            "facts": compact_facts,
            "agent_analysis": diagnosis,
        }

    # ================================================================
    # COMPACT FACTS
    # ================================================================

    def _build_compact_facts(
        self,
        request: Any,
        console: dict[str, Any],
        pod: dict[str, Any] | None,
        rbac: dict[str, Any] | None,
    ) -> dict[str, Any]:

        facts: dict[str, Any] = {
            "job_name": request.job_name,
            "build_number": request.build_number,
            "build_result": request.build_result,
            "failed_stage": request.failed_stage,
            "agent_name": request.agent_name,
            "failure_message": request.failure_message,

            "console_log": {
                "status": console.get("status"),
                "url": console.get("url"),
                "size": console.get("size", 0),
            },
        }

        # ------------------------------------------------------------
        # Kubernetes pod facts
        # ------------------------------------------------------------

        if pod is not None:

            facts["pod"] = {
                "name": (
                    pod.get("pod")
                    or pod.get("name")
                ),
                "namespace": pod.get(
                    "namespace",
                    KUBERNETES_NAMESPACE,
                ),
                "status": pod.get("status"),
                "phase": pod.get("phase"),
                "pod_phase": pod.get("pod_phase"),
                "service_account": pod.get(
                    "service_account"
                ),
            }

        else:

            facts["pod"] = None

        # ------------------------------------------------------------
        # RBAC facts
        # ------------------------------------------------------------

        facts["rbac"] = self._compact_rbac(
            rbac,
        )

        return facts

    @staticmethod
    def _compact_rbac(
        rbac: dict[str, Any] | None,
    ) -> dict[str, Any] | None:

        if rbac is None:
            return None

        compact: dict[str, Any] = {
            "status": rbac.get("status"),
            "identity": rbac.get("identity"),
            "service_account": rbac.get(
                "service_account"
            ),
            "service_account_namespace": rbac.get(
                "service_account_namespace"
            ),
            "target_namespace": rbac.get(
                "target_namespace"
            ),
        }

        permissions = rbac.get(
            "permissions",
            {},
        )

        compact_permissions: dict[str, Any] = {}

        for resource, result in permissions.items():

            if not isinstance(result, dict):
                continue

            compact_permissions[resource] = {
                "allowed": result.get("allowed"),
                "return_code": result.get(
                    "return_code"
                ),
            }

        compact["permissions"] = compact_permissions

        return compact

    # ================================================================
    # RBAC
    # ================================================================

    def _maybe_check_rbac(
        self,
        console_log: str,
        pod: dict[str, Any],
    ) -> dict[str, Any] | None:

        markers = (
            "forbidden",
            "is forbidden",
            "cannot create resource",
            "cannot update resource",
            "cannot patch resource",
            "cannot delete resource",
            "unauthorized",
        )

        if not any(
            marker in console_log.lower()
            for marker in markers
        ):
            return None

        service_account = pod.get(
            "service_account"
        )

        service_account_namespace = pod.get(
            "namespace",
            KUBERNETES_NAMESPACE,
        )

        if not service_account:

            return {
                "status": "NOT_PERFORMED",
                "reason": (
                    "RBAC error detected, but the "
                    "ServiceAccount could not be determined."
                ),
            }

        target_namespace = (
            self._extract_target_namespace(
                console_log
            )
        )

        if not target_namespace:

            return {
                "status": "NOT_PERFORMED",
                "reason": (
                    "RBAC error detected, but target "
                    "namespace could not be determined."
                ),
            }

        resources = (
            self._extract_rbac_resources(
                console_log
            )
        )

        if not resources:

            return {
                "status": "NOT_PERFORMED",
                "reason": (
                    "RBAC error detected, but no explicit "
                    "resource was found."
                ),
            }

        return check_rbac(
            service_account=service_account,
            service_account_namespace=(
                service_account_namespace
            ),
            target_namespace=target_namespace,
            resources=resources,
        )

    # ================================================================
    # TARGET NAMESPACE EXTRACTION
    # ================================================================

    @staticmethod
    def _extract_target_namespace(
        console_log: str,
    ) -> str | None:

        patterns = (
            r'in the namespace\s+"([^"]+)"',
            r'in namespace\s+"([^"]+)"',
        )

        for pattern in patterns:

            match = re.search(
                pattern,
                console_log,
                flags=re.IGNORECASE,
            )

            if match:
                return match.group(1)

        return None

    # ================================================================
    # RBAC RESOURCE EXTRACTION
    # ================================================================

    @staticmethod
    def _extract_rbac_resources(
        console_log: str,
    ) -> list[str]:

        resources: list[str] = []

        matches = re.findall(
            r'cannot\s+(?:create|update|patch|delete)'
            r'\s+resource\s+"([^"]+)"',
            console_log,
            flags=re.IGNORECASE,
        )

        aliases = {
            "deployment": "deployments",
            "deployment.apps": "deployments",
            "deployments": "deployments",
            "deployments.apps": "deployments",

            "service": "services",
            "services": "services",

            "pod": "pods",
            "pods": "pods",

            "configmap": "configmaps",
            "configmaps": "configmaps",

            "secret": "secrets",
            "secrets": "secrets",
        }

        for resource in matches:

            normalized = aliases.get(
                resource.strip().lower(),
                resource.strip().lower(),
            )

            if normalized not in resources:
                resources.append(
                    normalized
                )

        return resources

    # ================================================================
    # LLM DIAGNOSIS
    # ================================================================

    def _diagnose(
        self,
        evidence: dict[str, Any],
    ) -> str:

        prompt = f"""
You are a senior DevOps troubleshooting agent specializing in
Jenkins and Kubernetes.

Your job is to determine the most specific root cause that is
directly supported by the evidence.

==================================================
EVIDENCE
==================================================

{json.dumps(evidence, indent=2)}

==================================================
EVIDENCE HIERARCHY
==================================================

Use this hierarchy:

1. JENKINS CONSOLE
   This tells you what actually failed in the pipeline.

2. KUBERNETES POD INSPECTION / DESCRIPTION / EVENTS
   These tell you the runtime state of the ephemeral Jenkins agent.

3. KUBERNETES RBAC CHECK
   This is direct authorization evidence for the tested identity,
   namespace and resource/action.

==================================================
CRITICAL RULES
==================================================

1. Use ONLY the supplied evidence.

2. Never invent commands, errors, permissions, resources,
   containers, images, namespaces, or events.

3. Never claim a tool was used unless its result exists.

4. Preserve evidence provenance.

5. Do not confuse:
   - Jenkins controller
   - Jenkins inbound agent / jnlp
   - Pipeline execution container
   - Kubernetes API
   - Kubernetes ServiceAccount

6. Jenkins Kubernetes agents are EPHEMERAL.

7. A Running/Ready agent pod means the pod was healthy at the
   time of investigation.

8. POD_NOT_FOUND does NOT prove that the pod caused the failure.

9. A successful kubectl investigation command only proves that
   particular investigation command succeeded.

10. If Jenkins contains an explicit Forbidden/RBAC error,
    treat that as primary build evidence.

11. If kubernetes_rbac_check exists, use it as direct authorization
    evidence.

12. Do not claim permissions that were not tested.

13. A kubectl auth can-i result of "no" with return_code 1 is a
    valid authorization denial, not a tool failure.

14. Clearly separate:
    - build failure
    - runtime health
    - authorization failure

15. If evidence is insufficient, say exactly:

    Insufficient evidence to determine the root cause.

16. Give exactly ONE practical next step.

==================================================
FORMAT
==================================================

SUMMARY:
...

ROOT CAUSE:
...

VERIFIED EVIDENCE:
- ...

LIVE KUBERNETES FINDINGS:
- ...

WHAT WE CANNOT DETERMINE:
- ...

NEXT STEP:
...

CONFIDENCE:
High / Medium / Low
"""

        try:

            response = (
                self.client
                .chat.completions.create(
                    model=MODEL,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are an evidence-first "
                                "Jenkins and Kubernetes "
                                "troubleshooting agent. "
                                "Never invent evidence."
                            ),
                        },
                        {
                            "role": "user",
                            "content": prompt,
                        },
                    ],
                    temperature=0,
                    max_tokens=1400,
                )
            )

            content = (
                response
                .choices[0]
                .message
                .content
            )

            if not content:
                return self._model_failure()

            return content.strip()

        except Exception as exc:

            return (
                "SUMMARY:\n"
                "AI diagnosis could not be generated.\n\n"

                "ROOT CAUSE:\n"
                "Insufficient evidence to determine the root cause.\n\n"

                "VERIFIED EVIDENCE:\n"
                "- Evidence collection completed.\n"
                "- The model invocation failed.\n\n"

                "WHAT WE CANNOT DETERMINE:\n"
                "- A model-generated diagnosis.\n\n"

                "NEXT STEP:\n"
                "Check the local model service and retry.\n\n"

                "CONFIDENCE:\n"
                "Low\n\n"

                f"MODEL ERROR: {exc}"
            )

    # ================================================================
    # MODEL FAILURE
    # ================================================================

    @staticmethod
    def _model_failure() -> str:

        return (
            "SUMMARY:\n"
            "AI diagnosis could not be generated.\n\n"

            "ROOT CAUSE:\n"
            "Insufficient evidence to determine the root cause.\n\n"

            "NEXT STEP:\n"
            "Check the local model service and retry.\n\n"

            "CONFIDENCE:\n"
            "Low"
        )

    # ================================================================
    # INSUFFICIENT JENKINS EVIDENCE
    # ================================================================

    @staticmethod
    def _insufficient_evidence(
        request: Any,
        console: dict[str, Any],
    ) -> str:

        return f"""
SUMMARY:
The Jenkins console log could not be retrieved, so the failure
cannot be reliably diagnosed.

ROOT CAUSE:
Insufficient evidence to determine the root cause.

VERIFIED EVIDENCE:
- Job: {request.job_name}
- Build: {request.build_number}
- Failed stage: {request.failed_stage}
- Console log retrieval status: {console.get("status")}
- Console log retrieval error: {console.get("error")}

LIVE KUBERNETES FINDINGS:
- Kubernetes investigation was not used because the primary
  Jenkins failure evidence was unavailable.

WHAT WE CANNOT DETERMINE:
- The exact failed Jenkins command.
- The Jenkins/Kubernetes root cause.

NEXT STEP:
Restore Jenkins console-log retrieval and retry the investigation.

CONFIDENCE:
Low
""".strip()