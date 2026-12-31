"""Runs a bot project inside the current process and lets Android control it.

One process hosts one bot (see BotService.kt), so module-level state is safe.
"""
import asyncio
import io
import json
import logging
import os
import runpy
import sys
import threading
import time
import traceback

MAX_LOG = 1_000_000
_client = None
_loop = None
_stop = threading.Event()
_slot_dir = None
_hooked = False


class LogWriter(io.TextIOBase):
    """Appends to a log file, masking secrets and keeping the file small."""

    def __init__(self, path, secrets=()):
        self.path = path
        self.secrets = sorted((s for s in secrets if s and len(s) >= 6), key=len, reverse=True)
        self.pending = ""
        self.lock = threading.RLock()

    def writable(self):
        return True

    def redact(self, text):
        for secret in self.secrets:
            text = text.replace(secret, "[hidden]")
        return text

    def write(self, text):
        with self.lock:
            self.pending += text
            # Only whole lines are written so a secret split across writes is still caught.
            if "\n" in self.pending:
                done, self.pending = self.pending.rsplit("\n", 1)
                self._append(done + "\n")
        return len(text)

    def flush(self):
        with self.lock:
            if self.pending:
                self._append(self.pending)
                self.pending = ""

    def _append(self, text):
        try:
            if os.path.exists(self.path) and os.path.getsize(self.path) > MAX_LOG:
                with open(self.path, "rb") as f:
                    f.seek(-MAX_LOG // 2, os.SEEK_END)
                    tail = f.read()
                with open(self.path, "wb") as f:
                    f.write(tail)
            with open(self.path, "a", encoding="utf-8", errors="replace") as f:
                f.write(self.redact(text))
        except OSError:
            pass


def set_state(state, message="", **extra):
    """Publishes the bot state for the UI (atomic replace of state.json)."""
    if not _slot_dir:
        return
    path = os.path.join(_slot_dir, "state.json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    data.update(state=state, message=message, pid=os.getpid(), updated=time.time(), **extra)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def _hook_discord():
    """Remembers the client that connects, whatever variable the user stored it in."""
    global _hooked
    if _hooked:
        return
    import discord

    original_start = discord.Client.start

    async def start(self, *args, **kwargs):
        global _client, _loop
        _client, _loop = self, asyncio.get_running_loop()
        if _stop.is_set():
            return

        async def watch():
            await self.wait_until_ready()
            set_state("online", "Connected to Discord", user=str(self.user),
                      guilds=len(self.guilds), since=time.time())
            print(f"[studio] Online as {self.user} in {len(self.guilds)} server(s)")

        task = asyncio.get_running_loop().create_task(_safe(watch()))
        try:
            await original_start(self, *args, **kwargs)
        finally:
            task.cancel()

    discord.Client.start = start
    _hooked = True


async def _safe(coro):
    try:
        await coro
    except asyncio.CancelledError:
        raise
    except Exception:
        traceback.print_exc()


def _purge(project_dir):
    """Forgets modules imported from the project so edits take effect."""
    root = os.path.abspath(project_dir) + os.sep
    packages = os.path.join(root, ".packages") + os.sep
    for name, module in list(sys.modules.items()):
        path = os.path.abspath(getattr(module, "__file__", None) or "/")
        if path.startswith(root) and not path.startswith(packages):
            del sys.modules[name]


def _explain(error):
    """Turns common startup errors into (message, retry_is_pointless)."""
    name = type(error).__name__
    if name == "LoginFailure":
        return "Discord rejected the token. Set a valid bot token.", True
    if name == "PrivilegedIntentsRequired":
        return ("Enable 'Server Members' and 'Message Content' intents in the Developer "
                "Portal (Bot page), or turn them off in config.json."), True
    if name in ("ModuleNotFoundError", "ImportError"):
        return f"{error}. Add the package to requirements.txt and install it.", True
    if name == "SyntaxError":
        return f"Syntax error in {os.path.basename(error.filename or '?')} line {error.lineno}: {error.msg}", True
    return f"{name}: {error}", False


def run(project_dir, slot_dir, log_path, env_json, entry="main.py"):
    """Blocks while the bot runs. Returns 'stopped', 'crashed' or 'fatal'."""
    global _slot_dir, _client, _loop
    _slot_dir, _client, _loop = slot_dir, None, None
    env = json.loads(env_json or "{}")
    writer = LogWriter(log_path, env.values())
    old = sys.stdout, sys.stderr, os.getcwd(), dict(os.environ), list(sys.path)
    sys.stdout = sys.stderr = writer
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
    try:
        if _stop.is_set():
            return "stopped"
        os.environ.update(env)
        os.chdir(project_dir)
        sys.path[:0] = [project_dir, os.path.join(project_dir, ".packages")]
        _purge(project_dir)
        set_state("starting", "Connecting…")
        print(f"[studio] Starting {entry}")
        _hook_discord()
        runpy.run_path(os.path.join(project_dir, entry), run_name="__main__")
        if _stop.is_set():
            set_state("stopped", "Stopped")
            return "stopped"
        message = f"{entry} finished without keeping a connection open."
        set_state("stopped", message)
        print("[studio] " + message)
        return "stopped"
    except SystemExit:
        set_state("stopped", "The script called exit()")
        return "stopped"
    except BaseException as error:  # user code can raise anything
        if _stop.is_set():
            set_state("stopped", "Stopped")
            return "stopped"
        message, fatal = _explain(error)
        traceback.print_exc()
        print("[studio] " + message)
        set_state("crashed", writer.redact(message))
        return "fatal" if fatal else "crashed"
    finally:
        writer.flush()
        for handler in list(root.handlers):
            root.removeHandler(handler)
        sys.stdout, sys.stderr = old[0], old[1]
        os.chdir(old[2])
        os.environ.clear()
        os.environ.update(old[3])
        sys.path[:] = old[4]


def _submit(coro):
    if _loop is None or _loop.is_closed():
        coro.close()
        return None
    return asyncio.run_coroutine_threadsafe(_safe(coro), _loop)


def stop(timeout=8):
    """Closes the gateway connection cleanly. Safe to call from any thread."""
    _stop.set()
    if _client is not None:
        future = _submit(_client.close())
        if future:
            try:
                future.result(timeout)
            except Exception:
                pass


def reset():
    _stop.clear()


async def _reload():
    set_state("reloading", "Reloading modules…")
    extensions = getattr(_client, "extensions", None)
    if extensions is None:
        print("[studio] Reload needs a commands.Bot. Use Restart instead.")
    else:
        botkit = sys.modules.get("botkit")
        wanted = set(botkit.module_names()) if botkit else set(extensions)
        for name in list(extensions):
            if name not in wanted:
                await _client.unload_extension(name)
                print(f"[studio] Unloaded {name}")
        for name in sorted(wanted):
            try:
                if name in _client.extensions:
                    await _client.reload_extension(name)
                else:
                    await _client.load_extension(name)
                print(f"[studio] Reloaded {name}")
            except Exception:
                traceback.print_exc()
        try:
            if botkit:
                await botkit.sync_commands(_client)
        except Exception:
            traceback.print_exc()
    set_state("online", "Connected to Discord")


async def _presence():
    botkit = sys.modules.get("botkit")
    if botkit and _client.is_ready():
        await botkit.apply_presence(_client)
        print("[studio] Presence updated")


def reload():
    if _client is not None:
        _submit(_reload())


def update_presence():
    if _client is not None:
        _submit(_presence())
