from dataclasses import dataclass
from typing import Any
from pathlib import Path
import os
import site
import logging

# Note: these are imports from pyusb
import usb.core
import usb.backend.libusb1

import platform
import sysconfig

logger = logging.getLogger(__name__)


@dataclass
class VortranDevice:
    """Specify all USB values needed to talk to a Vortran laser."""

    vendor_id: int
    product_id: int
    bus: int
    address: int
    is_manager: bool = False


def _find_libusb_in_site_packages() -> Path | None:
    """Find libusb library in site-packages directory.

    Returns the path to libusb library if found, None otherwise.
    """
    # Get all site-packages directories
    site_packages = site.getsitepackages()
    if hasattr(site, "getusersitepackages"):
        site_packages.append(site.getusersitepackages())

    # Platform-specific library paths within libusb package
    if platform.system() == "Windows":
        arch = platform.architecture()
        # newer versions of the package use other names for the folders
        if arch[0] == "32bit":
            folders = ["windows/x86", "_windows/x86"]
        elif arch[0] == "64bit" and sysconfig.get_platform() == "win-arm64":
            folders = ["windows/arm64"]
        elif arch[0] == "64bit":
            folders = ["windows/x86_64", "_windows/x64"]
        else:
            return None

        # Search in all site-packages directories
        for site_pkg in site_packages:
            if site_pkg:  # site_pkg could be None
                for folder in folders:
                    lib_path = (
                        Path(site_pkg) / "libusb/_platform" / folder / "libusb-1.0.dll"
                    )
                    if lib_path.exists():
                        return lib_path

    return None


def get_usb_backend() -> Any | None:
    """Get the appropriate USB backend for the current platform.

    Tries paths in this order:
    1. VORTRAN_LIBUSB_PATH environment variable
    2. libusb package in site-packages
    3. Default relative paths

    Returns the libusb backend for Windows, None for other platforms
    to use the default backend.
    """
    if platform.system() == "Windows":
        # 1. Check for custom path first
        custom_path = os.getenv("VORTRAN_LIBUSB_PATH")
        if custom_path:
            lib_path = Path(custom_path)
            if not lib_path.exists():
                raise FileNotFoundError(f"Custom libusb library not found: {lib_path}")
            return usb.backend.libusb1.get_backend(find_library=lambda x: str(lib_path))

        # 2. Try libusb package in site-packages
        site_lib_path = _find_libusb_in_site_packages()
        if site_lib_path:
            return usb.backend.libusb1.get_backend(
                find_library=lambda x: str(site_lib_path)
            )

        # 3. Default paths with validation
        # libusb DLLs from: https://sourceforge.net/projects/libusb/
        arch = platform.architecture()
        if arch[0] == "32bit":
            default_path = Path("USB/libusb/x86/libusb-1.0.dll")
        elif arch[0] == "64bit":
            default_path = Path("USB/libusb/x64/libusb-1.0.dll")
        else:
            raise Exception(
                "Invalid platform. System must be a 32bit or 64bit architecture."
            )

        if not default_path.exists():
            raise FileNotFoundError(
                f"libusb library not found. Tried:\n"
                f"- Environment variable: VORTRAN_LIBUSB_PATH\n"
                f"- Site-packages: libusb package\n"
                f"- Default path: {default_path}\n"
                f"Install libusb package or set VORTRAN_LIBUSB_PATH environment variable."
            )

        return usb.backend.libusb1.get_backend(find_library=lambda x: str(default_path))
    return None


def get_usb_ports() -> dict[str, VortranDevice]:
    """Find all usb lasers and laser managers."""

    # (vendor id, product id, is it a manager)
    known_devices = [
        (0x04D8, 0x003F, True),
        (0x201A, 0x1001, False),
    ]

    backend = get_usb_backend()

    found_vortran_devices = {}
    for vendor_id, product_id, is_manager in known_devices:
        for device in usb.core.find(
            find_all=True, backend=backend, idVendor=vendor_id, idProduct=product_id
        ):
            unique_name = f"usb_{vendor_id}_{product_id}_{device.bus}_{device.address}"
            found_vortran_devices[unique_name] = VortranDevice(
                vendor_id=vendor_id,
                product_id=product_id,
                bus=device.bus,
                address=device.address,
                is_manager=is_manager,
            )
    return found_vortran_devices
