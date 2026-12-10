# Switchboard GitHub App credential helper

Read-only HTTPS access for the onogai/agent-switchboard family. Run as the
trusted host operator; no credentials in product containers. Requires
Python 3.9+ and OpenSSL. Configure the GitHub App with Contents: read,
install on the desired repositories, and put the PEM and Client ID at:

- ~/.config/switchboard/github/private-key.pem (0600)
- ~/.config/switchboard/github/client-id (0600)

The directory must be owned by the operator and mode 0700.

Install the reviewed executable into ~/.local/bin, then configure:
```sh
git config --global credential.https://github.com/onogai.useHttpPath true
git config --global --replace-all credential.https://github.com/onogai.helper ''
git config --global --add credential.https://github.com/onogai.helper "$HOME/.local/bin/git-credential-switchboard"
```

Test without displaying credentials:
```sh
GIT_TERMINAL_PROMPT=0 git ls-remote https://github.com/onogai/agent-switchboard.git HEAD
```

This is a read-only deployment credential. Keep your developer SSH access
for pushes. The helper does not persist or print tokens except via Git's
credential protocol. Never use git credential fill as a diagnostic, as it
prints credentials. Scope is enforced by both the helper and GitHub App.
No token cache; each credential request mints a fresh scoped token.
Do not install the App's PEM on untrusted runners or mount it in containers.
Offline checks: python3 tools/test_github_credential.py.
