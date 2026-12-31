"""Behaviour tests for modules (fake interactions) and the package installer (needs network)."""
import asyncio, importlib, pathlib, shutil, subprocess, sys, tempfile
from unittest.mock import AsyncMock, MagicMock

ROOT = pathlib.Path(__file__).resolve().parent.parent / "app/src/main"
tmp = pathlib.Path(tempfile.mkdtemp())
shutil.copytree(ROOT / "assets/template", tmp / "p")
shutil.copytree(ROOT / "assets/modules", tmp / "p/modules")
sys.path[:0] = [str(tmp / "p"), str(ROOT / "python")]


def interaction(user_id):
    i = MagicMock()
    i.guild_id = 5
    i.user.id = user_id
    i.response.send_message = AsyncMock()
    return i


def said(i):
    return i.response.send_message.await_args.args[0]


def member(user_id):
    m = MagicMock()
    m.id, m.bot, m.mention, m.display_name = user_id, False, f"<@{user_id}>", "u"
    return m


async def modules():
    load = lambda n: importlib.import_module("modules." + n)
    eco, daily, lvl, auto, resp, store = load("economy"), load("daily"), load("leveling"), load("automod"), load("auto_responder"), __import__("botkit").store
    d = daily.Daily()
    i = interaction(1); await d.daily.callback(d, i); assert "+100" in said(i), said(i)
    i = interaction(1); await d.daily.callback(d, i); assert "Come back" in said(i)
    e = eco.Economy()
    i = interaction(1); await e.pay.callback(e, i, member(2), 40); assert "Sent 40" in said(i)
    assert store.get("coins:5:1") == 60 and store.get("coins:5:2") == 40
    i = interaction(1); await e.pay.callback(e, i, member(2), 1000); assert "isn't possible" in said(i)
    assert lvl.level_of(99) == 0 and lvl.level_of(400) == 2
    a = auto.AutoMod()
    assert a.violation("join discord.gg/abc", 1, 0) == "invite link"
    assert [a.violation("x", 2, 0) for _ in range(7)][-1] == "spam"
    assert resp.answer("well Hello there", ["hello=Hi!"]) == "Hi!" and resp.answer("shellout", ["hello=Hi"]) is None
    print("ok   economy, daily, leveling, automod, auto responder")


def packages():
    from studio import installer, terminal, tools
    target = str(tmp / "p/.packages")
    installer.install(["cowsay", "python-dotenv>=1"], target)
    out = subprocess.run([sys.executable, "-c", "import sys;sys.path.insert(0,sys.argv[1]);import cowsay,dotenv", target])
    assert out.returncode == 0
    installer.uninstall("cowsay", target)
    assert not (tmp / "p/.packages/cowsay/__init__.py").exists()
    try:
        installer.install(["numpy==2.1.0"], target)
        raise AssertionError("native package should be refused")
    except installer.InstallError as error:
        assert "pure-Python" in str(error)
    log = str(tmp / "t.log")
    for command in ("pip list", 'python -c "print(6*7)"', "echo shell-works", "python nope.py"):
        terminal.execute(command, str(tmp / "p"), log)
    text = open(log).read()
    assert "python-dotenv==" in text and "\n42\n" in text and "shell-works\n" in text and "FileNotFoundError" in text
    assert tools.check("def f(:\n") and tools.check("x = 1\n") == ""
    print("ok   install, uninstall, refuse native, terminal, syntax check")


asyncio.run(modules())
packages()
