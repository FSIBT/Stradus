"""Tests for usb module."""

import pytest
from unittest.mock import patch, MagicMock
from pathlib import Path

from vortran_lbl.usb import (
    _find_libusb_in_site_packages,
    get_usb_backend,
    get_usb_ports,
)


class TestFindLibusbInSitePackages:
    """Tests for _find_libusb_in_site_packages function."""

    @patch("vortran_lbl.usb.platform.system")
    @patch("vortran_lbl.usb.site.getsitepackages")
    @patch("vortran_lbl.usb.site.getusersitepackages")
    @patch("vortran_lbl.usb.platform.architecture")
    def test_find_libusb_windows_64bit(
        self, mock_arch, mock_user_site, mock_site_packages, mock_platform
    ):
        """Test finding libusb on Windows 64-bit."""
        mock_platform.return_value = "Windows"
        mock_arch.return_value = ("64bit", "WindowsPE")
        mock_site_packages.return_value = ["/fake/site-packages"]
        mock_user_site.return_value = "/fake/user-site"

        with patch.object(Path, "exists") as mock_exists:
            mock_exists.return_value = True
            result = _find_libusb_in_site_packages()

            expected_path = Path(
                "/fake/site-packages/libusb/_platform/windows/x86_64/libusb-1.0.dll"
            )
            assert result == expected_path

    @patch("vortran_lbl.usb.platform.system")
    @patch("vortran_lbl.usb.site.getsitepackages")
    @patch("vortran_lbl.usb.platform.architecture")
    def test_find_libusb_windows_32bit(
        self, mock_arch, mock_site_packages, mock_platform
    ):
        """Test finding libusb on Windows 32-bit."""
        mock_platform.return_value = "Windows"
        mock_arch.return_value = ("32bit", "WindowsPE")
        mock_site_packages.return_value = ["/fake/site-packages"]

        with patch.object(Path, "exists") as mock_exists:
            mock_exists.return_value = True
            result = _find_libusb_in_site_packages()

            expected_path = Path(
                "/fake/site-packages/libusb/_platform/windows/x86/libusb-1.0.dll"
            )
            assert result == expected_path

    @patch("vortran_lbl.usb.platform.system")
    def test_find_libusb_non_windows(self, mock_platform):
        """Test finding libusb on non-Windows platform."""
        mock_platform.return_value = "Linux"
        result = _find_libusb_in_site_packages()
        assert result is None

    @patch("vortran_lbl.usb.platform.system")
    @patch("vortran_lbl.usb.site.getsitepackages")
    @patch("vortran_lbl.usb.platform.architecture")
    def test_find_libusb_not_found(self, mock_arch, mock_site_packages, mock_platform):
        """Test when libusb is not found in site-packages."""
        mock_platform.return_value = "Windows"
        mock_arch.return_value = ("64bit", "WindowsPE")
        mock_site_packages.return_value = ["/fake/site-packages"]

        with patch.object(Path, "exists") as mock_exists:
            mock_exists.return_value = False
            result = _find_libusb_in_site_packages()
            assert result is None

    @patch("vortran_lbl.usb.platform.system")
    @patch("vortran_lbl.usb.site.getsitepackages")
    @patch("vortran_lbl.usb.platform.architecture")
    def test_find_libusb_unsupported_architecture(
        self, mock_arch, mock_site_packages, mock_platform
    ):
        """Test with unsupported architecture."""
        mock_platform.return_value = "Windows"
        mock_arch.return_value = ("ARM", "WindowsPE")
        mock_site_packages.return_value = ["/fake/site-packages"]

        result = _find_libusb_in_site_packages()
        assert result is None


