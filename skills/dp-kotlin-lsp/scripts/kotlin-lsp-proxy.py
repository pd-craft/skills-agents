#!/usr/bin/env python3
"""Stdio proxy for kotlin-lsp: <workspace dir> <server command> [args...]; sets the workspace and an index slot."""

from __future__ import annotations

import contextlib
import ctypes
import fcntl
import functools
import hashlib
import json
import os
import signal
import subprocess
import sys
import threading
from pathlib import Path
from typing import IO

PR_SET_PDEATHSIG = 1
LIBC = ctypes.CDLL(None, use_errno=True)
# kotlin-lsp keeps one index database per workspace path and a second server on it fails
# ("Another process holds the database"), so each concurrent server gets its own slot.
INDEX_BASE = Path.home() / ".cache/JetBrains/IntelliJServer/slots"
# One slot per concurrent server; each slot keeps its index between sessions.
MAX_INDEX_SLOTS = 8


def read_message(fd: int) -> bytes | None:
    """Body of one framed message read unbuffered from `fd`; None at end of input."""
    header = b""
    while not header.endswith(b"\r\n\r\n"):
        byte = os.read(fd, 1)
        if not byte:
            return None
        header += byte
    length = 0
    for line in header.decode("ascii").split("\r\n"):
        name, _, value = line.partition(":")
        if name.strip().lower() == "content-length":
            length = int(value)
    body = b""
    while len(body) < length:
        chunk = os.read(fd, length - len(body))
        if not chunk:
            return None
        body += chunk
    return body


def claim_index_dir(root: Path) -> tuple[Path, IO[bytes]] | None:
    """First index slot for `root` that no other proxy holds, with its held lock; None when all are taken."""
    INDEX_BASE.mkdir(parents=True, exist_ok=True)
    for slot in range(MAX_INDEX_SLOTS):
        # The path hash keeps two roots with the same directory name apart.
        index_dir = INDEX_BASE / f"{root.name}-{hashlib.sha256(str(root).encode()).hexdigest()[:8]}-{slot}"
        lock = index_dir.with_name(index_dir.name + ".lock").open("ab")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            lock.close()
            continue
        return index_dir, lock
    return None


def retarget(body: bytes, root: Path, index_dir: Path | None) -> bytes:
    """`initialize` body with workspace `root` and `index_dir` (None: server default); other bodies unchanged."""
    message = json.loads(body)
    params = message.get("params")
    if message.get("method") != "initialize" or not isinstance(params, dict):
        return body
    # Claude Code sends the session's directory as the only workspace folder;
    # kotlin-lsp imports Gradle only from its workspace folders.
    params["rootUri"] = root.as_uri()
    params["rootPath"] = str(root)
    params["workspaceFolders"] = [{"uri": root.as_uri(), "name": root.name}]
    if index_dir is not None:
        options = params.get("initializationOptions")
        params["initializationOptions"] = {**(options if isinstance(options, dict) else {}), "indexDir": str(index_dir)}
    return json.dumps(message).encode()


def die_with(parent_pid: int) -> None:
    # A killed proxy must not leave the server JVM running.
    LIBC.prctl(PR_SET_PDEATHSIG, signal.SIGTERM)
    if os.getppid() != parent_pid:
        os._exit(1)


def main() -> int:
    workspace, *command = sys.argv[1:] or ("",)
    if not workspace or not command:
        print("usage: kotlin-lsp-proxy.py <workspace dir> <server command> [args...]", file=sys.stderr)
        return 2
    root = Path(workspace).resolve()
    fd = sys.stdin.fileno()
    body = read_message(fd)
    if body is None:
        return 0
    claim = None
    if not root.is_dir():
        print(f"kotlin-lsp-proxy: {root} is not a directory; workspace unchanged", file=sys.stderr)
    else:
        claim = claim_index_dir(root)
        if claim is None:
            print(f"kotlin-lsp-proxy: all {MAX_INDEX_SLOTS} index slots busy; server default", file=sys.stderr)
        body = retarget(body, root, claim[0] if claim else None)
    # The server inherits the slot lock, so the slot stays taken until both processes are gone.
    # The proxy has one thread here, so preexec_fn cannot deadlock.
    try:
        server = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            pass_fds=(claim[1].fileno(),) if claim else (),
            # prctl is Linux-only; elsewhere a killed proxy can leave the server running.
            preexec_fn=functools.partial(die_with, os.getpid()) if sys.platform == "linux" else None,  # noqa: PLW1509
        )
    except FileNotFoundError:
        print(f"kotlin-lsp-proxy: {command[0]} not found on PATH", file=sys.stderr)
        return 127
    # Only the server writes to the client: the client sees EOF when it exits.
    os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    threading.Thread(target=lambda: os._exit(server.wait() % 256), daemon=True).start()
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, lambda signum, _frame: server.send_signal(signum))
    pipe = server.stdin
    assert pipe is not None
    # A server that exits ends the proxy through the thread above.
    with contextlib.suppress(BrokenPipeError), pipe:
        pipe.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
        pipe.flush()
        while chunk := os.read(fd, 65536):
            pipe.write(chunk)
            pipe.flush()
    return server.wait()


if __name__ == "__main__":
    sys.exit(main())
