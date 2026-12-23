"""Replace map sprites in US Advance Wars 2 and AW2 Extended."""

from .framework import Pointer, UInt8, UInt16

# The five armies can share graphics or use different slots for the same unit.
ARMIES = 5
UNITS_PER_ARMY = 25  # One reserved entry followed by 24 unit IDs.
IDLE_TABLE = 0x499608
IDLE_SHEET = 0x10BE60
SLOTS_PER_FRAME = 27
MOVEMENT_TABLE = 0x49CD88
MOVEMENT_RECORD_SIZE = 36

# The same colors have different indices in the moving unit palette.
MOVEMENT_COLORS = (0, 1, 6, 2, 7, 8, 4, 5, 3, 10, 13, 11, 12, 15, 14, 9)


def _unit_id(game, unit):
    if game.read(0xAC, 4) != b'AW2E':
        raise ValueError("Expected a US Advance Wars 2 ROM (AW2E)")
    # ROM hacks may keep the game code but relocate the graphics tables.
    for address, expected in (
        (0x26194, IDLE_SHEET),
        (0x261C4, IDLE_TABLE),
        (0x35B24, MOVEMENT_TABLE),
    ):
        if Pointer(UInt8, address, game).read() != expected:
            raise ValueError("Unsupported map sprite layout")

    if unit not in game.unit_order() or unit.startswith("empty"):
        raise ValueError(f"Unknown or unused unit: {unit}")
    stats = getattr(game.units, unit)
    if stats.price.read() == 0 and stats.movement.read() == 0:
        raise ValueError(f"Unit slot for {unit} is unused in this ROM")
    # Both tables reserve entry zero.
    return game.unit_order().index(unit) + 1


def _encode_frame(rows, size, *, moving=False):
    if len(rows) != size or any(len(row) != size for row in rows):
        raise ValueError(f"Expected a {size}x{size} sprite")
    palette = MOVEMENT_COLORS if moving else range(16)
    pixels = [[palette[int(c, 16)] for c in row.replace('.', '0')] for row in rows]

    # GBA tiles are 8x8, with the left pixel in the low nibble of each byte.
    tiles = []
    for top in range(0, size, 8):
        for left in range(0, size, 8):
            tile = bytearray()
            for row in pixels[top:top + 8]:
                for x in range(left, left + 8, 2):
                    tile.append(row[x] | (row[x + 1] << 4))
            tiles.append(tile)

    if moving:
        # AW2 draws moving units one tile at a time, starting at bottom right.
        tiles.reverse()
    return b''.join(tiles)


def set_idle_sprite(game, unit, frames):
    """Replace all three 16x16 idle frames for every army, including menu icons."""
    unit_id = _unit_id(game, unit)
    if len(frames) != 3:
        raise ValueError("Expected three idle frames")
    encoded = [_encode_frame(frame, 16) for frame in frames]

    slots = set()
    for army in range(ARMIES):
        entry = IDLE_TABLE + 2 * (UNITS_PER_ARMY * army + unit_id)
        slot = UInt16(entry, game).read()
        if slot >= SLOTS_PER_FRAME:
            raise ValueError(f"Invalid map sprite slot {slot}")
        slots.add(slot)

    for slot in slots:
        for frame, data in enumerate(encoded):
            index = frame * SLOTS_PER_FRAME + slot
            game.write(IDLE_SHEET + index * len(data), data)


def _literal_lz77(data):
    """Write a GBA LZ77 stream with only literal blocks of eight bytes."""
    stream = bytearray(b'\x10') + len(data).to_bytes(3, 'little')
    for i in range(0, len(data), 8):
        stream.append(0)  # No back-references in this block.
        stream.extend(data[i:i + 8])
    return stream


def set_moving_sprite(game, unit, offset, *, left, down, up):
    """Store 24x24 movement frames in free space and point all armies at them."""
    unit_id = _unit_id(game, unit)
    record = MOVEMENT_TABLE + MOVEMENT_RECORD_SIZE * unit_id
    pointers = [Pointer(UInt8, record + 4 * army, game) for army in range(ARMIES)]

    # The existing animation controls frame count and timing. AW2 mirrors left
    # for rightward movement. Helicopters and ships use two frames per direction.
    count = len(left)
    if count not in (2, 3) or len(down) != count or len(up) != count:
        raise ValueError("Supply two or three frames for each direction")
    frames = [*left, *down, *up]
    data = b''.join(_encode_frame(frame, 24, moving=True) for frame in frames)
    stream = _literal_lz77(data)
    for pointer in pointers:
        if game.read(pointer.read(), 4) != stream[:4]:
            raise ValueError(f"Movement data for {unit} does not match the supplied frame count")

    if offset < 0 or offset % 4:
        raise ValueError("Choose a four-byte aligned ROM offset")
    if game.read(offset, len(stream)) != b'\xff' * len(stream):
        raise ValueError(f"Need {len(stream)} unused bytes at {offset:#x}")

    game.write(offset, stream)
    for pointer in pointers:
        pointer.write(offset)
