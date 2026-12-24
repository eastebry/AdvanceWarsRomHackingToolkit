# AdvanceWars2 Rom Hacking Toolkit
Project to build a better tool for modding the classic GBA game: Advance Wars 2

Use the [ROM editor](editor/) to inspect, edit and run your ROM in the browser. Install it as a desktop app to work offline.

## Usage
Clone this repository, install `pipenv`, then try out the examples:

```
pipenv shell
python -m aw2mods.examples.transport_units advancewars2.gba modified_advancewars2.gba

```
See [the examples](aw2mods/examples) for more ways to edit a ROM.

## Custom unit map sprites

Try the [hovering saucer example](aw2mods/examples/custom_unit_sprite.py) with your own US Advance Wars 2 ROM. From the repository root, run

```sh
pipenv install
pipenv run python -m aw2mods.examples.custom_unit_sprite advancewars2.gba saucer.gba
```

Boot `saucer.gba` and buy a Tank at a factory. In the original game, Versus → Classic → Bean Island gives you enough funds on day one. Move the tank on your next turn. The small factory icon, map unit and movement animation all use the saucer. The large portrait, combat graphics and unit stats stay the same.

### Draw your own

Edit `SAUCER` in the example. Each row is a string of 16 pixels. Use `.` or `0` for transparent pixels, `1` for white, `2` through `7` for army colors from light to dark, and `F` for a dark outline. For a static icon, replace the call that builds the three frames with `frames = [SAUCER] * 3`.

The two functions in [sprites.py](aw2mods/sprites.py) can be used independently. Both change the chosen unit for all five armies.

- `set_idle_sprite(game, "tank", frames)` writes three 16×16 frames. It reads the slot for each army from the ROM so it can handle shared vehicles and army-specific infantry.
- `set_moving_sprite(game, "tank", offset, left=left, down=down, up=up)` takes lists of 24×24 frames in the same colors. The game mirrors the left frames for rightward travel. Tanks use three frames per direction. Helicopters and ships use two. The original animation sets the timing.

Movement data needs a separate, four-byte aligned **file offset** for each unit. The example uses `0x7FE000`. The writer checks for unused space filled with `FF` before updating the pointers. Allow 2,920 bytes for nine frames or 1,948 bytes for six. Start from the original ROM when iterating so the previous run's data doesn't occupy that space.

For AW2 Extended, use `AdvanceWarsTwoExtended` when targeting its extra units. The example's `tank` ID is the same in both versions.

## TODO
There's a lot that's not implemented yet. This is very much a work in progress


## Documentation
https://forums.warsworldnews.com/viewtopic.php?f=11&t=11130
COs: https://forums.warsworldnews.com/viewtopic.php?t=5
