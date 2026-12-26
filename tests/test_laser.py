"""Tests with a simulated laser that answers on the level of the USB transfers."""

import logging
from unittest.mock import patch

import pytest
import usb.core

import vortran_lbl
from vortran_lbl.laser import LaserStatus
from vortran_lbl.usb import VortranDevice

EXAMPLES = {
    # property: (query, answer, value)
    "control_mode": ("C", "0", False),
    "delay": ("DELAY", "1", ["1"]),
    "external_power_control": ("EPC", "0", ["0"]),
    "current": ("LC", "99.8", 99.8),
    "on_off": ("LE", "0", False),
    "power": ("LP", "49.9", 49.9),
    "pulse_power": ("PP", "20.0", 20.0),
    "pulsed_power": ("PUL", "1", 1.0),
    "base_plate_temperature": ("BPT", "35", 35.0),
    "computer_control": ("CC", "0", ["0"]),
    "fault_code": ("FC", "0", [LaserStatus.EMISSION_ACTIVE]),
    "fault_text": ("FD", "LASER EMISSION ACTIVE", ["LASER EMISSION ACTIVE"]),
    "firmware_protocol": ("FP", "1.01.01", ["1.01.01"]),
    "firmware_version": ("FV", "1.01.02", ["1.01.02"]),
    "interlock_status": ("IL", "1", ["1"]),
    "laser_hours": ("LH", "1423.2", 1423.2),
    "laser_id": (
        "LI",
        "VL1008025, 10010, 405nm, 100mW, C",
        ["VL1008025, 10010, 405nm, 100mW, C"],
    ),
    "laser_power_setting": ("LPS", "95", 95.0),
    "laser_wavelength": ("LW", "406", 406.0),
    "laser_max_power": ("MAXP", "110", 110.0),
    "optical_block_temperature": ("OBT", "25.0", ["25.0"]),
    "rated_power": ("RP", "100", 100.0),
}


class FakeLaser:
    """Has the methods of a pyusb device that the package uses."""

    def __init__(self):
        self.values = {query: answer for query, answer, _ in EXAMPLES.values()}
        self.commands = []
        self.packets = []
        self.fail = set()

    def _step(self, name):
        if name in self.fail:
            raise usb.core.USBError(f"{name} failed")

    def is_kernel_driver_active(self, interface):
        return False

    def reset(self):
        self._step("reset")

    def set_configuration(self):
        self._step("set_configuration")

    def ctrl_transfer(self, request_type, request, value, index, data):
        self._step("ctrl_transfer")
        assert len(data) == 64
        kind, text = data[0], bytes(data[1:])
        if kind == 0xA0:
            command = text.split(b"\r\n")[0].decode()
            self.commands.append(command)
            name = command.lstrip("?").split("=")[0]
            if "=" in command:
                self.values[name] = command.split("=")[1]
            value = self.values.get(name)
            self.answer = "" if value is None else f"\r\n{command[:1]}{name}={value}"
            if "?" in command and value is not None:
                self.answer = f"\r\n?{name}={value}"
        elif kind == 0xA1:
            self.packets.append(bytes([0x01, 0xFF]))
        elif kind == 0xA2 and self.answer:
            self.packets.append(
                b"\x02" + f"{self.answer}\r\n".encode().ljust(63, b"\xff")
            )

    def read(self, endpoint, size, timeout):
        self._step("read")
        if not self.packets:
            raise usb.core.USBTimeoutError("Operation timed out")
        return self.packets.pop(0)


@pytest.fixture
def fake():
    return FakeLaser()


@pytest.fixture
def make_laser(fake):
    """Function that creates a laser. The simulated one is used for all USB calls."""
    device = VortranDevice(vendor_id=0x201A, product_id=0x1001, bus=1, address=2)
    with (
        patch("vortran_lbl.laser.get_usb_ports", return_value={"laser": device}),
        patch("vortran_lbl.usb_connection.get_usb_backend", return_value=None),
        patch("vortran_lbl.usb_connection.usb.core.find", return_value=fake),
        patch("vortran_lbl.usb_connection.usb.util.claim_interface"),
    ):
        yield lambda: vortran_lbl.get_lasers()[0]


