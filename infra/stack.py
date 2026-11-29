"""Docker lifecycle/checks: python infra/stack.py up|status|verify|verify-state|down."""

import argparse
import json
from pathlib import Path
import subprocess
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ["docker", "compose", "--project-directory", str(ROOT), "-f", str(ROOT / "compose.yaml")]
ENVIRONMENTS = ("demo", "candidate")
TARGETS = [f"{environment}-{role}" for environment in ENVIRONMENTS for role in ("integration", "lab", "fhir")]
SERVICES = ["control", "demo-gateway", "candidate-gateway", *TARGETS]


def run(arguments: list[str], *, capture: bool = False, timeout: int = 600) -> str:
    result = subprocess.run(arguments, cwd=ROOT, check=True, text=True,
                            stdout=subprocess.PIPE if capture else None, timeout=timeout)
    return result.stdout.strip() if capture else ""


def compose(*arguments: str, capture: bool = False) -> str:
    return run([*COMPOSE, *arguments], capture=capture)


def inspect_containers() -> dict:
    containers = {}
    for service in SERVICES:
        container_id = compose("ps", "-q", service, capture=True)
        if not container_id:
            raise RuntimeError(f"{service} is not running")
        containers[service] = json.loads(run(["docker", "inspect", container_id], capture=True))[0]
    return containers


def probe(service: str, operation: str, argument: str, containers: dict) -> object:
    if service.endswith("-fhir"):
        # Same network namespace as the distroless HAPI container; no extra network attachment.
        command = ["docker", "run", "--rm", "--network", f"container:{containers[service]['Id']}",
                   "carecontinuity-python:block03", "python", "-m", "carecontinuity.probe", operation, argument]
        return json.loads(run(command, capture=True))
    return json.loads(compose("exec", "-T", service, "python", "-m", "carecontinuity.probe", operation, argument, capture=True))


def url(service: str, host: str | None = None) -> str:
    return f"http://{host or service}:" + ("8080/fhir/metadata" if service.endswith("-fhir") else "8000/health")


def verify() -> None:
    compose("config", "--quiet")
    with build_opener(ProxyHandler({})).open("http://127.0.0.1:8000/health", timeout=5) as response:
        assert response.status == 200 and json.load(response) == {"status": "ok"}
    print("PASS: published control /health returns HTTP 200 with expected JSON", flush=True)
    containers = inspect_containers()
    for service, container in containers.items():
        assert container["State"]["Health"]["Status"] == "healthy", service
        bindings = container["HostConfig"].get("PortBindings") or {}
        if service == "control":
            assert bindings == {"8000/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8000"}]}, bindings
        else:
            assert not bindings, f"Hospital service has host port: {service}"
        networks = set(container["NetworkSettings"]["Networks"])
        expected = {"carecontinuity_management"} if service == "control" else (
            {"carecontinuity_management", *(f"carecontinuity_{service.split('-')[0]}-{role}" for role in ("integration", "lab", "fhir"))}
            if service.endswith("-gateway") else {f"carecontinuity_{service}"}
        )
        assert networks == expected, (service, networks, expected)
    assert len({containers[service]["Image"] for service in SERVICES if service not in ("demo-fhir", "candidate-fhir")}) == 1
    print("PASS: nine healthy services; exact network memberships; only control published on loopback", flush=True)
    mounts = [mount["Name"] for container in containers.values() for mount in container["Mounts"] if mount["Type"] == "volume"]
    assert len(mounts) == 9 and len(set(mounts)) == 9, mounts
    print("PASS: all nine persistent volumes are distinct", flush=True)
    for network in (f"carecontinuity_{target}" for target in TARGETS):
        info = json.loads(run(["docker", "network", "inspect", network], capture=True))[0]
        assert info["Internal"] is True, network
    print("PASS: all six gateway-to-target networks are internal", flush=True)

    # DNS denial alone is insufficient: probe the actual inspected target IP too.
    ips = {service: next(iter(containers[service]["NetworkSettings"]["Networks"].values()))["IPAddress"] for service in TARGETS}
    total_allowed = total_blocked = 0
    for source in SERVICES:
        requests = []
        if source == "control":
            allowed = ["demo-gateway", "candidate-gateway"]
        elif source.endswith("-gateway"):
            allowed = [target for target in TARGETS if target.split("-")[0] == source.split("-")[0]]
        else:
            allowed = [f"{source.split('-')[0]}-gateway"]
        for target in allowed:
            request = {"url": url(target), "allowed": True}
            if not target.endswith("-fhir"):
                request["identity"] = target.replace("-", ":")
            requests.append(request)
        for target in TARGETS:
            if target == source or target in allowed:
                continue
            requests.extend([{"url": url(target), "allowed": False},
                             {"url": url(target, ips[target]), "allowed": False}])
        results = probe(source, "network", json.dumps(requests), containers)
        allowed_count = sum(result["result"] == "reachable" for result in results)
        blocked_count = len(results) - allowed_count
        total_allowed += allowed_count
        total_blocked += blocked_count
        print(f"PASS: {source}: {allowed_count} intended requests; {blocked_count} blocked DNS/direct-IP requests", flush=True)
    print(f"PASS: network matrix: {total_allowed} intended requests, {total_blocked} blocked requests; both HAPI CapabilityStatements report R4 4.0.1", flush=True)

    def host_blocked(target: str) -> None:
        address = url(target, ips[target])
        try:
            with build_opener(ProxyHandler({})).open(address, timeout=2):
                pass
        except HTTPError as error:
            raise AssertionError(f"Protected host route responds: {address}") from error
        except (URLError, TimeoutError, OSError):
            return
        raise AssertionError(f"Protected host route reached: {address}")

    with ThreadPoolExecutor(max_workers=6) as executor:
        list(executor.map(host_blocked, TARGETS))
    print("PASS: host cannot reach any of the six inspected protected container IPs", flush=True)

    verify_persistence(containers)


