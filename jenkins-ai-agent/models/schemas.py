from typing import Any, Dict

from pydantic import BaseModel, Field


class JenkinsFailureRequest(BaseModel):
    job_name: str
    build_number: str
    build_url: str
    build_result: str
    agent_name: str
    failed_stage: str
    failure_message: str


class RBACPermission(BaseModel):
    allowed: bool | None = None
    status: str | None = None


class RBACSummary(BaseModel):
    identity: str | None = None
    service_account: str | None = None
    service_account_namespace: str | None = None
    target_namespace: str | None = None
    permissions: Dict[str, RBACPermission] = Field(default_factory=dict)


class JenkinsFacts(BaseModel):
    job_name: str | None = None
    build_number: str | None = None
    build_result: str | None = None
    failed_stage: str | None = None
    agent_name: str | None = None
    failure_message: str | None = None

    pod_name: str | None = None
    pod_namespace: str | None = None
    pod_phase: str | None = None
    service_account: str | None = None

    rbac: RBACSummary | None = None


class AgentDiagnosisResponse(BaseModel):
    facts: JenkinsFacts
    agent_analysis: str