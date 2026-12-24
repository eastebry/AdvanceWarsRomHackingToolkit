# AW2 ROM Editor

Open your own 8 MiB US Advance Wars 2 or AW2 Extended `.gba` file. Choose a unit to
inspect its fields alongside the ROM bytes, change a value and run the result.

## Use the editor or install it on your desktop

1. Open the hosted editor in Chrome or Edge while online. The first visit caches
   about 17 MiB, including the Python runtime and the game player.
2. Wait for **Ready offline**. Click **Install app** if it appears, or use the
   browser's install option in the address bar or menu.
3. Launch **AW2 ROM Editor** from your desktop app launcher. You can disconnect
   before opening a ROM. **Run** needs WebGL 2.

The browser reads your file locally. The offline cache contains the application
only. **Export ROM** before closing or reloading to keep your changes. Reopen the
exported file next time. Clearing site data removes the offline cache.

To update, open the app online and close all its tabs and windows when the update
is ready. The next launch uses the new version.

## Build or preview locally

Building uses Python 3.9+ and npm. Users of the hosted or installed editor
do not need either tool. From the repository root, run

```sh
npm install --prefix editor
python -m editor.build
python -m http.server 5050 --bind 127.0.0.1 --directory editor/dist
```

Open [http://127.0.0.1:5050/](http://127.0.0.1:5050/). The last command is
an optional static file preview. Stop it after offline setup. Use HTTPS or
localhost for service workers. Opening the HTML file directly won't work.

## Publish on GitHub Pages

In the repository's **Settings → Pages**, choose **GitHub Actions** as the
source. The [Pages workflow](../.github/workflows/editor-pages.yml) builds
and deploys the static files from `editor/dist` on changes to the editor or
library on `master`. For the first deployment, you can also run **Publish AW2
editor** manually from the Actions tab on `master`.

The app uses relative paths for its manifest, workers, Python files and player.
The default project URL is `https://eastebry.github.io/AdvanceWarsRomHackingToolkit/`.
Keep the trailing slash. Any static HTTPS host can serve the same directory.

## Try changing the price of a Tank

1. Choose or drop a ROM. The status bar shows which Python model was loaded.
2. Select **Tank** and the **Unit** tab. Click **Price** to highlight both bytes at
   `0x5D5C8E`. Clicking either byte in the hex view selects the field.
3. Enter `410` and press Enter or leave the field. The two bytes become `9A 01`
   in little-endian order. Gold marks show changes from the uploaded file.
4. Click **Run**. Start a new Versus game on Bean Island and select the factory
   above your HQ. A Tank costs 4,100 funds because prices are stored in tens.
   Use the arrow keys to move, Enter for Start, Z for A and X for B.
5. Close the player to keep editing. Each run boots a fresh copy of the current
   ROM. Use **Export ROM** to save a separate `-edited.gba` file.

## Inspect and edit

- Switch between **Hex** and **Objects** without losing the selected field.
  The path above both views shows where the object lives. For example, click
  **Units** in **Units › Tank › Primary damage** to inspect the containing
  struct, or **Tank** to return to the unit.
- In **Objects**, expand a row with its chevron. Select **Type** to sort all
  objects across the ROM, including collapsed branches. Click again to reverse
  the order. You can also sort by offset or size, or filter by name or type.
  **Hierarchy** clears the filter and restores the tree.
- In **Hex**, the peach line beside the offsets marks a struct. The teal outline
  encloses the selected unit and both of its damage tables. Click a byte to
  inspect its innermost object, or enter a hex offset to jump anywhere.
- **Primary** and **Secondary** list damage against each target. **Transport**
  appears for units with a transport table. **Via pointer** means the table is
  stored separately. Units that share a table share edits.
- Use **Undo** and **Redo** or Ctrl/Cmd+Z and Ctrl/Cmd+Shift+Z outside a text
  field. Escape cancels a number you are still typing.
- Pointer addresses, text indices and unmapped bytes are read-only. The editor
  checks field widths and limits transport capacity to two. Values that fit
  in a field can still cause problems in the game. Keep an original copy.

## How it works

A module worker runs the Python `Document` and `aw2mods` through Pyodide.
It sends the editor a description of the objects and the changed bytes from
each edit, undo or redo. The hex view, export and EmulatorJS/mGBA all use
the resulting bytes. No application server or runtime CDN is required.

Both variants have an `AW2E` header. The editor checks the map sprite table and
five unit IDs that Extended fills in, then constructs `AdvanceWarsTwo` or
`AdvanceWarsTwoExtended`. ROM hacks that relocate or repurpose these tables
may be unrecognized. The inspector gets field offsets, sizes, types and comments
from `aw2mods` and applies edits through each field's `write()` method.
