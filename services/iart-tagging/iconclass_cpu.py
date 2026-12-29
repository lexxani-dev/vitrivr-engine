# @author Vajihe Ansari
# @version 1.0.0
"""Optional, isolated RedisAI CPU execution for the pinned IconclassCLIP plugin."""

import importlib
import json
from pathlib import Path
import subprocess
import sys
import time

ICON = "IconclassCLIPClassifier"
IMAGE = "redislabs/redisai@sha256:91bdcdaba683ecb3de6e481fde735fa93670679a5cdcdad518ebd4b79653232b"
LABEL = "org.vitrivr.iart.iconclass"
HOST = "127.0.0.1"


def start_candidate():
    """Start only from the cached, pinned image. Docker assigns a free local port."""
    identifier = subprocess.check_output([
        "docker", "run", "--pull=never", "-d", "--rm", "--label", LABEL + "=true",
        "--publish", HOST + "::6379", "--cpus", "4", "--memory", "6g",
        "--env", "OMP_NUM_THREADS=4", "--env", "MKL_NUM_THREADS=4", IMAGE,
        "/usr/local/bin/redis-server", "--loadmodule", "/usr/lib/redis/modules/redisai.so",
        "--proto-max-bulk-len", "1073741824", "--save", "", "--appendonly", "no",
    ], text=True).strip()
    try:
        for _ in range(60):
            ping = subprocess.run(["docker", "exec", identifier, "redis-cli", "PING"],
                                  capture_output=True, text=True, timeout=10)
            if ping.returncode == 0 and ping.stdout.strip() == "PONG":
                inspect_endpoint(identifier)
                return identifier
            time.sleep(0.5)
        raise RuntimeError("The new IconclassCLIP container did not become ready")
    except BaseException:
        subprocess.run(["docker", "stop", identifier], check=False, stdout=subprocess.DEVNULL)
        raise


def inspect_endpoint(container):
    """Use only the dedicated candidate container. Never share reference model state."""
    def inspect(kind, value):
        raw = subprocess.check_output(["docker", kind, "inspect", "--", value], text=True)
        return json.loads(raw)[0]

    detail = inspect("container", container)
    labels = detail["Config"].get("Labels") or {}
    if labels.get(LABEL) != "true" or "org.vitrivr.iart.reference" in labels:
        raise RuntimeError("Expected a dedicated IconclassCLIP candidate container")
    if not detail["State"]["Running"] or IMAGE not in (inspect("image", detail["Image"]).get("RepoDigests") or []):
        raise RuntimeError("The pinned RedisAI CPU image must be running")
    published = detail["NetworkSettings"]["Ports"].get("6379/tcp") or []
    if len(published) != 1 or published[0]["HostIp"] != HOST:
        raise RuntimeError("RedisAI must be published on IPv4 loopback only")
    return detail["Id"], int(published[0]["HostPort"])


def prepare_backend(container, client_dir):
    container_id, port = inspect_endpoint(container)
    if client_dir is not None:
        # Append, so the service's own numerical packages keep priority.
        directory = Path(client_dir).resolve(strict=True)
        if not directory.is_dir():
            raise ValueError("Expected a Python site-packages directory")
        sys.path.append(str(directory))
    import redisai
    import ml2rt

    client = redisai.Client(host=HOST, port=port, socket_timeout=600)
    if list(client.modelscan()):
        raise RuntimeError("Use a fresh candidate container without registered models")
    info = {"runtime": "redisai-cpu", "image": IMAGE, "container_id": container_id,
            "port": port, "redis_run_id": client.info()["run_id"]}
    return info, {"redisai": redisai, "ml2rt": ml2rt}


def import_classes(modules, install_adapter, real_modules):
    """Bind the four local plugins to the adapter and IconclassCLIP to real clients.

    The pinned modules import redisai and ml2rt at module scope. Bind them once
    before starting HTTP threads. The default configuration uses the original
    adapter for every classifier.
    """
    prefix = "iart_indexer.plugins.classifier."
    classes = {}
    try:
        install_adapter()
        for name, module in modules.items():
            if real_modules and name == ICON:
                continue
            classes[name] = getattr(importlib.import_module(prefix + module), name)
    finally:
        if real_modules:
            sys.modules.update(real_modules)
    if real_modules:
        plugin = importlib.import_module(prefix + modules[ICON])
        if plugin.rai is not real_modules["redisai"] or plugin.ml2rt is not real_modules["ml2rt"]:
            raise RuntimeError("IconclassCLIP has cached adapter bindings. Start a fresh bridge process.")
        classes[ICON] = getattr(plugin, ICON)
    return classes


def load_iconclass(plugin_class, configuration, backend):
    """The upstream class loads the verified local graph and performs all scoring."""
    plugin = plugin_class(config={**configuration, "host": HOST, "port": backend["port"]})
    if plugin.con.info()["run_id"] != backend["redis_run_id"]:
        raise RuntimeError("RedisAI instance changed during model registration")
    raw = plugin.con.execute_command("AI.INFO", configuration["model_name"])
    values = [v.decode() if isinstance(v, bytes) else v for v in raw]
    stats = dict(zip(values[::2], values[1::2]))
    if (stats.get("backend"), stats.get("device"), stats.get("calls"), stats.get("errors")) != ("TORCH", "cpu", 0, 0):
        raise RuntimeError("Expected a freshly registered TORCH CPU model with zero calls and errors")
    return plugin


if __name__ == "__main__":
    if sys.argv[1:] != ["--start"]:
        raise SystemExit("Pass --start to launch a fresh, isolated IconclassCLIP CPU container")
    print(start_candidate())
