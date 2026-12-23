"""Local Flask application. Each upload gets a separate, unguessable workspace."""

from collections import OrderedDict
from pathlib import Path
from secrets import token_urlsafe
from threading import Lock

from flask import Flask, Response, abort, render_template, request, send_from_directory

from .document import Document, ROM_SIZE

app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=ROM_SIZE, TRUSTED_HOSTS=["127.0.0.1", "localhost", "[::1]"])
app.json.sort_keys = False
PLAYER = Path(app.root_path) / "node_modules" / "@emulatorjs"
documents = OrderedDict()
lock = Lock()


@app.after_request
def local_only(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "connect-src 'self' blob: data:; frame-ancestors 'self'"
    )
    return response


@app.get("/")
def home():
    can_run = (PLAYER / "emulatorjs/index.html").is_file() and (
        PLAYER / "core-mgba/mgba-wasm.data"
    ).is_file()
    return render_template("index.html", can_run=can_run)


@app.post("/open")
def open_rom():
    if request.mimetype != "application/octet-stream":
        abort(415)
    try:
        document = Document(request.get_data(cache=False))
    except (ValueError, OverflowError) as error:
        return {"error": str(error)}, 400

    key = token_urlsafe(20)
    with lock:
        # Bound memory usage even when tabs close without sending DELETE.
        documents[key] = document
        if len(documents) > 8:
            documents.popitem(last=False)
    return {"key": key, **document.describe()}


def lookup(key):
    if key not in documents:
        abort(410)
    documents.move_to_end(key)
    return documents[key]


@app.delete("/documents/<key>")
def close(key):
    with lock:
        documents.pop(key, None)
    return "", 204


@app.post("/documents/<key>/<action>")
def change(key, action):
    body = request.get_json()
    with lock:
        document = lookup(key)
        try:
            if action in ("undo", "redo"):
                return document.history(action)
            if action == "edit" and isinstance(body, dict) and type(body.get("offset")) is int:
                return document.edit(body["offset"], body.get("value"))
        except ValueError as error:
            return {"error": str(error)}, 400
    abort(400)


def rom_bytes(key):
    with lock:
        return lookup(key).game.read(0, ROM_SIZE)


@app.get("/roms/<key>.gba")
def rom(key):
    return Response(rom_bytes(key), mimetype="application/octet-stream")


# The installed player's own HTML page accepts ?rom=<filename> and loads
# roms/<filename> from this server. No player sources are bundled here.
@app.get("/play")
def play():
    return send_from_directory(PLAYER / "emulatorjs", "index.html")


@app.get("/docs/Logo-light.png")
def player_logo():
    return send_from_directory(PLAYER / "emulatorjs/docs", "Logo-light.png")


@app.get("/data/cores/<path:name>")
def core(name):
    return send_from_directory(PLAYER / "core-mgba", name)


@app.get("/data/<path:name>")
def assets(name):
    return send_from_directory(PLAYER / "emulatorjs/data", name)
