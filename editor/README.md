# AW2 ROM Editor

Open your own 8 MiB US Advance Wars 2 or AW2 Extended `.gba` file. Choose a unit to
inspect its fields alongside the ROM bytes, change a value and run the result.

## Start in a browser

From the repository root, use Python 3.9 or newer and npm.

```sh
python -m pip install -r editor/requirements.txt
npm install --prefix editor
python -m editor
```

Open [http://127.0.0.1:5050](http://127.0.0.1:5050) in a modern browser with WebGL 2.
Use `python -m editor --port 5051` to change the port. The npm step installs
EmulatorJS and its mGBA core locally for **Run**. You can inspect, edit and
export ROMs with just the Python dependencies.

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

## Desktop window

After the browser setup, install pywebview and run the same app in a native window.

```sh
# macOS or Windows
python -m pip install "pywebview>=6.2,<7"
# Linux with Qt
python -m pip install "pywebview[qt]>=6.2,<7"

python -m editor --desktop
```

If the desktop web view lacks WebGL 2, **Run** opens the local player in your
default browser. Keep the editor open while the game loads.

## How it works

Flask listens on the loopback interface. Uploads and edit history stay in the
local Python process. Export before reloading the page, replacing a ROM or
stopping the server. It keeps up to eight recent documents in memory.

Both variants have an `AW2E` header. The editor checks the map sprite table and
five unit IDs that Extended fills in, then constructs `AdvanceWarsTwo` or
`AdvanceWarsTwoExtended`. ROM hacks that relocate or repurpose these tables
may be unrecognized. The inspector gets field offsets, sizes, types and comments
from `aw2mods` and applies edits through each field's `write()` method.
