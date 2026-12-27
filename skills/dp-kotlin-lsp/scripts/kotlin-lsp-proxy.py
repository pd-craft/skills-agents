#!/usr/bin/env python3
"""Stdio bridge to the one shared kotlin-lsp server of a workspace: [--warm] <workspace dir> <server command> [args...].

The client's `initialize` is answered only when the workspace is imported and indexed; a failed import or a timeout
answers it with an error. Before that the server gives empty or `@ERROR` answers that look normal.
"""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import select
import shutil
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
# Longest wait for the import and the index. The plugin's `startupTimeout` must be longer (skill dp-kotlin-lsp, Setup).
READY_TIMEOUT_S = 240
# The background import of a session start may also download Gradle and the dependencies.
WARM_TIMEOUT_S = 900
# A client that joined a loaded workspace waits this long for the importing client to write the result.
RESULT_WAIT_S = 10
IMPORT_OK = "ok"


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


class NotReadyError(Exception):
    """The workspace cannot give right answers; the message says why."""


def server_home(root: Path) -> Path:
    return SERVER_BASE / workspace_key(root)


def server_log(root: Path) -> Path:
    return server_home(root) / "system/system/log/intellij-server.log"


def last_log_line(root: Path) -> str:
    try:
        lines = server_log(root).read_text(errors="replace").splitlines()
    except OSError:
        lines = []
    return lines[-1][:300] if lines else f"no log; see {server_home(root) / 'server.err'}"


def import_result_file(root: Path) -> Path:
    """`IMPORT_OK` or the error of the server's last import; absent while one runs."""
    return server_home(root) / "import-result"


def import_error(params: dict) -> str | None:
    """Error text of a finished import's `intellij/workspaceImportState`; None when every folder succeeded."""
    failed = [folder for folder in params.get("folders", []) if folder.get("status") != "SUCCESS"]
    if not failed:
        return None
    return "; ".join(f"{folder.get('message') or folder.get('status')} ({folder.get('folderUri')})" for folder in failed)


def joined_import_result(root: Path) -> str:
    """Result written by the client that ran the import of a workspace this client joined."""
    deadline = time.monotonic() + RESULT_WAIT_S
    while True:
        with contextlib.suppress(FileNotFoundError):
            return import_result_file(root).read_text()
        if time.monotonic() > deadline:
            raise NotReadyError("the import's result is unknown (the session that ran it ended); call again")
        time.sleep(0.1)


