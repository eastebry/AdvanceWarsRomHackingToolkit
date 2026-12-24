"""One in-memory document per browser worker."""

from js import Object
from pyodide.ffi import to_js

from .document import Document

document = None


def handle(message):
    global document
    try:
        if message.action == "open":
            # Keep the current document if a replacement fails to load.
            candidate = Document(bytes(message.rom.to_py()))
            result = candidate.describe()
            document = candidate
        elif message.action == "edit":
            result = document.edit(message.offset, message.value)
        elif message.action in ("undo", "redo"):
            result = document.history(message.action)
        else:
            raise ValueError("Unknown editor action.")
        return to_js({"result": result}, dict_converter=Object.fromEntries)
    except ValueError as error:
        return to_js({"error": str(error)}, dict_converter=Object.fromEntries)