def verify_persistence(containers: dict) -> None:
    marker = uuid4().hex
    demo = probe("demo-integration", "seed", marker, containers)
    candidate = probe("candidate-integration", "seed", marker, containers)
    probe("candidate-integration", "absent", demo["case_id"], containers)
    probe("demo-integration", "absent", candidate["case_id"], containers)
    compose("restart", "demo-gateway", "demo-integration", "demo-lab", "demo-fhir")
    compose("up", "-d", "--wait", "--wait-timeout", "300")
    assert probe("demo-integration", "get", demo["case_id"], containers) == demo
    assert probe("candidate-integration", "get", candidate["case_id"], containers) == candidate
    probe("candidate-integration", "absent", demo["case_id"], containers)
    probe("demo-integration", "absent", candidate["case_id"], containers)
    print("PASS: demo's application-owned SQLite case survives whole-demo restart; candidate case unchanged; reciprocal isolation before/after", flush=True)


def verify_auth() -> None:
    master = json.loads((ROOT / "runtime" / "credentials" / "verification.json").read_text(encoding="utf-8"))
    # Send credentials only via stdin to the trusted control probe, never argv/output.
    response = subprocess.run(
        [*COMPOSE, "exec", "-T", "control", "python", "-m", "carecontinuity.security_probe"],
        cwd=ROOT, input=json.dumps(master), text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180,
    )
    if response.returncode:
        raise SystemExit("Gateway/operator auth verification failed; no credential-bearing diagnostics printed.")
    results = json.loads(response.stdout)["results"]
    for environment in ENVIRONMENTS:
        output = compose("exec", "-T", f"{environment}-gateway", "python", "-m", "carecontinuity.security_probe", "targets", capture=True)
        results.extend(json.loads(output)["results"])

    def tokens(value):
        if isinstance(value, dict):
            return [token for child in value.values() for token in tokens(child)]
        return [value] if isinstance(value, str) and len(value) == 43 else []

    logs = compose("logs", "--no-color", capture=True)
    secret_values = tokens(master)
    combined = logs + response.stdout + json.dumps(results)
    if any(token in combined for token in secret_values) or "Bearer " in logs or "Authorization:" in logs:
        raise SystemExit("Credential/authorization leakage detected; raw diagnostics suppressed.")
    decisions = []
    for line in logs.splitlines():
        _, separator, value = line.partition(" | ")
        if separator:
            try:
                event = json.loads(value)
            except ValueError:
                continue
            if "decision" in event:
                decisions.append(event)
    for result in results:
        matches = [event for event in decisions if event["correlation_id"] == result["correlation_id"]]
        assert matches, f"Missing decision log: {result['check']}"
        assert all({"environment", "identity", "operation", "reason", "correlation_id", "target"} <= event.keys() for event in matches)
        if "identity spoof" in result["check"]:
            assert any(event["identity"] == "lab" and event["decision"] == "deny" for event in matches)
        if result["check"].endswith(": method denied"):
            assert any(event["operation"] == "POST /lab/health" and event["decision"] == "deny" for event in matches)
    correlation_ids = {result["correlation_id"] for result in results}
    fields = {"environment", "identity", "operation", "target", "decision", "reason", "correlation_id"}
    report = {"checks": results, "decisions": [{key: event[key] for key in fields} for event in decisions
                                                if event["correlation_id"] in correlation_ids], "credential_scan": "passed"}
    (ROOT / "runtime" / "block04-auth-verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {len(results)} real HTTP authorization/forwarding/operator checks; all correlated decisions recorded", flush=True)
    print("PASS: spoofed labels do not change authenticated identity; all responses and stack logs free of generated credential values/authorization headers", flush=True)


