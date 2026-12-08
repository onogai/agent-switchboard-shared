"""Host-side deployment primitives used by the installer and add-on packages."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import tempfile

OWNERSHIP_LABEL = "com.switchboard.addon.state"
INSTANCE = re.compile(r"[a-z][a-z0-9]{0,29}")
RESERVED = {"local", "switchboard", "mcp", "infrastructure_admin"}


class DeploymentError(ValueError):
    """Invalid deployment input or ownership."""


def instance_name(value: str) -> str:
    if not isinstance(value, str) or not INSTANCE.fullmatch(value) or value in RESERVED:
        raise DeploymentError("Invalid or reserved add-on instance name")
    return value


def private_directory(path: Path, *, create=False) -> Path:
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o700):
        raise DeploymentError(f"Unsafe private directory: {path.name}")
    return path


def private_file(path: Path) -> Path:
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
        raise DeploymentError(f"Unsafe private file: {path.name}")
    return path


def create_token(path: Path) -> None:
    """Explicit fresh bootstrap only; never overwrite a credential."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(secrets.token_urlsafe(48) + "\n")


def read_bearer(path: Path, *, min_length=1) -> str:
    value = private_file(path).read_text(encoding="utf-8").removesuffix("\n")
    if len(value) < min_length or not re.fullmatch(r"[A-Za-z0-9_-]+={0,2}", value):
        raise DeploymentError(f"Invalid bearer credential: {path.name}")
    return value


def deployment_environment(name: str, state: Path, network: str, uid: str, gid: str,
                           *, core_url: str | None = None) -> dict[str, str]:
    instance_name(name)
    values = {
        "SWITCHBOARD_ADDON_INSTANCE_NAME": name,
        "SWITCHBOARD_ADDON_STATE_DIR": str(state),
        "SWITCHBOARD_NETWORK": network,
        "HOST_UID": uid,
        "HOST_GID": gid,
    }
    if core_url is not None:
        values["CORE_MCP_URL"] = core_url
    return values


def read_environment(*, standalone_name: str | None = None) -> dict[str, str]:
    """Resolve the five required parameters, or standalone defaults."""
    env = os.environ
    uid, gid = str(os.getuid()), str(os.getgid())
    name = instance_name(env.get("SWITCHBOARD_ADDON_INSTANCE_NAME",
                                 standalone_name or ""))
    state = env.get("SWITCHBOARD_ADDON_STATE_DIR")
    network = env.get("SWITCHBOARD_NETWORK")
    if standalone_name is not None:
        state = state or str(Path.home() / ".local/share/switchboard-addons" / name)
        network = network or name + "-standalone"
    elif (env.get("HOST_UID"), env.get("HOST_GID")) != (uid, gid):
        raise DeploymentError("Unexpected deployment owner")
    if int(uid) <= 0 or int(gid) <= 0:
        raise DeploymentError("Deployment requires a non-root operator")
    if not state or not network:
        raise DeploymentError("Missing state directory or network")
    path = Path(state)
    if not path.is_absolute() or path != path.resolve():
        raise DeploymentError("Unsafe state path")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", network):
        raise DeploymentError("Invalid Docker network name")
    return deployment_environment(name, path, network, uid, gid)


def command(*args: str) -> str:
    return subprocess.check_output(args, text=True).strip()


def inspect_containers(*filters: str, run=command) -> list[dict]:
    ids = run("docker", "ps", "-aq", *filters).split()
    if not ids:
        return []
    if any(not re.fullmatch(r"[a-f0-9]{12,64}", item) for item in ids):
        raise DeploymentError("Unexpected Docker container ID")
    rows = json.loads(run("docker", "inspect", *ids))
    if (not isinstance(rows, list) or len(rows) != len(ids)
            or any(sum(row["Id"].startswith(i) for row in rows) != 1 for i in ids)):
        raise DeploymentError("Docker inventory changed during inspection")
    return rows


def owned_container(details: dict, name: str, state: Path) -> bool:
    labels = (details.get("Config") or {}).get("Labels") or {}
    return (labels.get("com.docker.compose.project") == name
            and labels.get(OWNERSHIP_LABEL) == str(state))


def shared_aliases(details: dict, network: str) -> set[str]:
    endpoint = ((details.get("NetworkSettings") or {}).get("Networks") or {}).get(network)
    if endpoint is None:
        return set()
    labels = (details.get("Config") or {}).get("Labels") or {}
    return {value for value in [
        (details.get("Name") or "").lstrip("/"),
        labels.get("com.docker.compose.service"),
        *(endpoint.get("Aliases") or []),
        *(endpoint.get("DNSNames") or []),
    ] if value}


def owned_project(rows: list[dict], name: str, state: Path) -> list[dict]:
    result = []
    for row in rows:
        labels = (row.get("Config") or {}).get("Labels") or {}
        if labels.get("com.docker.compose.project") != name:
            continue
        if not owned_container(row, name, state):
            raise DeploymentError("Foreign container in add-on project")
        result.append(row)
    return result


def check_namespace(rows: list[dict], name: str, state: Path, network: str) -> list[dict]:
    owned = owned_project(rows, name, state)
    ids = {row["Id"] for row in owned}
    for row in rows:
        if row["Id"] in ids:
            continue
        labels = (row.get("Config") or {}).get("Labels") or {}
        if labels.get(OWNERSHIP_LABEL) == str(state):
            raise DeploymentError("State directory belongs to another add-on project")
        if name in shared_aliases(row, network):
            raise DeploymentError("Add-on hostname collides with existing Docker endpoint")
    return owned


def ensure_network(network: str, *, standalone=False) -> None:
    if network not in command("docker", "network", "ls", "--format", "{{.Name}}").splitlines():
        if not standalone:
            raise DeploymentError("Switchboard network is absent")
        command("docker", "network", "create", network)


def single_service_compose(template: str, service: str, name: str,
                           *, standalone_port: int | None = None) -> str:
    """Render a fixed single-service template; Compose cannot interpolate keys."""
    instance_name(name)
    header = f"  {service}:\n"
    if template.count(header) != 1:
        raise DeploymentError("Unexpected Compose service template")
    replacement = f"  {name}:\n"
    if standalone_port is not None:
        replacement += f'    ports: ["127.0.0.1:{standalone_port}:{standalone_port}"]\n'
    return template.replace(header, replacement, 1)


def compose_up(directory: Path, rendered: str, values: dict[str, str],
               *, wait_timeout=180) -> None:
    """Start the package's own Compose topology, waiting for readiness."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("COMPOSE_")}
    env.update(values)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".yaml") as file:
        file.write(rendered)
        file.flush()
        args = ["docker", "compose", "--project-directory", str(directory),
                "--project-name", values["SWITCHBOARD_ADDON_INSTANCE_NAME"],
                "--env-file", "/dev/null", "-f", file.name]
        for operation in (["config", "--quiet"], ["stop"],
                          ["up", "-d", "--build", "--wait", "--wait-timeout",
                           str(wait_timeout), "--remove-orphans"]):
            subprocess.run(args + operation, cwd=directory, env=env, check=True)
