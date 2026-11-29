"""Generate ignored local credentials without printing values or rotating existing ones."""

import json
from pathlib import Path
import secrets

ROOT = Path(__file__).resolve().parents[1] / "runtime" / "credentials"
ALIASES = ("clinician", "integration", "lab", "verification", "workstation", "integration_alt")


def write_private(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2) + "\n")
    path.chmod(0o600)


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    master_path = ROOT / "verification.json"
    if not master_path.exists():
        master = {"operator": secrets.token_urlsafe(32), "environments": {}}
        for environment in ("demo", "candidate"):
            master["environments"][environment] = {
                "environment": environment,
                "workloads": {alias: secrets.token_urlsafe(32) for alias in ALIASES},
                "administrator": secrets.token_urlsafe(32),
                "forwarding": {role: secrets.token_urlsafe(32) for role in ("integration", "lab")},
            }
        write_private(master_path, master)
    else:
        master = json.loads(master_path.read_text(encoding="utf-8"))
        # Add the two Block 07 identities without rotating any existing credential.
        changed = False
        for config in master["environments"].values():
            for alias in ALIASES:
                if alias not in config["workloads"]:
                    config["workloads"][alias] = secrets.token_urlsafe(32)
                    changed = True
        if changed:
            master_path.write_text(json.dumps(master, indent=2) + "\n", encoding="utf-8")
    files = {"control.json": {"operator": master["operator"]}}
    for environment, config in master["environments"].items():
        files[f"{environment}-gateway.json"] = config
        for role in ("integration", "lab"):
            files[f"{environment}-{role}.json"] = {
                "environment": environment, "forwarding": config["forwarding"][role],
                "workload": config["workloads"][role],
            }
            if role == "integration":
                files[f"{environment}-{role}.json"]["replacement"] = config["workloads"]["integration_alt"]
    for name, config in files.items():
        path = ROOT / name
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
            if name.endswith("-integration.json") and "replacement" not in existing:
                existing["replacement"] = config["replacement"]
                if existing == config:
                    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
            if name.endswith("-gateway.json"):
                for alias in ("workstation", "integration_alt"):
                    if alias not in existing["workloads"]:
                        existing["workloads"][alias] = config["workloads"][alias]
                if existing == config:
                    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
            if existing != config:
                raise SystemExit("Credential files disagree; reconcile locally before restarting. Values were not printed.")
        else:
            write_private(path, config)
    for environment in ("demo", "candidate"):
        directory = ROOT.parent / "policies" / environment
        directory.mkdir(parents=True, exist_ok=True)
        if not (directory / "policy.json").exists():
            write_private(directory / "policy.json", {"enabled": False, "deny_integration_fhir_put": []})
        if not (directory / "scenario.json").exists():
            write_private(directory / "scenario.json", {"version": 1, "restricted_aliases": [],
                                                       "deny_integration_fhir_put": [], "unavailable_aliases": []})
    print("Local credentials ready in ignored runtime/credentials; existing credentials preserved. No values printed.")


if __name__ == "__main__":
    main()
