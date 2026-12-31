"""End-to-end test: real discord.py and the real runner against a local fake Discord.

Run:  python tests/test_e2e.py   (needs discord.py, aiohttp, packaging)
"""
import asyncio, json, os, pathlib, shutil, sys, tempfile, threading, time, types

from aiohttp import web

ROOT = pathlib.Path(__file__).resolve().parent.parent / "app/src/main"
sys.path.insert(0, str(ROOT / "python"))
import discord, yarl
from discord.http import Route
from studio import runner

TOKEN = "fake.token.abcdefghijklmnop"
seen = {"presence": [], "sync": [], "identify": 0, "messages": []}
sockets = []
USER = {"id": "1", "username": "TestBot", "discriminator": "0", "avatar": None, "bot": True}


def reply(data):  # discord.py only parses JSON when the content type matches exactly
    return web.Response(body=json.dumps(data).encode(), headers={"Content-Type": "application/json"})


async def rest(request):
    path = request.path.removeprefix("/api/v10")
    if request.headers.get("Authorization") != "Bot " + TOKEN:
        return web.Response(status=401, body=b'{"message":"401","code":0}', headers={"Content-Type": "application/json"})
    if path == "/users/@me":
        return reply(USER)
    if path == "/oauth2/applications/@me":
        return reply({"id": "1", "name": "TestBot", "icon": None, "description": "", "bot_public": True,
                      "bot_require_code_grant": False, "owner": USER, "verify_key": "x", "flags": 0})
    if path.endswith("/commands"):
        body = await request.json()
        seen["sync"].append(sorted(c["name"] for c in body))
        return reply([dict(c, id=str(100 + i), application_id="1", version="1") for i, c in enumerate(body)])
    return reply({})


async def gateway(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    sockets.append(ws)
    await ws.send_json({"op": 10, "d": {"heartbeat_interval": 40000}})
    async for msg in ws:
        data = json.loads(msg.data)
        if data["op"] == 1:
            await ws.send_json({"op": 11})
        elif data["op"] == 2:
            seen["identify"] += 1
            await ws.send_json({"op": 0, "s": 1, "t": "READY", "d": {
                "v": 10, "user": USER, "guilds": [], "session_id": "s", "resume_gateway_url": "ws://127.0.0.1:8765/gw",
                "application": {"id": "1", "flags": 0}}})
        elif data["op"] == 3:
            seen["presence"].append(data["d"])
    return ws


def serve():
    async def main():
        app = web.Application()
        app.router.add_get("/gw", gateway)
        app.router.add_route("*", "/api/v10/{tail:.*}", rest)
        r = web.AppRunner(app)
        await r.setup()
        await web.TCPSite(r, "127.0.0.1", 8765).start()
        await asyncio.Event().wait()
    asyncio.run(main())


def wait(check, what, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        if check():
            print("ok  ", what, file=sys.__stdout__)
            return
        time.sleep(0.1)
    raise AssertionError("timed out: " + what)


def main():
    threading.Thread(target=serve, daemon=True).start()
    time.sleep(1)
    Route.BASE = "http://127.0.0.1:8765/api/v10"
    discord.gateway.DiscordWebSocket.DEFAULT_GATEWAY = yarl.URL("ws://127.0.0.1:8765/gw")

    tmp = pathlib.Path(tempfile.mkdtemp())
    project, slot, log = tmp / "p", tmp / "slot", tmp / "bot.log"
    shutil.copytree(ROOT / "assets/template", project)
    (project / "modules").mkdir()
    catalog = json.loads((ROOT / "assets/modules/catalog.json").read_text())
    for m in catalog:
        shutil.copy(ROOT / f"assets/modules/{m['id']}.py", project / "modules")
    config = {"modules": {m["id"]: {s["key"]: s["default"] for s in m["settings"]} for m in catalog},
              "presence": {"type": "watching", "text": "the tests", "status": "idle"}}
    (project / "config.json").write_text(json.dumps(config))
    slot.mkdir()
    result = []
    env = json.dumps({"DISCORD_TOKEN": TOKEN})

    def start():
        t = threading.Thread(target=lambda: result.append(runner.run(str(project), str(slot), str(log), env)), daemon=True)
        t.start()
        return t

    state = lambda: json.loads((slot / "state.json").read_text()) if (slot / "state.json").exists() else {}
    try:
        thread = start()
        wait(lambda: state().get("state") == "online", "bot logs in and reaches online")
        wait(lambda: seen["sync"], "slash commands synced")
        print("    commands:", seen["sync"][-1], file=sys.__stdout__)
        assert {"ping", "kick", "daily", "giveaway", "hello", "serverstats"} <= set(seen["sync"][-1])
        text = log.read_text()
        assert "Traceback" not in text, text
        assert text.count("Loaded modules.") == 15, text
        print("ok   all 15 modules loaded", file=sys.__stdout__)

        config["presence"] = {"type": "playing", "text": "new status", "status": "dnd"}
        config["modules"]["custom_commands"]["commands"] = ["bye=Bye!"]
        (project / "config.json").write_text(json.dumps(config))
        runner.update_presence()
        wait(lambda: any(p["status"] == "dnd" and p["activities"][0]["name"] == "new status" for p in seen["presence"]),
             "presence changes live")
        (project / "modules/giveaway.py").unlink()
        runner.reload()
        wait(lambda: len(seen["sync"]) > 1 and state()["state"] == "online", "reload re-syncs without reconnecting")
        assert "bye" in seen["sync"][-1] and "hello" not in seen["sync"][-1] and "giveaway" not in seen["sync"][-1]
        assert seen["identify"] == 1
        runner.stop()
        thread.join(15)
        assert result == ["stopped"], (result, log.read_text())
        print("ok   stop closes cleanly", file=sys.__stdout__)

        runner.reset(); result.clear()
        thread = start()
        wait(lambda: seen["identify"] == 2 and state()["state"] == "online", "starts again")
        runner.stop(); thread.join(15)

        runner.reset(); result.clear()
        (project / "main.py").write_text("import os\nprint(os.environ['DISCORD_TOKEN'])\n" + (project / "main.py").read_text())
        env = json.dumps({"DISCORD_TOKEN": "wrong.token.000000000000"})
        start().join(30)
        assert result == ["fatal"], (result, log.read_text())
        assert "wrong.token" not in log.read_text() and "[hidden]" in log.read_text()
        assert "rejected the token" in state()["message"]
        print("ok   bad token reported, token hidden in logs", file=sys.__stdout__)

        runner.reset(); result.clear()
        (project / "main.py").write_text("raise RuntimeError('boom')\n")
        start().join(10)
        assert result == ["crashed"] and "boom" in state()["message"]
        print("ok   crash detected", file=sys.__stdout__)
    except BaseException:
        print(log.read_text()[-5000:] if log.exists() else "no log")
        raise


if __name__ == "__main__":
    main()
