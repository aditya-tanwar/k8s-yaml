from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from agent.devops_agent import DevOpsAgent
from models.schemas import (
    AgentDiagnosisResponse,
    JenkinsFailureRequest,
)


app = FastAPI(
    title="Jenkins AI DevOps Agent",
    version="6.0.0",
)


agent = DevOpsAgent()


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "jenkins-ai-devops-agent",
    }


@app.post(
    "/jenkins/failure",
    response_model=AgentDiagnosisResponse,
)
def jenkins_failure(request: JenkinsFailureRequest):

    try:
        result = agent.investigate(request)

        response = AgentDiagnosisResponse.model_validate(result)

        return JSONResponse(
            status_code=200,
            content=jsonable_encoder(response),
        )

    except Exception as exc:

        error_response = {
            "facts": {
                "job_name": request.job_name,
                "build_number": request.build_number,
                "build_result": request.build_result,
                "failed_stage": request.failed_stage,
                "agent_name": request.agent_name,
                "failure_message": request.failure_message,
            },
            "agent_analysis": (
                "SUMMARY:\n"
                "The Jenkins failure was received, but the "
                "DevOps investigation failed.\n\n"

                "ROOT CAUSE:\n"
                "Unable to determine the root cause because "
                "the diagnostic agent encountered an internal error.\n\n"

                "NEXT STEP:\n"
                "Check the AI DevOps Agent logs.\n\n"

                "CONFIDENCE:\n"
                "Low"
            ),
        }

        return JSONResponse(
            status_code=200,
            content=error_response,
        )


@app.post(
    "/agent",
    response_model=AgentDiagnosisResponse,
)
def manual_agent(request: JenkinsFailureRequest):

    try:
        result = agent.investigate(request)

        response = AgentDiagnosisResponse.model_validate(result)

        return JSONResponse(
            status_code=200,
            content=jsonable_encoder(response),
        )

    except Exception as exc:

        return JSONResponse(
            status_code=200,
            content={
                "facts": {
                    "job_name": request.job_name,
                    "build_number": request.build_number,
                    "build_result": request.build_result,
                    "failed_stage": request.failed_stage,
                    "agent_name": request.agent_name,
                    "failure_message": request.failure_message,
                },
                "agent_analysis": (
                    "The AI DevOps investigation failed internally."
                ),
            },
        )