class TestGetUsbBackend:
    """Tests for get_usb_backend function."""

    @patch("vortran_lbl.usb.platform.system")
    def test_get_usb_backend_non_windows(self, mock_platform):
        """Test get_usb_backend on non-Windows platform."""
        mock_platform.return_value = "Linux"
        result = get_usb_backend()
        assert result is None

    @patch("vortran_lbl.usb.platform.system")
    @patch("vortran_lbl.usb.os.getenv")
    def test_get_usb_backend_custom_path_exists(self, mock_getenv, mock_platform):
        """Test get_usb_backend with valid custom path."""
        mock_platform.return_value = "Windows"
        mock_getenv.return_value = "/custom/path/libusb-1.0.dll"

        with patch.object(Path, "exists") as mock_exists:
            mock_exists.return_value = True
            with patch(
                "vortran_lbl.usb.usb.backend.libusb1.get_backend"
            ) as mock_backend:
                mock_backend.return_value = MagicMock()
                result = get_usb_backend()

                assert result is not None
                mock_backend.assert_called_once()

    @patch("vortran_lbl.usb.platform.system")
    @patch("vortran_lbl.usb.os.getenv")
    def test_get_usb_backend_custom_path_not_exists(self, mock_getenv, mock_platform):
        """Test get_usb_backend with invalid custom path."""
        mock_platform.return_value = "Windows"
        mock_getenv.return_value = "/invalid/path/libusb-1.0.dll"

        with patch.object(Path, "exists") as mock_exists:
            mock_exists.return_value = False
            with pytest.raises(FileNotFoundError) as exc_info:
                get_usb_backend()

            assert "Custom libusb library not found" in str(exc_info.value)

    @patch("vortran_lbl.usb.platform.system")
    @patch("vortran_lbl.usb.os.getenv")
    @patch("vortran_lbl.usb._find_libusb_in_site_packages")
    def test_get_usb_backend_site_packages_found(
        self, mock_find_site, mock_getenv, mock_platform
    ):
        """Test get_usb_backend finding libusb in site-packages."""
        mock_platform.return_value = "Windows"
        mock_getenv.return_value = None  # No custom path
        mock_find_site.return_value = Path("/site/packages/libusb-1.0.dll")

        with patch("vortran_lbl.usb.usb.backend.libusb1.get_backend") as mock_backend:
            mock_backend.return_value = MagicMock()
            result = get_usb_backend()

            assert result is not None
            mock_backend.assert_called_once()

    @patch("vortran_lbl.usb.platform.system")
    @patch("vortran_lbl.usb.os.getenv")
    @patch("vortran_lbl.usb._find_libusb_in_site_packages")
    @patch("vortran_lbl.usb.platform.architecture")
    def test_get_usb_backend_default_path_exists(
        self, mock_arch, mock_find_site, mock_getenv, mock_platform
    ):
        """Test get_usb_backend using default path."""
        mock_platform.return_value = "Windows"
        mock_getenv.return_value = None  # No custom path
        mock_find_site.return_value = None  # Not in site-packages
        mock_arch.return_value = ("64bit", "WindowsPE")

        with patch.object(Path, "exists") as mock_exists:
            mock_exists.return_value = True
            with patch(
                "vortran_lbl.usb.usb.backend.libusb1.get_backend"
            ) as mock_backend:
                mock_backend.return_value = MagicMock()
                result = get_usb_backend()

                assert result is not None
                mock_backend.assert_called_once()

    @patch("vortran_lbl.usb.platform.system")
    @patch("vortran_lbl.usb.os.getenv")
    @patch("vortran_lbl.usb._find_libusb_in_site_packages")
    @patch("vortran_lbl.usb.platform.architecture")
    def test_get_usb_backend_no_library_found(
        self, mock_arch, mock_find_site, mock_getenv, mock_platform
    ):
        """Test get_usb_backend when no library is found."""
        mock_platform.return_value = "Windows"
        mock_getenv.return_value = None  # No custom path
        mock_find_site.return_value = None  # Not in site-packages
        mock_arch.return_value = ("64bit", "WindowsPE")

        with patch.object(Path, "exists") as mock_exists:
            mock_exists.return_value = False
            with pytest.raises(FileNotFoundError) as exc_info:
                get_usb_backend()

            error_msg = str(exc_info.value)
            assert "libusb library not found" in error_msg
            assert "Environment variable: VORTRAN_LIBUSB_PATH" in error_msg
            assert "Site-packages: libusb package" in error_msg

    @patch("vortran_lbl.usb.platform.system")
    @patch("vortran_lbl.usb.os.getenv")
    @patch("vortran_lbl.usb._find_libusb_in_site_packages")
    @patch("vortran_lbl.usb.platform.architecture")
    def test_get_usb_backend_unsupported_architecture(
        self, mock_arch, mock_find_site, mock_getenv, mock_platform
    ):
        """Test get_usb_backend with unsupported architecture."""
        mock_platform.return_value = "Windows"
        mock_getenv.return_value = None  # No custom path
        mock_find_site.return_value = None  # Not in site-packages
        mock_arch.return_value = ("ARM", "WindowsPE")

        with pytest.raises(Exception) as exc_info:
            get_usb_backend()

        assert "Invalid platform" in str(exc_info.value)


@pytest.mark.parametrize(
    "bits, platform_name, folder",
    [
        ("32bit", "win32", "windows/x86"),
        ("32bit", "win32", "_windows/x86"),
        ("64bit", "win-amd64", "windows/x86_64"),
        ("64bit", "win-amd64", "_windows/x64"),
        ("64bit", "win-arm64", "windows/arm64"),
    ],
)
def test_folders_of_the_libusb_package(tmp_path, bits, platform_name, folder):
    """Older and newer versions of the package have different folders."""
    library = tmp_path / "libusb/_platform" / folder / "libusb-1.0.dll"
    library.parent.mkdir(parents=True)
    library.touch()
    with (
        patch("vortran_lbl.usb.platform.system", return_value="Windows"),
        patch("vortran_lbl.usb.platform.architecture", return_value=(bits, "")),
        patch("vortran_lbl.usb.sysconfig.get_platform", return_value=platform_name),
        patch("vortran_lbl.usb.site.getsitepackages", return_value=[str(tmp_path)]),
    ):
        assert _find_libusb_in_site_packages() == library


def test_get_usb_ports_uses_the_backend():
    backend = object()

    def find(find_all, backend, idVendor, idProduct):
        seen.append(backend)
        found = {0x04D8: [(1, 2)], 0x201A: [(0, 5), (3, 4)]}[idVendor]
        return iter([MagicMock(bus=bus, address=address) for bus, address in found])

    seen = []
    with (
        patch("vortran_lbl.usb.get_usb_backend", return_value=backend),
        patch("vortran_lbl.usb.usb.core.find", find),
    ):
        devices = get_usb_ports()

    assert seen == [backend, backend]
    assert [(d.bus, d.address, d.is_manager) for d in devices.values()] == [
        (1, 2, True),
        (0, 5, False),
        (3, 4, False),
    ]
    assert list(devices)[0] == "usb_1240_63_1_2"
