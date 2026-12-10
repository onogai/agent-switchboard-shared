"""Offline checks for credential scope and token minting."""
import importlib.util
import pathlib
import unittest
from unittest.mock import patch

path = pathlib.Path(__file__).with_name("git-credential-switchboard")
# The installed helper deliberately has no .py extension.
from importlib.machinery import SourceFileLoader
loader = SourceFileLoader("helper", str(path))
spec = importlib.util.spec_from_loader(loader.name, loader)
helper = importlib.util.module_from_spec(spec)
loader.exec_module(helper)


class TestCredential(unittest.TestCase):
    def test_scope(self):
        fields = {"protocol": "https", "host": "github.com",
                  "path": "onogai/agent-switchboard-tasks.git"}
        self.assertEqual(helper.repository(fields), "agent-switchboard-tasks")
        for changed in ({"protocol": "http"}, {"host": "github.com.example.net"},
                        {"path": "other/agent-switchboard.git"},
                        {"path": "onogai/private-other.git"},
                        {"path": "onogai/agent-switchboard/other"},
                        {"path": ""}):
            self.assertIsNone(helper.repository({**fields, **changed}))

    @patch.object(helper, "jwt", return_value="fake-jwt")
    @patch.object(helper, "api", side_effect=[{"id": 123}, {"token": "fake-token"}])
    def test_token_scoped_to_one_repository(self, api, jwt):
        self.assertEqual(helper.installation_token("agent-switchboard"), "fake-token")
        self.assertEqual(api.call_args_list[0].args,
                         ("/repos/onogai/agent-switchboard/installation", "fake-jwt"))
        self.assertEqual(api.call_args_list[1].args,
                         ("/app/installations/123/access_tokens", "fake-jwt",
                          {"repositories": ["agent-switchboard"],
                           "permissions": {"contents": "read"}}))


if __name__ == "__main__":
    unittest.main()