def start_workspace(conn: socket.socket, initialize: dict, root: Path, timeout_s: float) -> bytes:
    """Sends `initialize` and `initialized`; the body of the server's answer once `root` is imported and indexed.

    Signals of kotlin-lsp 271.6135.0 (measured 2026-12-27): every client gets `intellij/ready-for-test` after the index,
    also after a failed import. Only the client that starts the import gets `intellij/workspaceImportStatus` before it
    and `intellij/workspaceImportState` with the result after it. The import stops when its last client leaves.
    """
    result_file = import_result_file(root)
    deadline = time.monotonic() + timeout_s
    conn.sendall(framed(initialize))
    answer = result = None
    build_errors: list[str] = []
    while True:
        if not select.select([conn], [], [], max(0.0, deadline - time.monotonic()))[0]:
            raise NotReadyError(f"no import and index within {timeout_s:.0f} s; call again")
        body = read_message(conn.fileno())
        if body is None:
            raise NotReadyError(f"the server ended; see {server_home(root) / 'server.err'} and its log")
        message = json.loads(body)
        method, params = message.get("method"), message.get("params") or {}
        if method is None and message.get("id") == initialize["id"]:
            if "error" in message:
                return body
            answer = body
            conn.sendall(framed({"jsonrpc": "2.0", "method": "initialized", "params": {}}))
        elif method is not None and "id" in message:
            conn.sendall(framed({"jsonrpc": "2.0", "id": message["id"], "result": None}))
        elif method == "intellij/workspaceImportStatus":
            result_file.unlink(missing_ok=True)
        elif method == "intellij/importLog" and params.get("type") in (1, 2):
            build_errors.append(params.get("message", "").strip())
        elif method == "intellij/workspaceImportState" and params.get("phase") == "FINISHED":
            error = import_error(params)
            if error:
                # Gradle's own report starts at FAILURE; the lines after it name the file and the cause.
                start = next((i for i, line in enumerate(build_errors) if line.startswith("FAILURE")), 0)
                error = " | ".join([error, *build_errors[start : start + 3]])[:800]
            result = error or IMPORT_OK
            partial = result_file.with_suffix(f".{os.getpid()}")
            partial.write_text(result)
            partial.replace(result_file)
        elif method == "intellij/ready-for-test" and answer is not None:
            result = result or joined_import_result(root)
            if result != IMPORT_OK:
                raise NotReadyError(f"{result}; server log: {server_log(root)}")
            return answer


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
    home = server_home(root)
    home.mkdir(parents=True, exist_ok=True)
    sock_path, slot_note = home / "sock", home / "index-dir"
    # Sessions that start together wait here, so only one of them starts the server.
    with (home / "start.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        conn = connect(sock_path)
        if conn is None:
            sock_path.unlink(missing_ok=True)
            import_result_file(root).unlink(missing_ok=True)
            claim = claim_index_dir(root)
            if claim is None:
                print(f"kotlin-lsp-proxy: all {MAX_INDEX_SLOTS} index slots busy; server default", file=sys.stderr)
            slot_note.write_text(str(claim[0]) if claim else "")
            # Its own session: the server outlives the session that started it and ends by its idle timeout.
            # It inherits the slot lock, so the slot stays taken for the server's life.
            with (home / "server.err").open("wb") as errors:
                server = subprocess.Popen(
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
                if server.poll() is not None:
                    # E.g. an expired EAP build; the reason is the log's last line.
                    raise NotReadyError(f"the server exited at start, code {server.returncode}: {last_log_line(root)}")
                conn = connect(sock_path)
            if conn is None:
                raise NotReadyError(f"no server on {sock_path} after {START_TIMEOUT_S} s; see {home / 'server.err'}")
    index_dir = slot_note.read_text()
    return conn, Path(index_dir) if index_dir else None


def bridge(conn: socket.socket) -> int:
    """Relays the client's stdin to the server and the server's answers to stdout until either side ends."""

    def answers() -> None:
        out = sys.stdout.buffer
        while chunk := conn.recv(65536):
            out.write(chunk)
            out.flush()
        # The server is gone: the client sees EOF.
        os._exit(0)

    # The server got `initialized` from start_workspace; the client's own is the next message.
    first = read_message(sys.stdin.fileno())
    if first is None:
        return 0
    if json.loads(first).get("method") != "initialized":
        conn.sendall(framed(json.loads(first)))
    threading.Thread(target=answers, daemon=True).start()
    with contextlib.suppress(BrokenPipeError):
        while chunk := os.read(sys.stdin.fileno(), 65536):
            conn.sendall(chunk)
    return 0


def warm(root: Path, command: list[str]) -> int:
    """Starts the server and the import of `root` in the background, so a session's first LSP call waits less."""
    # The caller (a session-start hook) returns at once and must not wait on our output.
    if os.fork():
        return 0
    os.setsid()
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    conn, index_dir = shared_server(root, command)
    initialize = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"processId": None, "capabilities": {}}}
    # Stays until the end: the import stops with its last client. A failure is reported by the next LSP call.
    with contextlib.suppress(NotReadyError):
        start_workspace(conn, retarget(initialize, root, index_dir), root, WARM_TIMEOUT_S)
    return 0


def serve(root: Path, command: list[str]) -> int:
    """Answers the client's `initialize` when the workspace is ready, then relays; exit 1 when it cannot become ready."""
    body = read_message(sys.stdin.fileno())
    if body is None:
        return 0
    initialize = json.loads(body)
    try:
        conn, index_dir = shared_server(root, command)
        answer = start_workspace(conn, retarget(initialize, root, index_dir), root, READY_TIMEOUT_S)
    except (NotReadyError, OSError) as error:
        text = f"Kotlin LSP not ready: {error}"
        print(f"kotlin-lsp-proxy: {text}", file=sys.stderr)
        failure = {"jsonrpc": "2.0", "id": initialize.get("id"), "error": {"code": -32002, "message": text}}
        sys.stdout.buffer.write(framed(failure))
        sys.stdout.buffer.flush()
        return 1
    sys.stdout.buffer.write(framed(json.loads(answer)))
    sys.stdout.buffer.flush()
    return bridge(conn)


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
    if shutil.which(command[0]) is None:
        print(f"kotlin-lsp-proxy: {command[0]} not found on PATH", file=sys.stderr)
        return 127
    return warm(root, command) if warm_only else serve(root, command)


if __name__ == "__main__":
    sys.exit(main())
