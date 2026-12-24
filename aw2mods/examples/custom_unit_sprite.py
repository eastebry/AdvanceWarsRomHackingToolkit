"""Give the tank a hovering saucer on the map, in the factory and in motion."""

from argparse import ArgumentParser
from pathlib import Path

from aw2mods import AdvanceWarsTwo
from aw2mods.sprites import set_idle_sprite, set_moving_sprite


# Each character is one pixel. Dots are transparent, F is the outline,
# 1 is white and 2 through 7 use the current army's colors.
SAUCER = (
    "................",
    "................",
    "......FFFF......",
    ".....F11AAF.....",
    "....F1AAACDF....",
    "....FAAACDDF....",
    "...FFCCCCDDFF...",
    "..F2223334445F..",
    ".F234555555566F.",
    "F11123444445667F",
    "F7B7766776677B7F",
    ".FF7777777777FF.",
    "...FFFBBBBFFF...",
    "......FFFF......",
    "................",
    "................",
)


def hover(light):
    # Sweep a running light across the rim.
    frame = list(SAUCER)
    frame[10] = frame[10][:light] + "11" + frame[10][light + 2:]
    return frame


def moving(frame):
    # Center the craft horizontally and align its base with the map tile.
    return ["." * 24] * 8 + ["...." + row + "...." for row in frame]


def main(input_rom, output_rom):
    output_rom = Path(output_rom)
    if output_rom.exists() and output_rom.samefile(input_rom):
        raise ValueError("Choose a different output file to preserve the original ROM")

    game = AdvanceWarsTwo(input_rom)
    frames = [hover(4), hover(7), hover(10)]
    set_idle_sprite(game, "tank", frames)

    # A round saucer can face every direction with the same artwork.
    # Use different sets here for a vehicle with a distinct front and back.
    flight = [moving(frame) for frame in frames]
    set_moving_sprite(game, "tank", 0x7FE000, left=flight, down=flight, up=flight)
    game.export(output_rom)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("input_rom", type=Path)
    parser.add_argument("output_rom", type=Path)
    args = parser.parse_args()
    main(args.input_rom, args.output_rom)
