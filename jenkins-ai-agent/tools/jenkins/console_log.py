import base64
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from config import (
    JENKINS_API_TOKEN,
    JENKINS_PASSWORD,
    JENKINS_TIMEOUT,
    JENKINS_URL,
    JENKINS_USERNAME,
    MAX_CONSOLE_LOG,
)


def _auth_header() -> str | None:
    secret = JENKINS_API_TOKEN or JENKINS_PASSWORD

    if not JENKINS_USERNAME or not secret:
        return None

    raw = f"{JENKINS_USERNAME}:{secret}".encode()
    return "Basic " + base64.b64encode(raw).decode()


def fetch_console_log(
    job_name: str | None,
    build_number: str | None,
) -> dict[str, Any]:
    if not job_name or not build_number:
        return {
            "status": "NOT_PERFORMED",
            "reason": "Missing job name or build number.",
        }

    parts = [part for part in job_name.split("/") if part]

    job_path = "/".join(
        f"job/{quote(part, safe='')}"
        for part in parts
    )

    url = (
        f"{JENKINS_URL}/"
        f"{job_path}/"
        f"{quote(str(build_number), safe='')}/consoleText"
    )

    headers = {
        "User-Agent": "jenkins-ai-devops-agent/1.0",
        "Accept": "text/plain",
    }

    auth = _auth_header()

    if auth:
        headers["Authorization"] = auth

    try:
        with urlopen(
            Request(url, headers=headers, method="GET"),
            timeout=JENKINS_TIMEOUT,
        ) as response:
            log = response.read().decode(
                "utf-8",
                errors="replace",
            )

        if len(log) > MAX_CONSOLE_LOG:
            log = (
                "[Console log truncated; showing final characters.]\n\n"
                + log[-MAX_CONSOLE_LOG:]
            )

        return {
            "status": "SUCCESS",
            "url": url,
            "console_log": log,
            "size": len(log),
        }

    except HTTPError as exc:
        return {
            "status": "HTTP_ERROR",
            "url": url,
            "http_status": exc.code,
            "error": str(exc),
        }

    except URLError as exc:
        return {
            "status": "CONNECTION_ERROR",
            "url": url,
            "error": str(exc),
        }

    except Exception as exc:
        return {
            "status": "ERROR",
            "url": url,
            "error": str(exc),
        }