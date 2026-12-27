#!/usr/bin/env python3
"""Tests of kotlin-lsp-proxy.py against a fake server: python3 -I tests/test_proxy.py (a few seconds, no kotlin-lsp needed)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROXY = Path(__file__).resolve().parent.parent / "kotlin-lsp-proxy.py"

# Speaks the signals of the real server. FAKE_MODE: ok, failed, silent (never ready), exit (ends at start).
# Only the first client gets the import's messages, like the real one; "init" lines in $HOME/seen count `initialized`.
FAKE_SERVER = r'''#!/usr/bin/env python3
import json, os, socket, sys, threading, time
mode = os.environ["FAKE_MODE"]
opts = dict(a[2:].split("=", 1) for a in sys.argv[1:] if "=" in a)
if mode == "exit":
    log = os.path.join(opts["system-path"], "system/log"); os.makedirs(log)
    open(log + "/intellij-server.log", "w").write("INFO - x\nWARN - The EAP build has expired, exiting\n")
    sys.exit(1)
listener = socket.socket(socket.AF_UNIX); listener.bind(opts["unix-socket"]); listener.listen()
imported = threading.Event(); first = [True]
def client(conn):
    stream = conn.makefile("rb"); importer = first[0]; first[0] = False
    def send(**m):
        b = json.dumps({"jsonrpc": "2.0", **m}).encode(); conn.sendall(b"Content-Length: %d\r\n\r\n" % len(b) + b)
    while True:
        size = 0
        while (line := stream.readline()) != b"\r\n":
            if not line: return
            size = int(line.split(b":")[1])
        m = json.loads(stream.read(size))
        if m.get("method") == "initialize":
            send(id=m["id"], result={"root": m["params"]["rootUri"]})
        elif m.get("method") == "initialized":
            open(os.environ["HOME"] + "/seen", "a").write("init\n")
            if mode == "silent": continue
            if importer:
                send(method="intellij/workspaceImportStatus", params={})
                send(id=99, method="window/workDoneProgress/create", params={"token": "t"})
                time.sleep(0.5)
                if mode == "failed":
                    send(method="intellij/importLog", params={"type": 2, "message": "FAILURE: Build failed"})
                    send(method="intellij/importLog", params={"type": 2, "message": "Plugin [no.such] not found"})
                status = {"ok": "SUCCESS", "failed": "FAILED"}[mode]
                send(method="intellij/workspaceImportState", params={"phase": "FINISHED", "folders": [
                    {"folderUri": "file:///p", "status": status, "message": "Gradle sync failed"}]})
                imported.set()
            imported.wait()
            send(method="intellij/ready-for-test", params={})
        elif m.get("method") == "textDocument/hover":
            send(id=m["id"], result="hover" if imported.is_set() else None)
while True:
    conn, _ = listener.accept(); threading.Thread(target=client, args=(conn,), daemon=True).start()
'''


class Client:
    def __init__(self, env, root, *flags, code=None):
        run = [str(PROXY)] if code is None else ["-c", code, str(PROXY)]
        self.process = subprocess.Popen(
            [sys.executable, "-I", *run, *flags, str(root), "fake-lsp"],
            env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )

    def send(self, **message):
        body = json.dumps({"jsonrpc": "2.0", **message}).encode()
        self.process.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        self.process.stdin.flush()

    def receive(self):
        size = 0
        while (line := self.process.stdout.readline()) != b"\r\n":
            if not line:
                return None
            size = int(line.split(b":")[1])
        return json.loads(self.process.stdout.read(size))

    def initialize(self):
        self.send(id=0, method="initialize", params={"capabilities": {}})
        return self.receive()

    def close(self):
        self.process.stdin.close()
        code = self.process.wait(timeout=10)
        self.process.stdout.close()
        self.process.stderr.close()
        return code


class ProxyTest(unittest.TestCase):
    def setUp(self):
        # A short path: a Unix socket's path holds at most 107 bytes.
        self.dir = tempfile.TemporaryDirectory(prefix="klp", dir="/tmp")
        self.home = Path(self.dir.name)
        self.root = self.home / "p"
        self.root.mkdir()
        fake = self.home / "fake-lsp"
        fake.write_text(FAKE_SERVER)
        fake.chmod(0o755)

    def tearDown(self):
        subprocess.run(["pkill", "-f", f"{self.home}/fake-lsp"], check=False)
        self.dir.cleanup()

    def env(self, mode):
        return {**os.environ, "HOME": str(self.home), "PATH": f"{self.home}:{os.environ['PATH']}", "FAKE_MODE": mode}

    def test_first_request_waits_for_the_import(self):
        client = Client(self.env("ok"), self.root)
        self.assertEqual(client.initialize()["result"]["root"], self.root.resolve().as_uri())
        client.send(method="initialized", params={})
        client.send(id=1, method="textDocument/hover", params={})
        self.assertEqual(client.receive()["result"], "hover")
        self.assertEqual((self.home / "seen").read_text(), "init\n")
        self.assertEqual(client.close(), 0)

    def test_joining_client_is_ready_after_a_good_import(self):
        env = self.env("ok")
        importer, joiner = Client(env, self.root), Client(env, self.root)
        self.assertIn("result", importer.initialize())
        self.assertIn("result", joiner.initialize())
        importer.close()
        joiner.close()

    def test_failed_import_is_an_error_for_importer_and_joiner(self):
        env = self.env("failed")
        for _ in range(2):
            client = Client(env, self.root)
            message = client.initialize()["error"]["message"]
            self.assertIn("Gradle sync failed", message)
            self.assertIn("Plugin [no.such] not found", message)
            self.assertEqual(client.close(), 1)

    def test_timeout_is_an_error(self):
        code = (
            "import runpy, sys; sys.argv = sys.argv[1:]; m = runpy.run_path(sys.argv[0]);"
            "m['main'].__globals__['READY_TIMEOUT_S'] = 1; sys.exit(m['main']())"
        )
        client = Client(self.env("silent"), self.root, code=code)
        self.assertIn("within 1 s", client.initialize()["error"]["message"])
        self.assertEqual(client.close(), 1)

    def test_server_that_exits_at_start_names_its_reason(self):
        client = Client(self.env("exit"), self.root)
        self.assertIn("EAP build has expired", client.initialize()["error"]["message"])
        self.assertEqual(client.close(), 1)

    def test_warm_stays_until_the_import_ends(self):
        warm = Client(self.env("ok"), self.root, "--warm")
        self.assertEqual(warm.close(), 0)
        client = Client(self.env("ok"), self.root)
        self.assertIn("result", client.initialize())
        client.close()
        result = list(self.home.glob(".cache/JetBrains/IntelliJServer/servers/*/import-result"))
        self.assertEqual([path.read_text() for path in result], ["ok"])


if __name__ == "__main__":
    unittest.main()
