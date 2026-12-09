#!/usr/bin/env python3
"""Publish diary site files to dzfl/brogue-diary as ONE commit via Git Data API.

Usage: publish.py "commit message" file1 [file2 ...]
Paths are relative to ~/workspace/brogue-diary/site/.
One commit avoids triggering a Pages build per file (which cancels each other).
"""
import base64
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response

REPO = "dzfl/brogue-diary"
SITE = os.path.expanduser("~/workspace/brogue-diary/site")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


def api(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        f"https://api.github.com{path}",
        data=data,
        method=method,
        headers={"Accept": "application/vnd.github+json",
                 "Content-Type": "application/json"},
    )
    add_surrogate_to_request(req, "custom.github", allowed_hosts=["api.github.com"])
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=60) as r:
            return read_json_response(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code} on {method} {path}: "
                         f"{e.read().decode('utf-8', 'replace')[:500]}")


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    message, files = sys.argv[1], sys.argv[2:]
    ref = api("GET", f"/repos/{REPO}/git/ref/heads/main")
    head = ref["object"]["sha"]
    commit = api("GET", f"/repos/{REPO}/git/commits/{head}")
    base_tree = commit["tree"]["sha"]
    tree = []
    for f in files:
        content = base64.b64encode(open(os.path.join(SITE, f), "rb").read()).decode()
        blob = api("POST", f"/repos/{REPO}/git/blobs",
                   {"content": content, "encoding": "base64"})
        tree.append({"path": f, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        print(f"blob {f}")
    new_tree = api("POST", f"/repos/{REPO}/git/trees",
                   {"base_tree": base_tree, "tree": tree})
    new_commit = api("POST", f"/repos/{REPO}/git/commits",
                     {"message": message, "tree": new_tree["sha"], "parents": [head]})
    api("PATCH", f"/repos/{REPO}/git/refs/heads/main",
        {"sha": new_commit["sha"], "force": False})
    print(f"commit {new_commit['sha'][:12]} ({len(files)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
