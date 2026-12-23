import json
from aw2mods.framework import (
    Rom,
    Struct,
    UInt16,
    UInt8,
    Bool,
    Pointer,
    Type,
    DynamicString,
)

STRING_TABLE_POSITION = 0x610A38


class TextIndex(UInt16):
    """AW2 stores a 16-bit index into a table of GBA string pointers."""

    def dereference(self):
        address = STRING_TABLE_POSITION + 4 * self.read()
        return Pointer(DynamicString, address, self.get_rom()).dereference()

    def __str__(self):
        return f"[{self.read()}] {self.dereference().read()}"


class Unit(Struct):

    def __init__(self, position, parent):
        super().__init__(position, parent)

        # https://forums.warsworldnews.com/viewtopic.php?t=4
        self.name = TextIndex(0, self)
        self.primary_weapon_index = UInt16(2, self)
        self.secondary_weapon_index = UInt16(4, self)

        self.price = UInt16(6, self, comment="Value is one-tenth of the full unit price")
        self.uses_ammo = UInt16(8, self, comment="0x0A if the unit uses ammo")
        self.movement = UInt8(10, self, comment="The game will crash if this number is too big")
        self.max_ammo = UInt8(11, self)
        self.vision = UInt8(12, self)
        self.min_range = UInt8(14, self, comment="Min range of 1 = acts like a direct attack unit. Can move + attack, can counter")
        self.max_range = UInt8(15, self)
        self.max_fuel = UInt8(16, self)
        self.is_direct = UInt8(17, self, comment="This doesn't do what we think it does, but these numbers hold true (1=direct, 2=indirect)")
        self.transport_pointer = Pointer(TransportMatrix, 20, self)
        self.unit_class = UInt8(24, self, comment="Not sure what this changes")
        self.movement_type = UInt8(25, self, comment="0=Infantry, 1=Mech, 2=tread, 3=tires, 4=air, 5=ship, 6=lander")
        self.deploy_from = UInt8(26, self, comment="Where to deploy from. 4=Base, 16=Airport, 32=port")
        self.ai_handling = UInt8(27, self)

        self.primary_weapon_damage = DamageMatrix(31, self)
        self.secondary_weapon_damage = DamageMatrix(57, self)

        self.repair_pointer = Pointer(UInt8, 84, self, comment="Untested")
        self.fuel_consumption = Pointer(UInt8, 88, self, comment="Untested")

    def __str__(self):
        return json.dumps({k: v.read() for k, v in self.members().items() if isinstance(v, Type)})


class TransportMatrix(Struct):
    """TransportMatrix specifies the transport properties of a unit."""

    TERRAIN_COUNT = 31

    def __init__(self, position, parent):
        super().__init__(position, parent)

        self.capacity = UInt8(0, self, comment="Cannot be more than 2")

        for i, name in enumerate(self.get_rom().unit_order()):
            setattr(self, name, Bool(i + 2, self))

        # Unload permissions by terrain ID, including ports (10) and shoals (19).
        for i in range(self.TERRAIN_COUNT):
            setattr(self, f"land_{i}", Bool(27 + i, self))


class DamageMatrix(Struct):
    """DamageMatrix indicates how much damage this unit does against other Units"""

    def __init__(self, position, parent):
        super().__init__(position, parent)
        for i, name in enumerate(list(self.get_rom().unit_order()) + ["dived_sub"]):
            setattr(self, name, UInt8(i, self))


class InfoScreen(Struct):
    """Text indices shown when viewing a unit."""

    def __init__(self, position, parent):
        super().__init__(position, parent)
        self.unit_info = TextIndex(0, self)


class AdvanceWarsTwo(Rom):
    # Info screens in the original game follow menu order and omit unused slots.
    INFO_ORDER = (
        "infantry", "mech", "recon", "tank", "mdtank", "neotank", "apc",
        "artillery", "rockets", "antiair", "missiles", "fighter", "bomber",
        "battlecopter", "tcopter", "battleship", "cruiser", "lander", "sub",
    )

    def __init__(self, rom_file):
        super().__init__(rom_file)

        self.units = Struct(0x5D5B18, self)
        for index, name in enumerate(self.unit_order()):
            setattr(self.units, name, Unit(index * 92, self.units))

        self.unit_info_screens = Struct(0x49E398, self)
        for index, name in enumerate(self.INFO_ORDER):
            setattr(self.unit_info_screens, name, InfoScreen(index * 32, self.unit_info_screens))

    def unit_order(self):
        return (
            "infantry", "mech", "mdtank", "empty1", "tank", "recon", "apc", "neotank",
            "empty2", "artillery", "rockets", "empty3", "empty4", "antiair", "missiles",
            "fighter", "bomber", "empty5", "battlecopter", "tcopter", "battleship",
            "cruiser", "lander", "sub",
        )


class AdvanceWarsTwoExtended(AdvanceWarsTwo):
    """AW2 Extended uses unit order for both tables."""

    INFO_ORDER = (
        "infantry", "mech", "mdtank", "antitank", "tank", "recon", "apc", "heavytank",
        "patrol", "artillery", "rockets", "striker", "destroyer", "antiair", "missiles",
        "fighter", "bomber", "battlecruiser", "battlecopter", "tcopter", "battleship",
        "cruiser", "lander", "sub",
    )

    def unit_order(self):
        return self.INFO_ORDER
