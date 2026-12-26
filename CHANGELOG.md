# Changelog
All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.1] 2026-12-25

These changes were tested with a simulated laser and not with a real one.

### Fixed
- `current` always raised an error
- `control_mode` and `on_off` were always `True`
- `fault_code` was always `None`. It is now a list with all active states and faults,
  including the two that were missing: `I2C_ERROR` and `COMMAND_TIME_OUT`
- `open_connection()` returned `True` if the laser was found but could not be used
- `open_connection()` failed with a standard Python logger as `logger`
- Windows: the USB library of recent versions of the `libusb` package was not found, and
  the search for lasers did not use the library that was found
- An answer to another query with a longer name, for example to `?LPS` instead of `?LP`,
  is not used anymore
- An incomplete answer does not raise an `IndexError` anymore
- Properties are `None`, and not an empty list, if an answer has no value
- `example.py` did not run. It now only reads values and does not turn the laser on

### Changed
- Reading or writing without a connection raises a `ConnectionError` with an explanation
- A normal timeout while waiting for data is logged as DEBUG and not as an error
- The log messages are not configured by this package anymore: it added a handler to a
  logger called "console_logger" for each laser

### Removed
- `vortran_lbl.usb.parse_bus_and_address()`, which was only used internally

## [1.0.0] 2026-02-06

### Added
- first release on PyPI
