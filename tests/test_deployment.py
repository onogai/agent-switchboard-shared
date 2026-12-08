import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from switchboard_shared import deployment as d


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_environment(self):
        env = d.deployment_environment("rss", self.root / "state", "testnet", "1000", "1000")
        with patch.object(d.os, "getuid", return_value=1000), patch.object(d.os, "getgid", return_value=1000):
            with patch.dict(os.environ, env, clear=True):
                self.assertEqual(d.read_environment(), env)
                with patch.dict(os.environ, {"SWITCHBOARD_ADDON_INSTANCE_NAME": "../bad"}):
                    with self.assertRaises(d.DeploymentError):
                        d.read_environment()
                with patch.dict(os.environ, {"HOST_UID": "0"}):
                    with self.assertRaises(d.DeploymentError):
                        d.read_environment()
            with patch.dict(os.environ, {"HOME": str(self.root)}, clear=True):
                local = d.read_environment(standalone_name="rss")
                self.assertEqual(local["SWITCHBOARD_ADDON_STATE_DIR"], str(self.root / ".local/share/switchboard-addons/rss"))
                self.assertEqual(local["SWITCHBOARD_NETWORK"], "rss-standalone")

    def test_private_token(self):
        state = d.private_directory(self.root / "state", create=True)
        token = state / "token"
        d.create_token(token)
        saved = d.read_bearer(token, min_length=48)
        with self.assertRaises(FileExistsError):
            d.create_token(token)
        self.assertEqual(d.read_bearer(token), saved)
        token.chmod(0o644)
        with self.assertRaises(d.DeploymentError):
            d.read_bearer(token)
        token.chmod(0o600)
        os.link(token, state / "link")
        with self.assertRaises(d.DeploymentError):
            d.read_bearer(token)

    def test_namespace_and_ownership(self):
        state = self.root / "state"
        def row(name, state, alias):
            return {"Id": ("a" if name == "rss" else "b") * 64, "Name": "/" + name,
                    "Config": {"Labels": {"com.docker.compose.project": name,
                                            d.OWNERSHIP_LABEL: str(state)}},
                    "State": {"Running": False},
                    "NetworkSettings": {"Networks": {"net": {"Aliases": [alias]}}}}
        own = row("rss", state, "rss")
        other = row("other", self.root, "other")
        self.assertEqual(d.check_namespace([own, other], "rss", state, "net"), [own])
        with self.assertRaises(d.DeploymentError):
            d.check_namespace([own], "rss", self.root, "net")
        other["NetworkSettings"]["Networks"]["net"]["Aliases"] = ["rss"]
        with self.assertRaises(d.DeploymentError):
            d.check_namespace([own, other], "rss", state, "net")

    def test_state_cannot_be_shared_across_projects_or_networks(self):
        state = self.root / "state"
        foreign = {
            "Id": "b" * 64, "Name": "/other",
            "Config": {"Labels": {"com.docker.compose.project": "other",
                                  d.OWNERSHIP_LABEL: str(state)}},
            "State": {"Running": False},
            "NetworkSettings": {"Networks": {"other-net": {"Aliases": ["other"]}}},
        }
        with self.assertRaisesRegex(d.DeploymentError, "State directory belongs"):
            d.check_namespace([foreign], "rss", state, "net")
        self.assertEqual(d.check_namespace([foreign], "rss", self.root / "different", "net"), [])

    def test_inspection(self):
        ident = "a" * 64
        with patch.object(d, "command") as mock:
            mock.side_effect = [ident[:12], json.dumps([{"Id": ident}])]
            self.assertEqual(d.inspect_containers(run=mock), [{"Id": ident}])
            mock.side_effect = [ident[:12], "[]"]
            with self.assertRaises(d.DeploymentError):
                d.inspect_containers(run=mock)

    def test_render(self):
        template = "services:\n  rss:\n    build: .\n"
        self.assertEqual(d.single_service_compose(template, "rss", "rss2"),
                         "services:\n  rss2:\n    build: .\n")
        self.assertIn('ports: ["127.0.0.1:8775:8775"]',
                      d.single_service_compose(template, "rss", "rss2", standalone_port=8775))

    def test_compose_uses_pinned_inputs(self):
        env = d.deployment_environment("rss", self.root / "state", "net", "1000", "1000")
        with patch.dict(os.environ, {"COMPOSE_PROJECT_NAME": "foreign"}):
            with patch.object(d.subprocess, "run") as run:
                d.compose_up(self.root, "services: {}\n", env)
        self.assertEqual(run.call_count, 3)
        for call in run.call_args_list:
            self.assertNotIn("COMPOSE_PROJECT_NAME", call.kwargs["env"])
            self.assertEqual(call.kwargs["env"]["SWITCHBOARD_ADDON_INSTANCE_NAME"], "rss")
        self.assertIn("--wait", run.call_args.args[0])
