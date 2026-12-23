import struct
from abc import ABC, abstractmethod
from pathlib import Path

from colorama import Back, Style, init


class Rom:
    def __init__(self, rom_file):
        """Load a path or a copy of uploaded ROM bytes."""
        if isinstance(rom_file, bytes):
            self._source = None
            self.bites = bytearray(rom_file)
        else:
            self._source = Path(rom_file).resolve()
            self.bites = bytearray(self._source.read_bytes())

    def _check_range(self, position, length):
        if position < 0 or length < 0 or position + length > len(self.bites):
            raise ValueError(f"Invalid ROM range at {position:#x} with length {length}")

    def read_raw(self, position, length):
        return list(self.read(position, length))

    def read(self, position, length):
        self._check_range(position, length)
        return bytes(self.bites[position:position + length])

    def write(self, position, value):
        self._check_range(position, len(value))
        self.bites[position:position + len(value)] = value

    def export(self, output_path):
        output = Path(output_path)
        if self._source is not None and output.exists() and output.samefile(self._source):
            raise ValueError("Choose a different output file to preserve the original ROM")
        output.write_bytes(self.bites)


class Data(ABC):
    """
    Data represents a chunk of memory within the ROM.
    """

    def __init__(self, position, parent, comment=""):
        if not isinstance(parent, (Rom, Data)):
            raise TypeError("Parent must be a Rom or Data instance")
        self._position = position
        self._parent = parent
        self.comment = comment

    @abstractmethod
    def get_size(self):
        raise NotImplementedError()

    def get_position(self):
        if isinstance(self._parent, Data):
            return self._parent.get_position() + self._position
        return self._position

    def get_rom(self):
        if isinstance(self._parent, Data):
            return self._parent.get_rom()
        return self._parent

    def fill(self, byte):
        """Fill the entire struct with the same byte"""
        if len(byte) != 1:
            raise ValueError("fill requires a single byte")
        self.get_rom().write(self.get_position(), byte * self.get_size())


class Type(Data):
    """
    A Type is a specific data type that is readable and writeable
    """

    def __init__(self, position, parent, endian='<', comment=""):
        super().__init__(position, parent, comment)
        self.endian = endian

    def __str__(self):
        return str(self.read())

    @abstractmethod
    def read(self):
        raise NotImplementedError()

    @abstractmethod
    def write(self, value):
        raise NotImplementedError()


class PackedType(Type, ABC):

    @abstractmethod
    def format_string_char(self):
        raise NotImplementedError()

    def format_string(self):
        return "{}{}".format(self.endian, self.format_string_char())

    def read(self):
        data = self.get_rom().read(self.get_position(), self.get_size())
        return struct.unpack(self.format_string(), data)[0]

    def write(self, value):
        value = struct.pack(self.format_string(), value)
        self.get_rom().write(self.get_position(), value)


class UInt8(PackedType):
    def get_size(self):
        return 1

    def format_string_char(self):
        return "B"


class Bool(PackedType):
    def get_size(self):
        return 1

    def format_string_char(self):
        return "?"


class UInt16(PackedType):
    
    def get_size(self):
        return 2
    
    def format_string_char(self):
        return "H"


class UInt32(PackedType):

    def get_size(self):
        return 4

    def format_string_char(self):
        return "I"


class Char(UInt8):

    def read(self):
        return chr(super().read())

    def write(self, value):
        super().write(ord(value))


class Pointer(PackedType):
    """Read and write ROM file offsets, converting GBA addresses on disk."""

    GBA_POINTER_OFFSET = 0x8000000
    NULL_PTR = 0 - GBA_POINTER_OFFSET

    def __init__(self, type, position, parent, endian="<", comment=""):
        super().__init__(position, parent, endian, comment)
        self.type = type

    def get_size(self):
        return 4

    def format_string_char(self):
        return "I"

    def read(self):
        return super().read() - self.GBA_POINTER_OFFSET

    def write(self, value):
        if value != self.NULL_PTR and not 0 <= value < len(self.get_rom().bites):
            raise ValueError(f"Expected a ROM file offset, got {value:#x}")
        super().write(value + self.GBA_POINTER_OFFSET)

    def dereference(self):
        offset = self.read()
        if offset == self.NULL_PTR:
            raise ValueError("Cannot dereference a null pointer")
        return self.type(offset, self.get_rom())

    def __str__(self):
        if self.read() == self.NULL_PTR:
            return "Pointer -> NULL"
        return "Pointer {} -> {}".format(hex(self.read()), str(self.dereference()))


