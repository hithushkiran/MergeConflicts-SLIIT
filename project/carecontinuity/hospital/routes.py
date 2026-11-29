"""Fixed workflow routes; upstream paths never come from a caller URL."""

from dataclasses import dataclass
import re

ORDER_ID = r"cc-order-[a-f0-9]{32}"


@dataclass(frozen=True)
class Route:
    target: str
    upstream: str
    method: str
    aliases: frozenset[str]
    operation: str


def gateway_route(path: str) -> Route | None:
    fixed = {
        "/integration/orders": Route("integration", "/service/orders", "POST", frozenset({"clinician"}), "orders.submit"),
        "/integration/results": Route("integration", "/service/results", "POST", frozenset({"lab"}), "results.deliver"),
        "/lab/process": Route("lab", "/service/process", "POST", frozenset({"integration"}), "lab.process"),
        "/integration/state": Route("integration", "/service/state", "GET", frozenset({"verification"}), "integration.state"),
        "/lab/state": Route("lab", "/service/state", "GET", frozenset({"verification"}), "lab.state"),
    }
    if path in fixed:
        return fixed[path]
    match = re.fullmatch(r"/integration/orders/(" + ORDER_ID + r")(/process|/report)?", path)
    if match:
        suffix = match[2] or ""
        aliases = {"integration"} if suffix == "/process" else {"clinician", "verification", "integration"}
        return Route("integration", "/service/orders/" + match[1] + suffix,
                     "POST" if suffix == "/process" else "GET", frozenset(aliases), "orders" + (suffix.replace("/", ".") or ".status"))
    match = re.fullmatch(r"/lab/orders/(" + ORDER_ID + r")", path)
    if match:
        return Route("lab", "/service/orders/" + match[1], "GET", frozenset({"verification"}), "lab.messages")
    return None


def target_route(role: str, path: str, method: str) -> bool:
    if path == "/service/state" and method == "GET":
        return True
    if role == "integration":
        if (path, method) in {("/service/orders", "POST"), ("/service/results", "POST")}:
            return True
        match = re.fullmatch(r"/service/orders/" + ORDER_ID + r"(/process|/report)?", path)
        return bool(match and method == ("POST" if match[1] == "/process" else "GET"))
    return ((path == "/service/process" and method == "POST")
            or (re.fullmatch(r"/service/orders/" + ORDER_ID, path) is not None and method == "GET"))