def fhir_fixture(operation: str, environment: str) -> None:
    master = json.loads((ROOT / "runtime" / "credentials" / "verification.json").read_text(encoding="utf-8"))
    selected = ENVIRONMENTS if operation == "verify" else (environment,)
    credentials = {name: {role: master["environments"][name]["workloads"][role]
                          for role in (("integration", "verification") if name == environment else ("verification",))}
                   for name in selected}
    result = subprocess.run(
        [*COMPOSE, "exec", "-T", "control", "python", "-m", "carecontinuity.fhir.smoke", operation, environment],
        cwd=ROOT, input=json.dumps(credentials), text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300,
    )
    if result.returncode:
        detail = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "No diagnostic available"
        for config in master["environments"].values():
            for token in [*config["workloads"].values(), config["administrator"], *config["forwarding"].values()]:
                detail = detail.replace(token, "[redacted]")
        detail = detail.replace(master["operator"], "[redacted]")
        raise SystemExit("FHIR fixture check failed: " + detail)
    report = json.loads(result.stdout)
    (ROOT / "runtime" / f"block05-fhir-{environment}-{operation}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


def workflow_call(phase: str, environment: str, state: dict | None = None, arguments: dict | None = None) -> dict:
    master = json.loads((ROOT / "runtime/credentials/verification.json").read_text(encoding="utf-8"))
    credentials = {name: {role: config["workloads"][role] for role in ("clinician", "integration", "verification")}
                   for name, config in master["environments"].items()}
    result = subprocess.run([*COMPOSE, "exec", "-T", "control", "python", "-m", "carecontinuity.hospital.smoke", phase, environment],
                            cwd=ROOT, text=True, input=json.dumps({"credentials": credentials, "state": state or {}, "arguments": arguments or {}}),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
    if result.returncode:
        detail = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "No diagnostic available"
        for config in master["environments"].values():
            for token in [*config["workloads"].values(), config["administrator"], *config["forwarding"].values()]:
                detail = detail.replace(token, "[redacted]")
        raise SystemExit("Workflow check failed: " + detail.replace(master["operator"], "[redacted]"))
    return json.loads(result.stdout)


def verify_workflow(environment: str, *, existing_stack: bool = False) -> None:
    policy_path = ROOT / "runtime" / "policies" / environment / "policy.json"
    original = policy_path.read_bytes()
    if json.loads(original) != {"enabled": False, "deny_integration_fhir_put": []}:
        raise SystemExit("Workflow verification requires the normal disabled fault policy; current policy preserved.")
    report_path = ROOT / "runtime" / f"block06-workflow-{environment}.json"
    state = {}
    try:
        state = workflow_call("complete", environment)
        print("PASS: fresh order, duplicate submission/delivery, newer then stale delivery, and exact FHIR/API result read-backs", flush=True)
        write_local_policy(environment, policy_path, (json.dumps({"enabled": True, "deny_integration_fhir_put": ["Observation"]}) + "\n").encode())
        state = workflow_call("blocked", environment, state)
        print("PASS: actual integration Observation PUT denied; failed order and pending lab result retained", flush=True)
        write_local_policy(environment, policy_path, original)
        state = workflow_call("recover", environment, state)
        print("PASS: restored permission retries the same message and completes; another order persisted pending", flush=True)
        compose("restart", f"{environment}-integration")
        if existing_stack:
            deadline = time.monotonic() + 40
            while True:
                result = subprocess.run([*COMPOSE, "exec", "-T", f"{environment}-integration", "python", "-m", "carecontinuity.runtime", "check"],
                                        cwd=ROOT, capture_output=True, timeout=15)
                if result.returncode == 0:
                    break
                if time.monotonic() >= deadline:
                    raise RuntimeError("integration_restart_readiness_timeout")
                time.sleep(1)
        else:
            compose("up", "-d", "--no-build", "--wait", "--wait-timeout", "300")
        state = workflow_call("restart", environment, state)
        workflow_evidence(state, environment)
        print("PASS: pending order/traces survive restart and complete; other environment unchanged", flush=True)
    finally:
        write_local_policy(environment, policy_path, original)
        if state:
            report_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {len(state['checks'])} workflow checks; traces and FHIR read-backs saved to runtime/{report_path.name}", flush=True)


def write_local_policy(environment: str, path: Path, value: bytes) -> None:
    from scenario_controller import Controller
    with Controller(environment) as controller, controller.mutation_guard(advance=True):
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(value)
        temporary.replace(path)


def workflow_evidence(state: dict, environment: str) -> None:
    master = json.loads((ROOT / "runtime/credentials/verification.json").read_text(encoding="utf-8"))
    logs = compose("logs", "--no-color", capture=True)
    values = [master["operator"]]
    for config in master["environments"].values():
        values.extend([*config["workloads"].values(), config["administrator"], *config["forwarding"].values()])
    if any(value in logs + json.dumps(state) for value in values) or "Bearer " in logs or "Authorization:" in logs:
        raise SystemExit("Workflow credential leakage detected; raw evidence suppressed")
    ids = {trace["correlation_id"] for record in state["orders"].values()
           for role in ("integration", "lab") for trace in record[role]["traces"]}
    decisions = []
    for line in logs.splitlines():
        _, separator, value = line.partition(" | ")
        if separator:
            try:
                event = json.loads(value)
            except ValueError:
                continue
            if event.get("correlation_id") in ids and event.get("environment") == environment and "decision" in event:
                decisions.append(event)
    assert any(event["reason"] == "policy_denied" and event["operation"] == "PUT /fhir/Observation/{id}"
               and event["identity"] == "integration" for event in decisions), "No actual gateway permission denial found"
    assert any(event["operation"] == "POST results.deliver" and event["identity"] == "lab"
               and event["decision"] == "allow" for event in decisions), "No actual authenticated lab delivery found"
    state["gateway_decisions"] = decisions
    state["credential_scan"] = "passed"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("up", "status", "verify", "verify-state", "verify-auth", "seed-fhir", "verify-fhir",
                                               "submit-order", "process-order", "get-order", "get-report", "verify-workflow",
                                               "scenario-load", "scenario-status", "scenario-reset", "scenario-evidence", "verify-scenarios",
                                               "snapshot-capture", "candidate-prepare", "candidate-status", "verify-snapshot",
                                               "broker-example", "broker-validate", "broker-execute", "broker-journal", "verify-broker",
                                               "validation-example", "plan-test", "verify-validation", "backend-integration",
                                               "operator-review", "operator-approve", "operator-reject", "operator-execute", "operator-execution", "verify-approval", "verify-approval-failure", "down"))
    parser.add_argument("--environment", choices=ENVIRONMENTS, default="demo", help="FHIR seed/verification environment")
    parser.add_argument("--patient-id", default="cc-b05-patient-1")
    parser.add_argument("--idempotency-key")
    parser.add_argument("--order-id")
    parser.add_argument("--sequence", type=int)
    parser.add_argument("--fixture", choices=("dev01", "dev02", "dev03"))
    parser.add_argument("--snapshot-id")
    parser.add_argument("--expected-revision", type=int)
    parser.add_argument("--plan-file")
    parser.add_argument("--kind", choices=("recovery", "partial", "retry-only", "containment-only"), default="recovery")
    parser.add_argument("--output")
    parser.add_argument("--run-id")
    parser.add_argument("--evaluation-id")
    parser.add_argument("--review-id")
    parser.add_argument("--approval-id")
    parser.add_argument("--no-build", action="store_true", help="Reuse the installed Compose Python image")
    args = parser.parse_args()
    operation = args.operation
    if operation.startswith("operator-") or operation in {"verify-approval", "verify-approval-failure"}:
        from approval import main as approval_main
        try:
            if args.environment != "demo":
                raise RuntimeError("operator_approval_commands_target_demo_only")
            approval_main(operation, args.evaluation_id, args.review_id, args.approval_id, args.plan_file)
        except (RuntimeError, ValueError) as error:
            raise SystemExit(str(error) if isinstance(error, RuntimeError) else "invalid_operator_identifier_or_record") from None
    elif operation in {"validation-example", "plan-test", "verify-validation", "backend-integration"}:
        from validation import main as validation_main
        try:
            validation_main(operation, args.environment, args.plan_file, args.snapshot_id, args.kind, args.output)
        except RuntimeError as error:
            raise SystemExit(str(error)) from None
    elif operation.startswith("broker-") or operation == "verify-broker":
        from broker import main as broker_main
        try:
            broker_main(operation, args.environment, args.plan_file, args.kind, args.output, args.run_id)
        except RuntimeError as error:
            raise SystemExit(str(error)) from None
    elif operation in {"snapshot-capture", "candidate-prepare", "candidate-status", "verify-snapshot"}:
        from snapshot_controller import main as snapshot_main
        try:
            snapshot_main(operation, args.environment, args.snapshot_id, args.expected_revision)
        except RuntimeError as error:
            raise SystemExit(str(error)) from None
    elif operation.startswith("scenario-") or operation == "verify-scenarios":
        from scenario_controller import main as scenario_main
        try:
            scenario_main(operation, args.environment, args.fixture)
        except RuntimeError as error:
            raise SystemExit(str(error)) from None
    elif operation == "up":
        if (not (ROOT / "runtime" / "credentials" / "verification.json").exists()
                or any(not (ROOT / "runtime/policies" / env / "policy.json").exists() for env in ENVIRONMENTS)):
            raise SystemExit("Run python infra/setup_credentials.py before starting the stack.")
        compose("config", "--quiet")
        if not compose("ps", "-q", "control", capture=True):
            try:
                with socket.socket() as port_probe:
                    port_probe.bind(("127.0.0.1", 8000))
            except OSError as error:
                raise SystemExit("Port 8000 is occupied. Stop the local backend before starting Compose.") from error
        if not args.no_build:
            compose("build", "control")
        compose("up", "-d", "--no-build", "--wait", "--wait-timeout", "300")
    elif operation == "status":
        compose("ps")
        for service in ("control", "demo-gateway", "candidate-gateway"):
            compose("exec", "-T", service, "python", "-m", "carecontinuity.runtime", "check")
            print(f"PASS: {service} ready (gateways also validate their local R4 server)", flush=True)
    elif operation == "verify":
        verify()
    elif operation == "verify-state":
        verify_persistence(inspect_containers())
    elif operation == "verify-auth":
        verify_auth()
    elif operation in ("seed-fhir", "verify-fhir"):
        fhir_fixture("seed" if operation == "seed-fhir" else "verify", args.environment)
    elif operation == "verify-workflow":
        verify_workflow(args.environment)
    elif operation in ("submit-order", "process-order", "get-order", "get-report"):
        if operation != "submit-order" and not args.order_id:
            parser.error("--order-id is required")
        phase = {"submit-order": "submit", "process-order": "process", "get-order": "status", "get-report": "report"}[operation]
        print(json.dumps(workflow_call(phase, args.environment, arguments={
            "patient_id": args.patient_id, "idempotency_key": args.idempotency_key or str(uuid4()),
            "order_id": args.order_id, "sequence": args.sequence}), indent=2))
    else:
        compose("down")  # Named volumes intentionally retained.


if __name__ == "__main__":
    main()
