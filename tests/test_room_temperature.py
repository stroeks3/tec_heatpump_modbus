"""Room Temperature reads 0 without a wired probe; that is not a measurement."""
from __future__ import annotations

from unittest.mock import MagicMock

from custom_components.tec_heatpump_modbus.const import SENSORS
from custom_components.tec_heatpump_modbus.sensor import TECHeatPumpSensor

ROOM = next(c for c in SENSORS if c["unique_id"] == "room_temperature")
INLET = next(c for c in SENSORS if c["unique_id"] == "b1")


def _coordinator(**data):
    coordinator = MagicMock()
    coordinator.entry.entry_id = "test_entry"
    coordinator.device_id = 9
    coordinator.device_info = {}
    coordinator.data = data
    return coordinator


def test_room_temperature_without_probe_is_unknown() -> None:
    """GitHub issue #29: no probe wired, register 0, sensor showed 0.0 C."""
    sensor = TECHeatPumpSensor(_coordinator(room_temperature=0.0), ROOM)
    assert sensor.native_value is None


def test_room_temperature_with_probe_reports_normally() -> None:
    sensor = TECHeatPumpSensor(_coordinator(room_temperature=21.4), ROOM)
    assert sensor.native_value == 21.4


def test_room_temperature_failed_poll_stays_unknown() -> None:
    sensor = TECHeatPumpSensor(_coordinator(room_temperature=None), ROOM)
    assert sensor.native_value is None


def test_zero_as_unknown_only_on_room_temperature() -> None:
    """A real 0.0 on other temperatures (frost, a cold inlet) must stay a value."""
    flagged = [s["unique_id"] for s in SENSORS if s.get("zero_as_unknown")]
    assert flagged == ["room_temperature"]
    sensor = TECHeatPumpSensor(_coordinator(b1=0.0), INLET)
    assert sensor.native_value == 0.0