@pytest.fixture
def laser(make_laser):
    laser = make_laser()
    assert laser.open_connection() is True
    return laser


@pytest.mark.parametrize("name", EXAMPLES)
def test_read(laser, name):
    query, _, expected = EXAMPLES[name]
    value = getattr(laser, name)
    assert value == expected
    assert type(value) is type(expected)
    assert laser.connection.commands == [f"?{query}"]


@pytest.mark.parametrize("name, query", [("control_mode", "C"), ("on_off", "LE")])
def test_switches_can_be_true(laser, fake, name, query):
    fake.values[query] = "1"
    assert getattr(laser, name) is True


@pytest.mark.parametrize("name", EXAMPLES)
def test_no_answer(laser, fake, name):
    fake.values.clear()
    with patch("vortran_lbl.usb_connection.time.monotonic", side_effect=range(100)):
        assert getattr(laser, name) is None


@pytest.mark.parametrize(
    "code, expected",
    [
        (1, [LaserStatus.STANDBY]),
        (
            16 + 32 + 2048,
            [LaserStatus.INTERLOCK_OPEN, LaserStatus.TEC_OFF, LaserStatus.I2C_ERROR],
        ),
        (65536, [LaserStatus(65536)]),
    ],
)
def test_fault_code(laser, fake, code, expected):
    fake.values["FC"] = str(code)
    faults = laser.fault_code
    assert faults == expected
    assert sum(faults) == code


def test_commands(laser, fake):
    laser.power = 50
    laser.current = 7.25
    laser.pulse_power = 100
    laser.on()
    laser.off()
    laser.enable_power_control_mode()
    laser.enable_current_control_mode()
    assert fake.commands == [
        "LP=050.0",
        "LC=007.2",
        "PP=100.0",
        "LE=1",
        "LE=0",
        "C=0",
        "C=1",
    ]


def test_old_answer_is_not_used(laser, fake):
    """An answer to another query is still there: ask again."""
    with patch.object(
        laser, "send_usb", side_effect=["\r\n?LPS=95\r\n\xff", "\r\n?LP=49.9\r\n\xff"]
    ):
        assert laser.power == 49.9


@pytest.mark.parametrize("step", ["reset", "set_configuration"])
def test_connection_fails(make_laser, fake, step):
    fake.fail = {step}
    laser = make_laser()
    assert laser.open_connection() is False
    with pytest.raises(ConnectionError):
        laser.power
    fake.fail = set()
    assert laser.open_connection() is True


def test_laser_was_unplugged(make_laser):
    laser = make_laser()
    with patch("vortran_lbl.usb_connection.usb.core.find", return_value=None):
        assert laser.open_connection() is False


def test_unplugged_while_in_use(laser, fake, caplog):
    fake.fail = {"ctrl_transfer", "read"}
    assert laser.power is None
    assert "failed" in caplog.text


def test_timeouts_are_not_errors(laser, caplog):
    assert laser.power == 49.9
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_standard_logger(make_laser, caplog):
    laser = make_laser()
    laser.logger = logging.getLogger("my_program")
    with caplog.at_level(logging.INFO):
        assert laser.open_connection() is True
    assert "my_program" in [record.name for record in caplog.records]
    assert "Bus=1, Address=2" in caplog.text


def test_logger_with_log_attribute():
    class SdkLogger:
        log = logging.getLogger("sdk")

    device = VortranDevice(vendor_id=1, product_id=2, bus=1, address=2)
    laser = vortran_lbl.USB_ReadWrite(device, timeout=1, logger=SdkLogger())
    assert laser.logger is SdkLogger.log
    log = logging.getLogger("standard")
    laser = vortran_lbl.USB_ReadWrite(device, timeout=1, logger=log)
    assert laser.logger is log


def test_managers_are_not_lasers():
    manager = VortranDevice(1, 2, 1, 2, is_manager=True)
    with patch("vortran_lbl.laser.get_usb_ports", return_value={"manager": manager}):
        assert vortran_lbl.get_lasers() == []
