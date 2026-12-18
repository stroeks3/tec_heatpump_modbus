"""The panel code of a register is exposed as an attribute on its number entity."""
from __future__ import annotations

from unittest.mock import MagicMock

from custom_components.tec_heatpump_modbus.const import NUMBERS
from custom_components.tec_heatpump_modbus.number import TECHeatPumpNumber


def _attrs(config: dict) -> dict:
    entity = object.__new__(TECHeatPumpNumber)
    entity._number_config = config
    entity.coordinator = MagicMock(device_id=9)
    return entity.extra_state_attributes


def _config(uid: str) -> dict:
    return next(n for n in NUMBERS if n["unique_id"] == uid)


def test_the_panel_code_is_upper_case() -> None:
    assert _attrs(_config("st02"))["register"] == "ST02"
    assert _attrs(_config("ev06"))["register"] == "EV06"
    assert _attrs(_config("cm16"))["register"] == "CM16"


def test_a_register_without_a_panel_code_has_no_attribute() -> None:
    assert "register" not in _attrs(_config("room_temperature_setting"))


def test_every_other_number_gets_a_code() -> None:
    for n in NUMBERS:
        if n["unique_id"] == "room_temperature_setting":
            continue
        assert _attrs(n)["register"] == n["unique_id"].upper()


def test_the_existing_attributes_stay() -> None:
    attrs = _attrs(_config("st02"))
    assert {"address", "device_id", "data_type", "function"} <= attrs.keys()
