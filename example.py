"""Show the state of all Vortran lasers. This does not turn a laser on or off."""

import vortran_lbl as vortran

if __name__ == "__main__":
    lasers = vortran.get_lasers()
    if not lasers:
        print("No laser found")

    for number, laser in enumerate(lasers):
        print(f"Laser {number}: bus {laser.bus}, address {laser.address}")
        if not laser.open_connection():
            print("  could not connect")
            continue
        print("  identification:", laser.laser_id)
        print("  emission:", laser.on_off)
        print("  power (mW):", laser.power)
        print("  current (mA):", laser.current)
        print("  state and faults:", laser.fault_code)
