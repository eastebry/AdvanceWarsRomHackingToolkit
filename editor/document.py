"""Translate the toolkit's objects into inspectable fields and reversible edits."""

from dataclasses import dataclass
from struct import unpack_from

from aw2mods import AdvanceWarsTwo, AdvanceWarsTwoExtended, TransportMatrix
from aw2mods.framework import Bool, Pointer, Struct
from aw2mods.game import TextIndex

ROM_SIZE = 8 * 1024 * 1024
SPRITE_TABLE = 0x499608


def load_game(data):
    if len(data) != ROM_SIZE or data[0xA0:0xB0] != b"ADVANCEWARS2AW2E":
        raise ValueError("Open an 8 MiB US Advance Wars 2 or AW2 Extended .gba file.")

    # Both versions use AW2E. Extended assigns sprites to five otherwise
    # unused unit IDs in the first army's map sprite table.
    if unpack_from("<I", data, 0x261C4)[0] != Pointer.GBA_POINTER_OFFSET + SPRITE_TABLE:
        raise ValueError("This file does not use the supported AW2 sprite table.")
    sprites = unpack_from("<25H", data, SPRITE_TABLE)
    extra_slots = tuple(sprites[i] for i in (4, 9, 12, 13, 18))
    if extra_slots == (21, 23, 24, 25, 26):
        return AdvanceWarsTwoExtended(data)
    if extra_slots == (0, 0, 0, 0, 0):
        return AdvanceWarsTwo(data)
    raise ValueError("Unrecognized AW2 unit layout. Try an unmodified US ROM.")


def read_text(index):
    text = index.dereference()
    if text.get_size() > 4096:
        raise ValueError("Invalid unit text. Check the ROM version.")
    return "".join(c for c in text.read() if c.isprintable() or c == "\r")


@dataclass
class Change:
    offset: int
    before: bytes
    after: bytes


class Document:
    def __init__(self, data):
        self.game = load_game(data)
        self.undo = []
        self.redo = []
        self.editable = {}
        self.groups = []
        self.units = {}
        self.add_group("units", "Struct", self.game.units, "Units")
        self.add_group(
            "unit_info_screens", "Struct", self.game.unit_info_screens, "Unit info screens"
        )
        for unit_id in self.game.INFO_ORDER:
            unit = getattr(self.game.units, unit_id)
            name = read_text(unit.name) or unit_id
            self.units[unit_id] = name
            path = f"units.{unit_id}"
            self.add_group(path, "Unit", unit, name, unit_id)
            for weapon in ("primary", "secondary"):
                member = f"{weapon}_weapon_damage"
                self.add_group(
                    f"{path}.{member}",
                    weapon.title(),
                    getattr(unit, member),
                    f"{weapon.title()} damage",
                    unit_id,
                )
            if unit.transport_pointer.read() != Pointer.NULL_PTR:
                self.add_group(
                    f"{path}.transport_pointer",
                    "Transport",
                    unit.transport_pointer.dereference(),
                    "Transport",
                    unit_id,
                    linked=True,
                )
            self.add_group(
                f"unit_info_screens.{unit_id}",
                "Info",
                getattr(self.game.unit_info_screens, unit_id),
                name,
                unit_id,
            )

    def add_group(self, path, label, obj, title, unit=None, *, linked=False):
        group = dict(
            path=path,
            name=title,
            parent=path.rpartition(".")[0],
            linked=linked,
            unit=unit,
            label=label,
            type=type(obj).__name__,
            offset=obj.get_position(),
            size=obj.get_size(),
            fields=[],
        )
        self.groups.append(group)
        for name, field in obj.members().items():
            if isinstance(field, Struct):
                continue
            offset = field.get_position()
            item = dict(
                name=name,
                offset=offset,
                size=field.get_size(),
                type=type(field).__name__,
                value=field.read(),
                hint=field.comment,
            )
            if isinstance(field, Pointer):
                item["readonly"] = True
                pointer = item["value"]
                item["value"] = "NULL" if pointer == Pointer.NULL_PTR else f"0x{pointer:06X}"
                item["hint"] = "No pointer" if pointer == Pointer.NULL_PTR else "ROM file offset"
            elif isinstance(field, TextIndex):
                item["readonly"] = True
                item["hint"] = read_text(field)
            else:
                maximum = 2 ** (8 * field.get_size()) - 1
                if isinstance(obj, TransportMatrix) and name == "capacity":
                    maximum = 2
                item["max"] = maximum
                self.editable[offset] = (field, maximum)
            group["fields"].append(item)

    def describe(self):
        extended = isinstance(self.game, AdvanceWarsTwoExtended)
        return dict(
            title="AW2 Extended" if extended else "Advance Wars 2",
            model=type(self.game).__name__,
            units=self.units,
            groups=self.groups,
        )

    def edit(self, offset, value):
        if offset not in self.editable:
            raise ValueError("Choose an editable unit field.")
        field, maximum = self.editable[offset]
        if isinstance(field, Bool):
            if not isinstance(value, bool):
                raise ValueError("Expected a checkbox value.")
        elif type(value) is not int or not 0 <= value <= maximum:
            raise ValueError(f"Enter a whole number from 0 to {maximum}.")

        before = self.game.read(offset, field.get_size())
        field.write(value)
        after = self.game.read(offset, field.get_size())
        if after != before:
            self.undo.append(Change(offset, before, after))
            self.redo.clear()
        return self.patch(offset)

    def history(self, action):
        source, destination = (self.undo, self.redo) if action == "undo" else (self.redo, self.undo)
        if not source:
            raise ValueError(f"Nothing to {action}.")
        change = source.pop()
        self.game.write(change.offset, change.before if action == "undo" else change.after)
        destination.append(change)
        return self.patch(change.offset)

    def patch(self, offset):
        field, _ = self.editable[offset]
        return dict(
            offset=offset,
            value=field.read(),
            data=self.game.read_raw(offset, field.get_size()),
            undo=bool(self.undo),
            redo=bool(self.redo),
        )
