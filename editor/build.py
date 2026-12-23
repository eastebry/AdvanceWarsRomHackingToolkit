"""Build a self-contained static site with python -m editor.build."""

import hashlib
import json
import shutil
from pathlib import Path
from zipfile import ZipFile, ZipInfo

EDITOR = Path(__file__).resolve().parent
MODULES = EDITOR / "node_modules"
DIST = EDITOR / "dist"


def bundle_python():
    # Fixed timestamps keep the offline cache stable across identical builds.
    with ZipFile(DIST / "editor.zip", "w") as archive:
        for package in ("aw2mods", "editor"):
            folder = EDITOR.parent / package
            for source in sorted(folder.glob("*.py")):
                if source.name != "build.py":
                    archive.writestr(ZipInfo(f"{package}/{source.name}"), source.read_bytes())

    runtime = DIST / "pyodide"
    runtime.mkdir()
    for name in (
        "pyodide.mjs",
        "pyodide.asm.mjs",
        "pyodide.asm.wasm",
        "python_stdlib.zip",
        "pyodide-lock.json",
    ):
        shutil.copyfile(MODULES / "pyodide" / name, runtime / name)


def bundle_player():
    packages = MODULES / "@emulatorjs"
    player = packages / "emulatorjs"
    data = DIST / "data"
    data.mkdir()
    sources = player / "data"
    shutil.copyfile(sources / "loader.js", data / "loader.js")
    shutil.copyfile(sources / "emulator.css", data / "emulator.min.css")
    # npm ships individual scripts. Combine them in loader order under the
    # production filename so the player doesn't run its online debug checks.
    scripts = (
        "emulator.js",
        "nipplejs.js",
        "shaders.js",
        "storage.js",
        "gamepad.js",
        "GameManager.js",
        "socket.io.min.js",
        "compression.js",
    )
    bundle = b"\n;\n".join((sources / "src" / name).read_bytes() for name in scripts)
    (data / "emulator.min.js").write_bytes(bundle)
    shutil.copytree(
        sources / "compression", data / "compression", ignore=shutil.ignore_patterns("*.md")
    )
    shutil.copyfile(player / "LICENSE", data / "LICENSE.txt")

    core = packages / "core-mgba"
    shutil.copytree(core / "reports", data / "cores" / "reports")
    for name in ("mgba-wasm.data", "mgba-legacy-wasm.data"):
        shutil.copyfile(core / name, data / "cores" / name)


def write_service_worker():
    script = (EDITOR / "service-worker.js").read_text(encoding="utf-8")
    revision = hashlib.sha256(script.encode())
    assets = []
    for path in sorted(DIST.rglob("*")):
        if path.is_file():
            name = path.relative_to(DIST).as_posix()
            assets.append(name)
            revision.update(name.encode())
            revision.update(path.read_bytes())

    script = script.replace("__REVISION__", revision.hexdigest()[:16])
    script = script.replace("__ASSETS__", json.dumps(assets, indent=2))
    (DIST / "service-worker.js").write_text(script, encoding="utf-8")


def main():
    if not (MODULES / "pyodide").is_dir():
        raise SystemExit("Run npm install --prefix editor first.")
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    for path in (EDITOR / "static").iterdir():
        if path.suffix in {".html", ".css", ".js", ".webmanifest", ".png"}:
            shutil.copyfile(path, DIST / path.name)
    bundle_python()
    bundle_player()
    write_service_worker()
    print(f"Built {DIST}")


if __name__ == "__main__":
    main()
