import os

MODEL = os.getenv("MODEL", "qwen2.5:3B-Q4_K_M")
MODEL_RUNNER_URL = os.getenv(
    "MODEL_RUNNER_URL",
    "http://localhost:12434/engines/v1",
)

JENKINS_URL = os.getenv(
    "JENKINS_URL",
    "http://jenkins.localtest.me",
).rstrip("/")

JENKINS_USERNAME = os.getenv("JENKINS_USERNAME", "admin")
JENKINS_API_TOKEN = os.getenv("JENKINS_API_TOKEN")
JENKINS_PASSWORD = os.getenv("JENKINS_PASSWORD", "admin")
JENKINS_TIMEOUT = int(os.getenv("JENKINS_TIMEOUT", "15"))
MAX_CONSOLE_LOG = int(os.getenv("MAX_CONSOLE_LOG", "30000"))

KUBERNETES_NAMESPACE = os.getenv(
    "KUBERNETES_NAMESPACE",
    "jenkins-agents",
)
KUBECTL_TIMEOUT = int(os.getenv("KUBECTL_TIMEOUT", "15"))
