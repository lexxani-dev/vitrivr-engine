# @author Vajihe Ansari
# @version 1.0.0
"""Offline routing and isolation tests. No model or Docker instance is required."""

import json
import sys
import types
import unittest
from unittest.mock import patch

import iconclass_cpu as cpu


# @author Vajihe Ansari
# @version 1.0.0
class IconclassTest(unittest.TestCase):
    def setUp(self):
        self.detail = {"Config": {"Labels": {cpu.LABEL: "true"}}, "Id": "candidate", "Image": "sha256:test",
                       "State": {"Running": True}, "NetworkSettings": {"Ports": {
                           "6379/tcp": [{"HostIp": "127.0.0.1", "HostPort": "6400"}]}}}

    def inspect(self, image=cpu.IMAGE):
        replies = [json.dumps([self.detail]), json.dumps([{"RepoDigests": [image]}])]
        with patch.object(cpu.subprocess, "check_output", side_effect=replies):
            return cpu.inspect_endpoint("candidate")

    def test_pinned_local_container(self):
        self.assertEqual(self.inspect(), ("candidate", 6400))

    def test_candidate_launcher_pins_the_cached_image_and_uses_a_private_port(self):
        ready = types.SimpleNamespace(returncode=0, stdout="PONG\n")
        with patch.object(cpu.subprocess, "check_output", return_value="new\n") as launch, \
                patch.object(cpu.subprocess, "run", return_value=ready), patch.object(cpu, "inspect_endpoint"):
            self.assertEqual(cpu.start_candidate(), "new")
        command = launch.call_args.args[0]
        for arg in ("--pull=never", cpu.IMAGE, cpu.LABEL + "=true", "127.0.0.1::6379", "--rm"):
            self.assertIn(arg, command)

    def test_reject_reference_container(self):
        self.detail["Config"]["Labels"]["org.vitrivr.iart.reference"] = "true"
        with self.assertRaisesRegex(RuntimeError, "dedicated"):
            self.inspect()

    def test_reject_unpinned_or_exposed_server(self):
        with self.assertRaisesRegex(RuntimeError, "pinned"):
            self.inspect("other")
        self.detail["NetworkSettings"]["Ports"]["6379/tcp"][0]["HostIp"] = "0.0.0.0"
        with self.assertRaisesRegex(RuntimeError, "loopback"):
            self.inspect()

    def test_no_reuse_of_preloaded_models(self):
        client = types.SimpleNamespace(modelscan=lambda: [("cached", {})])
        modules = {"redisai": types.SimpleNamespace(Client=lambda **kwargs: client), "ml2rt": object()}
        with patch.dict(sys.modules, modules), patch.object(cpu, "inspect_endpoint", return_value=("new", 6400)):
            with self.assertRaisesRegex(RuntimeError, "fresh"):
                cpu.prepare_backend("new", None)

    def test_opt_in_changes_only_iconclass_clip_bindings(self):
        names = {cpu.ICON: "iconclass_clip", "IconclassLSTMClassifier": "lstm",
                 "IMet2020ResnetClassifier": "imet", "ImageNetResnetClassifier": "imagenet",
                 "KaggleResnetClassifier": "kaggle"}
        real = {"redisai": object(), "ml2rt": object()}
        local = {"redisai": object(), "ml2rt": object()}

        def plugin(path):
            name = next(k for k, v in names.items() if path.endswith("." + v))
            module = types.SimpleNamespace(rai=sys.modules["redisai"], ml2rt=sys.modules["ml2rt"])
            setattr(module, name, (module.rai, module.ml2rt))
            return module

        with patch.dict(sys.modules, real), patch.object(cpu.importlib, "import_module", side_effect=plugin):
            for mode in (None, real):
                classes = cpu.import_classes(names, lambda: sys.modules.update(local), mode)
                for name in names:
                    expected = real if mode and name == cpu.ICON else local
                    self.assertEqual(classes[name], (expected["redisai"], expected["ml2rt"]))
                if mode:
                    self.assertIs(sys.modules["redisai"], real["redisai"])

    def test_upstream_graph_and_selection_settings_are_preserved(self):
        received = {}
        stats = [b"device", b"cpu", b"backend", b"TORCH", b"calls", 0, b"errors", 0]
        client = types.SimpleNamespace(info=lambda: {"run_id": "run"}, execute_command=lambda *args: stats)

        def plugin(config):
            received.update(config)
            return types.SimpleNamespace(con=client)

        params = dict(model_name="iconclass_clip", k=25, threshold=0.001, host="localhost", port=6379)
        backend = dict(port=6400, redis_run_id="run")
        cpu.load_iconclass(plugin, params, backend)
        self.assertEqual(received, {**params, "port": 6400, "host": "127.0.0.1"})
        self.assertEqual(params["port"], 6379)
        stats[5] = 1
        with self.assertRaisesRegex(RuntimeError, "zero calls"):
            cpu.load_iconclass(plugin, params, backend)


if __name__ == "__main__":
    unittest.main()
