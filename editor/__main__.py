"""Run with python -m editor [--desktop]."""

import argparse
from pathlib import Path

from .app import app, rom_bytes


def desktop():
    import webview

    window = webview.create_window(
        "AW2 ROM Editor", app, width=1360, height=880, min_size=(960, 600)
    )

    # Embedded browsers vary in their support for HTML downloads.
    def save_rom(key, filename):
        data = rom_bytes(key)
        paths = window.create_file_dialog(
            webview.FileDialog.SAVE,
            save_filename=Path(filename).name,
            file_types=("Game Boy Advance ROM (*.gba)",),
        )
        if paths:
            Path(paths[0]).write_bytes(data)

    window.expose(save_rom)
    webview.start()


def main():
    parser = argparse.ArgumentParser(description="Advance Wars 2 ROM editor")
    parser.add_argument("--desktop", action="store_true", help="Open a native window")
    parser.add_argument("--port", type=int, default=5050, help="Port for web mode")
    args = parser.parse_args()
    if args.desktop:
        desktop()
    else:
        app.run(host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