class FixedLengthString(Type):

    def __init__(self, length, position, parent, endian="<", comment=""):
        super().__init__(position, parent, endian=endian, comment=comment)
        self.length = length

    def get_size(self):
        return self.length

    def read(self):
        data = self.get_rom().read(self.get_position(), self.length)
        return data.partition(b'\x00')[0].decode('latin-1')

    def write(self, value):
        data = value.encode('latin-1') + b'\x00'
        if len(data) > self.length:
            raise ValueError("String and terminator do not fit in this field")
        self.get_rom().write(self.get_position(), data)

    @staticmethod
    def of_size(size):
        """Factory function to create a string of a certain size
        returns a callable"""
        def create_string_function(*args, **kwargs):
            return FixedLengthString(size, *args, **kwargs)

        return create_string_function


class DynamicString(FixedLengthString):
    """Use the original null terminator as the limit for in-place edits."""

    def __init__(self, position, parent, endian="<", comment=""):
        super().__init__(0, position, parent, endian, comment)
        start = self.get_position()
        data = self.get_rom().bites
        if not 0 <= start < len(data):
            raise ValueError(f"Invalid string offset {start:#x}")
        end = data.find(b'\x00', start)
        if end == -1:
            raise ValueError(f"Unterminated string at {start:#x}")
        self.length = end - start + 1


class ArrayIndex(UInt16):
    """Index into a fixed-size array at a known ROM offset."""
    def __init__(self,
                 position,
                 parent,
                 pointer_type,
                 array_start,
                 endian="<",
                 comment="",
                 index_offset=0 # This is used when I have no idea where the start of the array is
                 ):
        self.pointer_type = pointer_type
        self.array_start = array_start
        self.index_offset = index_offset
        super().__init__(position, parent, endian, comment)

    def dereference(self):
        offset = super().read()
        value = self.pointer_type(0, self.get_rom())
        value._position = self.array_start + (offset+self.index_offset) * value.get_size()
        return value

    def __str__(self):
        return "ArrayIndex [{}] -> {}".format(self.read(), str(self.dereference()))


class Struct(Data):
    """A collection of fields whose offsets are relative to the struct."""

    # Used for colorizing display when printing hex values
    COLOR_PALETTE = [Back.RED, Back.YELLOW, Back.GREEN, Back.BLUE, Back.WHITE, Back.CYAN, Back.MAGENTA]

    def get_size(self):
        ends = (field._position + field.get_size() for field in self.members().values())
        return max(ends, default=0)

    def members(self):
        return {k: v for k, v in vars(self).items() if k != '_parent' and isinstance(v, Data)}


    def display(self, show_members=True, show_hex=True):
        init() # colorama init
        members = sorted([(v, k) for k,v in self.members().items()], key=lambda x: x[0]._position)
        if show_hex:
            print("Raw Bytes:")
            bites = self.get_rom().read(self.get_position(), self.get_size())
            mi = 0

            color = ""
            for i, b in enumerate(bites):
                if mi < len(members) and i == members[mi][0]._position:
                    # If we are at the start of a new member, start printing color
                    color = self.COLOR_PALETTE[mi % len(self.COLOR_PALETTE)]
                    print(color, end='')

                end = '' # The characters to print after printing each byte
                if (i + 1) % 16 == 0:
                    # At the end of a line, end the color, print a new line, then restart the color
                    end = "{}\n{}".format(Style.RESET_ALL, color)

                elif (i+ 1) % 2 == 0:
                    # At the end of a hex pair, print a space
                    end = ' '
                if mi < len(members):
                    # if we are at the end of a member, revert color
                    if i == members[mi][0]._position + members[mi][0].get_size() - 1:
                        end = Style.RESET_ALL + end
                        mi += 1

                print(hex(b)[2:].zfill(2), end=end)

            print(Style.RESET_ALL)

        if show_members:
            print("Members:")

            for i, m in enumerate(members):
                m, name = m
                c = self.COLOR_PALETTE[i % len(self.COLOR_PALETTE)]
                print("{}  {} {}: {} {}".format(c, Style.RESET_ALL ,name, str(m), "({})".format(m.comment) if m.comment else ""))

    def __str__(self):
        return "{} (size: {})".format(self.__class__, self.get_size())

