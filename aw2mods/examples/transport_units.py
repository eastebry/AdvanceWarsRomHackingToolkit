import aw2mods

from argparse import ArgumentParser


def main(in_rom, out_rom):
    # This example shows how to modify the transport properties of a Unit
    #
    # Units have a `transport_pointer` property, which is pointer to a TransportMatrix struct
    # TransportMatrix struct define how many units can be carried, which can be carried, and where
    # they can be unloaded.
    # Landers, T copters, APCs and cruisers each have a TransportMatrix.
    #
    # Let's start by loading the ROM:

    game = aw2mods.AdvanceWarsTwo(in_rom)

    # Now, let's make it so that APCs can carry two units, instead of 1
    #
    # Two is actually the max capacity. Any more, and the units will disappear.
    #
    # We access the TransportMatrix struct by dereferencing the unit's `transport_pointer`

    apc = game.units.apc.transport_pointer.dereference()
    apc.capacity.write(2)

    # Now, let's make a unit that previously couldn't carry units into a transport unit.
    #
    # Let's make Bombers work just like tcopters, by setting both of their `transport_pointers` to
    # the same TransportMatrix.

    game.units.bomber.transport_pointer.write(game.units.tcopter.transport_pointer.read())

    # Now, let's do something weird. Let's make it so that tcopters can carry subs.
    #
    # To do this, we change the `sub` property of tcopters TransportMatrix to `True`
    #
    # This will not change _where_ tcopters can load and unload. They will still only be able to
    # load subs over land or buildings, meaning that subs can only be loaded into a tcopter that is
    # on top of a port

    game.units.tcopter.transport_pointer.dereference().sub.write(True)

    # Now, let's make an MdTank carry smaller tanks. We'll call this new tank "MamaTank"
    #
    # Put a new matrix in unused space near the end of the original US ROM.
    location = 0x7FFF00
    matrix = aw2mods.TransportMatrix(location, game)
    if game.read(location, matrix.get_size()) != b'\xff' * matrix.get_size():
        raise ValueError("The space for the new transport matrix is already in use")

    matrix.fill(b'\x00')
    matrix.capacity.write(2)
    matrix.tank.write(True)

    # Copy the APC's unload permissions without changing which units we carry.
    for i in range(matrix.TERRAIN_COUNT):
        field = f"land_{i}"
        getattr(matrix, field).write(getattr(apc, field).read())

    # Lastly, let's set the MdTank's transport pointer to point to our new TransportMatrix!
    game.units.mdtank.transport_pointer.write(location)

    # Finally, let's save the game
    game.export(out_rom)

if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('input_rom', help='Original rom to modify')
    parser.add_argument('output_rom', help='Name of newly created rom')

    args = parser.parse_args()
    main(args.input_rom, args.output_rom)
