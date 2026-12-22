#!/usr/bin/env python3
"""Stdio bridge to the one shared kotlin-lsp server of a workspace: [--warm] <workspace dir> <server command> [args...]."""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import IO

CACHE = Path.home() / ".cache/JetBrains/IntelliJServer"
# kotlin-lsp keeps one index database per workspace path and a second server on it fails
# ("Another process holds the database"), so a server that finds a slot held takes the next one.
INDEX_BASE = CACHE / "slots"
# Each slot keeps its index between servers.
MAX_INDEX_SLOTS = 8
# One dir per workspace: the server's socket, its system dir (log included) and the starters' lock.
SERVER_BASE = CACHE / "servers"
# A server without a client frees its memory (about 2 GB, measured 2026-12-22, kotlin-lsp 271.3588.0)
# after this time; the next client starts one on the kept index.
IDLE_TIMEOUT = "30m"
START_TIMEOUT_S = 60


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


def framed(message: dict) -> bytes:
    """`message` as one framed message."""
    body = json.dumps(message).encode()
    return f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body


def workspace_key(root: Path) -> str:
    # The path hash keeps two roots with the same directory name apart.
    return f"{root.name}-{hashlib.sha256(str(root).encode()).hexdigest()[:8]}"


def claim_index_dir(root: Path) -> tuple[Path, IO[bytes]] | None:
    """First index slot for `root` that no server holds, with its held lock; None when all are taken."""
    INDEX_BASE.mkdir(parents=True, exist_ok=True)
    for slot in range(MAX_INDEX_SLOTS):
        index_dir = INDEX_BASE / f"{workspace_key(root)}-{slot}"
        lock = index_dir.with_name(index_dir.name + ".lock").open("ab")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            lock.close()
            continue
        return index_dir, lock
    return None


def retarget(message: dict, root: Path, index_dir: Path | None) -> dict:
    """`initialize` message with workspace `root` and `index_dir` (None: server default); others unchanged."""
    params = message.get("params")
    if message.get("method") != "initialize" or not isinstance(params, dict):
        return message
    # Claude Code sends the session's directory as the only workspace folder;
    # kotlin-lsp imports Gradle only from its workspace folders.
    params["rootUri"] = root.as_uri()
    params["rootPath"] = str(root)
    params["workspaceFolders"] = [{"uri": root.as_uri(), "name": root.name}]
    if index_dir is not None:
        options = params.get("initializationOptions")
        params["initializationOptions"] = {**(options if isinstance(options, dict) else {}), "indexDir": str(index_dir)}
    return message


def connect(path: Path) -> socket.socket | None:
    """Connection to the server listening on `path`; None when none listens."""
    conn = socket.socket(socket.AF_UNIX)
    try:
        conn.connect(str(path))
    except OSError:
        conn.close()
        return None
    return conn


def shared_server(root: Path, command: list[str]) -> tuple[socket.socket, Path | None]:
    """Connection to the server of `root`, started first when none listens, and its index slot (None: server default)."""
    home = SERVER_BASE / workspace_key(root)
    home.mkdir(parents=True, exist_ok=True)
    sock_path, slot_note = home / "sock", home / "index-dir"
    # Sessions that start together wait here, so only one of them starts the server.
    with (home / "start.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        conn = connect(sock_path)
        if conn is None:
            sock_path.unlink(missing_ok=True)
            claim = claim_index_dir(root)
            if claim is None:
                print(f"kotlin-lsp-proxy: all {MAX_INDEX_SLOTS} index slots busy; server default", file=sys.stderr)
            slot_note.write_text(str(claim[0]) if claim else "")
            # Its own session: the server outlives the session that started it and ends by its idle timeout.
            # It inherits the slot lock, so the slot stays taken for the server's life.
            with (home / "server.err").open("wb") as errors:
                subprocess.Popen(
                    [
                        *command,
                        "--multi-client",
                        f"--unix-socket={sock_path}",
                        f"--system-path={home / 'system'}",
                        f"--idle-timeout={IDLE_TIMEOUT}",
                    ],
                    stdin=subprocess.DEVNULL,
                    # The server repeats its log file on stdout (6 MB in 3 minutes).
                    stdout=subprocess.DEVNULL,
                    stderr=errors,
                    start_new_session=True,
                    pass_fds=(claim[1].fileno(),) if claim else (),
                )
            deadline = time.monotonic() + START_TIMEOUT_S
            while conn is None and time.monotonic() < deadline:
                time.sleep(0.2)
                conn = connect(sock_path)
            if conn is None:
                raise SystemExit(f"kotlin-lsp-proxy: no server on {sock_path} after {START_TIMEOUT_S} s; see {home / 'server.err'}")
    index_dir = slot_note.read_text()
    return conn, Path(index_dir) if index_dir else None


def bridge(conn: socket.socket, first: bytes) -> int:
    """Relays the client's stdin to the server and the server's answers to stdout until either side ends."""

    def answers() -> None:
        out = sys.stdout.buffer
        while chunk := conn.recv(65536):
            out.write(chunk)
            out.flush()
        # The server is gone: the client sees EOF.
        os._exit(0)

    threading.Thread(target=answers, daemon=True).start()
    with contextlib.suppress(BrokenPipeError):
        conn.sendall(first)
        while chunk := os.read(sys.stdin.fileno(), 65536):
            conn.sendall(chunk)
    return 0


def warm(root: Path, command: list[str]) -> int:
    """Starts the server and the import of `root` in the background: a session's first LSP call finds it ready."""
    # The caller (a session-start hook) returns at once and must not wait on our output.
    if os.fork():
        return 0
    os.setsid()
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    conn, index_dir = shared_server(root, command)
    initialize = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"processId": None, "capabilities": {}}}
    conn.sendall(framed(retarget(initialize, root, index_dir)))
    read_message(conn.fileno())
    # The import goes on after this client leaves, and the workspace stays loaded
    # (measured 2026-12-22, kotlin-lsp 271.3588.0: the next client is answered within 3 s).
    conn.sendall(framed({"jsonrpc": "2.0", "method": "initialized", "params": {}}))
    return 0


def main() -> int:
    args = sys.argv[1:]
    warm_only = args[:1] == ["--warm"]
    workspace, *command = args[warm_only:] or ("",)
    if not workspace or not command:
        print("usage: kotlin-lsp-proxy.py [--warm] <workspace dir> <server command> [args...]", file=sys.stderr)
        return 2
    root = Path(workspace).resolve()
    if not root.is_dir():
        print(f"kotlin-lsp-proxy: {root} is not a directory", file=sys.stderr)
        return 2
    # The server listens on a socket: a plugin entry written for a per-session server still passes --stdio.
    command = [arg for arg in command if arg != "--stdio"]
    try:
        if warm_only:
            return warm(root, command)
        body = read_message(sys.stdin.fileno())
        if body is None:
            return 0
        conn, index_dir = shared_server(root, command)
    except FileNotFoundError:
        print(f"kotlin-lsp-proxy: {command[0]} not found on PATH", file=sys.stderr)
        return 127
    return bridge(conn, framed(retarget(json.loads(body), root, index_dir)))


if __name__ == "__main__":
    sys.exit(main())
