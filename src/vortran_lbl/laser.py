from enum import IntFlag
from collections.abc import Sequence
import logging

from .usb_connection import USB_ReadWrite
from .usb import get_usb_ports
from .parser import parse_output, verify_result

logger = logging.getLogger(__name__)


class LaserStatus(IntFlag):
    """State and fault codes of the laser, see "?FC" in the manual."""

    EMISSION_ACTIVE = 0
    STANDBY = 1
    WARMUP = 2
    OUT_OF_RANGE = 4
    INVALID_COMMAND = 8
    INTERLOCK_OPEN = 16
    TEC_OFF = 32
    DIODE_OVER_CURRENT = 64
    DIODE_TEMPERATURE_FAULT = 128
    BASE_PLATE_TEMPERATURE_FAULT = 256
    BUFFER_OVERFLOW = 512
    EEPROM_ERROR = 1024
    I2C_ERROR = 2048
    COMMAND_TIME_OUT = 4096
    WATCH_DOG_ERROR = 8192
    FATAL_ERROR = 16384
    DIODE_END_OF_LIFE = 32768


class Laser(USB_ReadWrite):
    """Class representing laser connections. Its properties are
    wrappers around different commands. To see the possible values of
    each function result, please consult the manual.

    A property is None if the laser did not answer.

    """

    def _get_text(self, query: str) -> str | None:
        """Returns the first value of the answer to a query."""
        values = parse_output(self.send_query(query))
        return values[0] if values else None

    def _get_float(self, query: str) -> float | None:
        value = self._get_text(query)
        return None if value is None else float(value)

    def _get_bool(self, query: str) -> bool | None:
        value = self._get_float(query)
        return None if value is None else bool(value)

    def enable_power_control_mode(self) -> None:
        self.send_usb("C=0")

    def enable_current_control_mode(self) -> None:
        self.send_usb("C=1")

    @property
    def control_mode(self) -> bool | None:
        return self._get_bool("?C")

    def enable_delay(self) -> None:
        self.send_usb("DELAY=1")

    def disable_delay(self) -> None:
        self.send_usb("DELAY=0")

    @property
    def delay(self) -> list[str] | None:
        return parse_output(self.send_query("?DELAY"))

    def enable_external_power_control(self) -> None:
        self.send_usb("EPC=1")

    def disable_external_power_control(self) -> None:
        self.send_usb("EPC=0")

    @property
    def external_power_control(self) -> list[str] | None:
        return parse_output(self.send_query("?EPC"))

    @property
    def current(self) -> float | None:
        return self._get_float("?LC")

    @current.setter
    def current(self, value: float) -> None:
        self.send_usb(f"LC={value:05.1f}")

    def on(self) -> None:
        self.send_usb("LE=1")

    def off(self) -> None:
        self.send_usb("LE=0")

    @property
    def on_off(self) -> bool | None:
        return self._get_bool("?LE")

    @property
    def power(self) -> float | None:
        return self._get_float("?LP")

    @power.setter
    def power(self, value: float) -> None:
        self.send_usb(f"LP={value:05.1f}")

    @property
    def pulse_power(self) -> float | None:
        return self._get_float("?PP")

    @pulse_power.setter
    def pulse_power(self, value: float) -> None:
        self.send_usb(f"PP={value:05.1f}")

    def disable_pulsed_power(self) -> None:
        self.send_usb("PUL=0")

    def enable_pulsed_power(self) -> None:
        self.send_usb("PUL=1")

    @property
    def pulsed_power(self) -> float | None:
        return self._get_float("?PUL")

    @property
    def base_plate_temperature(self) -> float | None:
        return self._get_float("?BPT")

    @property
    def computer_control(self) -> list[str] | None:
        return parse_output(self.send_query("?CC"))

    @property
    def fault_code(self) -> list[LaserStatus] | None:
        """All active states and faults. Reading them clears faults that are over."""
        value = self._get_text("?FC")
        if value is None:
            return None
        code = int(value)
        # iterating over the value itself needs Python 3.11
        active = [status for status in LaserStatus if status and status & code]
        return active or [LaserStatus(code)]

    @property
    def fault_text(self) -> list[str] | None:
        return parse_output(self.send_query("?FD"))

    @property
    def firmware_protocol(self) -> list[str] | None:
        return parse_output(self.send_query("?FP"))

    @property
    def firmware_version(self) -> list[str] | None:
        return parse_output(self.send_query("?FV"))

    @property
    def interlock_status(self) -> list[str] | None:
        return parse_output(self.send_query("?IL"))

    @property
    def laser_hours(self) -> float | None:
        return self._get_float("?LH")

    @property
    def laser_id(self) -> list[str] | None:
        return parse_output(self.send_query("?LI"))

    @property
    def laser_power_setting(self) -> float | None:
        return self._get_float("?LPS")

    @property
    def laser_status(self) -> list[str] | None:
        return parse_output(
            self.send_query("?LS", alt_list=["?C", "?LPS", "?LCS", "?EPC", "?DELAY"])
        )

    @property
    def laser_wavelength(self) -> float | None:
        return self._get_float("?LW")

    @property
    def laser_max_power(self) -> float | None:
        return self._get_float("?MAXP")

    @property
    def optical_block_temperature(self) -> list[str] | None:
        return parse_output(self.send_query("?OBT"))

    @property
    def rated_power(self) -> float | None:
        return self._get_float("?RP")

    def send_query(self, command: str, alt_list: Sequence[str] = ()) -> str | None:
        """Sends a query command to the laser and returns the
        result. If the result is None or empty, it tries again before
        returning None.

        """
        result = self.send_usb(command)
        if not alt_list:
            verify_list = [command]
        else:
            verify_list = alt_list

        if (result is not None) and verify_result(result, verify_list):
            data = result
        else:  # if result is None or not verified, ask again
            logger.debug("Query failed, trying second attempt for command: %s", command)
            second_try = self.send_usb(command)
            if (second_try is not None) and verify_result(second_try, verify_list):
                data = second_try
            else:
                data = None

        return data


def get_lasers() -> list[Laser]:
    """Returns a list containing possible connections to
    lasers. First laser is index 0 of the return value.

    """
    lasers = []
    for name, device in get_usb_ports().items():
        if device.is_manager:
            continue
        logger.info("Found laser device: %s", name)
        lasers.append(Laser(device, timeout=500, retries=0))
    return lasers
