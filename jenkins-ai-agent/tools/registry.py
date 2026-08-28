from tools.kubernetes.pod import inspect_pod
from tools.kubernetes.describe import describe_pod
from tools.kubernetes.events import get_pod_events
from tools.kubernetes.rbac import check_rbac
from tools.jenkins.console_log import fetch_console_log


TOOLS = {
    "inspect_pod": inspect_pod,
    "describe_pod": describe_pod,
    "get_pod_events": get_pod_events,
    "check_rbac": check_rbac,
    "fetch_console_log": fetch_console_log,
}