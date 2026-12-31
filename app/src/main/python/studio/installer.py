"""A small pip for pure-Python wheels.

Android can't compile packages on the device, so only 'py3-none-any' wheels are
installed. Native packages the app needs (aiohttp etc.) are built into the APK.
"""
import csv
import hashlib
import io
import json
import os
import shutil
import urllib.request
import zipfile
from importlib import metadata

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import InvalidVersion, Version

INDEX = "https://pypi.org/pypi"


class InstallError(Exception):
    pass


def _fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "BotStudio/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def _installed(target):
    """name -> version for project packages plus those built into the app."""
    found = {}
    for dist in metadata.distributions():
        name = dist.metadata["Name"]
        if name:
            found[canonicalize_name(name)] = dist.version
    if os.path.isdir(target):
        for dist in metadata.distributions(path=[target]):
            found[canonicalize_name(dist.metadata["Name"])] = dist.version
    return found


def _pick(name, specifier):
    try:
        data = json.loads(_fetch(f"{INDEX}/{name}/json"))
    except Exception as error:
        raise InstallError(f"Could not look up '{name}': {error}") from None
    versions = []
    for raw in data["releases"]:
        try:
            versions.append((Version(raw), raw))
        except InvalidVersion:
            continue
    allowed = set(specifier.filter(v for v, _ in versions))
    for version, raw in sorted(versions, reverse=True):
        if version not in allowed:
            continue
        for item in data["releases"][raw]:
            if item.get("yanked") or not item["filename"].endswith(".whl"):
                continue
            tags = parse_wheel_filename(item["filename"])[3]
            if any(t.interpreter.startswith("py3") and t.abi == "none" and t.platform == "any" for t in tags):
                return raw, item
    raise InstallError(f"'{name}{specifier}' has no pure-Python wheel, so it can't be installed on the phone.")


def _extract(blob, target):
    root = os.path.realpath(target)
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        for info in archive.infolist():
            path = info.filename
            parts = path.split("/")
            if parts[0].endswith(".data"):  # wheel data dirs: keep only importable code
                if len(parts) < 3 or parts[1] not in ("purelib", "platlib"):
                    continue
                path = "/".join(parts[2:])
            dest = os.path.realpath(os.path.join(root, path))
            if not dest.startswith(root + os.sep):
                raise InstallError("Unsafe path inside wheel: " + info.filename)
            if info.is_dir():
                os.makedirs(dest, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as out:
                out.write(archive.read(info))
    return root


def uninstall(name, target, log=print):
    name = canonicalize_name(name)
    removed = False
    if os.path.isdir(target):
        for dist in list(metadata.distributions(path=[target])):
            if canonicalize_name(dist.metadata["Name"]) != name:
                continue
            for file in dist.files or []:
                path = os.path.realpath(str(dist.locate_file(file)))
                if path.startswith(os.path.realpath(target) + os.sep) and os.path.isfile(path):
                    os.remove(path)
            info = getattr(dist, "_path", None)
            if info:
                shutil.rmtree(str(info), ignore_errors=True)
            removed = True
    log(f"Removed {name}" if removed else f"{name} is not installed in this project")
    return removed


def install(requirements, target, log=print):
    """Installs requirement strings (and their dependencies) into target."""
    os.makedirs(target, exist_ok=True)
    queue = [(Requirement(r), True) for r in requirements]
    seen = set()
    while queue:
        requirement, direct = queue.pop(0)
        name = canonicalize_name(requirement.name)
        key = (name, str(requirement.specifier), tuple(sorted(requirement.extras)))
        if key in seen:
            continue
        seen.add(key)
        current = _installed(target).get(name)
        if current and requirement.specifier.contains(current, prereleases=True):
            if direct:
                log(f"Already installed: {name} {current}")
            continue
        version, item = _pick(name, requirement.specifier)
        log(f"Downloading {name} {version}…")
        blob = _fetch(item["url"])
        if hashlib.sha256(blob).hexdigest() != item["digests"]["sha256"]:
            raise InstallError(f"Checksum mismatch for {name}")
        if current:
            uninstall(name, target, log=lambda _: None)
        _extract(blob, target)
        log(f"Installed {name} {version}")
        for dist in metadata.distributions(path=[target]):
            if canonicalize_name(dist.metadata["Name"]) != name:
                continue
            for line in dist.requires or []:
                child = Requirement(line)
                extras = requirement.extras or {""}
                if child.marker is None or any(child.marker.evaluate({"extra": e}) for e in extras):
                    child.marker = None
                    queue.append((child, False))


def read_requirements(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        lines = (line.split("#", 1)[0].strip() for line in f)
        return [line for line in lines if line and not line.startswith("-")]


def listing(target):
    return "\n".join(f"{n}=={v}" for n, v in sorted(_installed(target).items()))
