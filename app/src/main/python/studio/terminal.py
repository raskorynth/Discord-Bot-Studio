"""Console commands: pip, python and the Android shell."""
import os
import runpy
import shlex
import subprocess
import sys
import traceback

from . import installer
from .runner import LogWriter

HELP = """Commands:
  pip install <pkg>... | pip install -r requirements.txt
  pip uninstall <pkg> | pip list
  python file.py [args] | python -c "code"
  anything else runs in the Android shell (ls, cat, ping ...)"""


def _pip(args, project):
    target = os.path.join(project, ".packages")
    if args[:1] == ["install"]:
        names = [a for a in args[1:] if a not in ("-U", "--upgrade")]
        if names[:1] == ["-r"]:
            names = installer.read_requirements(os.path.join(project, names[1]))
        installer.install(names, target)
    elif args[:1] == ["uninstall"]:
        for name in args[1:]:
            if name != "-y":
                installer.uninstall(name, target)
    elif args[:1] in (["list"], ["freeze"]):
        print(installer.listing(target))
    else:
        print(HELP)


def _python(args, project):
    old_argv, old_path = sys.argv, list(sys.path)
    sys.path[:0] = [project, os.path.join(project, ".packages")]
    try:
        if args[:1] == ["-c"]:
            sys.argv = ["-c"] + args[2:]
            exec(args[1], {"__name__": "__main__"})
        elif args:
            sys.argv = args
            runpy.run_path(os.path.join(project, args[0]), run_name="__main__")
        else:
            print('Use: python file.py  or  python -c "print(1)"')
    finally:
        sys.argv, sys.path[:] = old_argv, old_path


def execute(command, project, log_path):
    writer = LogWriter(log_path)
    old = sys.stdout, sys.stderr, os.getcwd()
    sys.stdout = sys.stderr = writer
    try:
        os.chdir(project)
        print("$ " + command)
        words = command.split()
        head = words[0] if words else ""
        if head in ("help", "?"):
            print(HELP)
        elif head in ("pip", "pip3"):
            _pip(shlex.split(command)[1:], project)
        elif head in ("python", "python3"):
            _python(shlex.split(command)[1:], project)
        elif head:
            shell = "/system/bin/sh" if os.path.exists("/system/bin/sh") else "/bin/sh"
            result = subprocess.run([shell, "-c", command], capture_output=True, text=True,
                                    errors="replace", timeout=60)
            print((result.stdout + result.stderr).rstrip() or f"(exit {result.returncode})")
    except SystemExit as error:
        print(f"(exit {error.code})")
    except Exception as error:
        if isinstance(error, (installer.InstallError, subprocess.TimeoutExpired)):
            print(f"Error: {error}")
        else:
            traceback.print_exc()
    finally:
        writer.flush()
        sys.stdout, sys.stderr = old[0], old[1]
        os.chdir(old[2])
