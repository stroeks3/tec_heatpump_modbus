"""Tests for the Last DHW Run summary."""
from __future__ import annotations

from unittest.mock import MagicMock

from custom_components.tec_heatpump_modbus import (
    DHW_RUN_MIN_SECONDS,
    TECHeatPumpCoordinator,
)
from custom_components.tec_heatpump_modbus.const import SENSORS

DHW, DEFROST, HEATING = 9, 4, 1
RUN_KEYS = {s["unique_id"] for s in SENSORS if s["unique_id"].startswith("dhw_run_")}


def _coordinator(limit=33.0):
    c = MagicMock(spec=TECHeatPumpCoordinator)
    c._dhw_run = None
    c._last_dhw_run = {}
    c._store = MagicMock()
    c._storage_payload = lambda: {}
    c.option = lambda key, default: limit if key == "dhw_pressure_limit" else default
    return c


def _sample(state, tank=40.0, hp=30.0, t3=80.0, freq=55, thermal=6.0, elec=2.0):
    return {"operational_state": state, "b4": tank, "b7": hp, "t3": t3,
            "compressor": freq, "thermal_power": thermal, "compressor_power": elec}


def _run(c, samples, dt=30.0):
    data = {}
    for s in samples:
        data = dict(s)
        TECHeatPumpCoordinator._track_dhw_run(c, data, dt)
    return data


def test_every_summary_key_has_a_sensor() -> None:
    c = _coordinator()
    data = _run(c, [_sample(DHW)] * 20 + [_sample(HEATING)])
    assert {k for k in data if k.startswith("dhw_run_")} == RUN_KEYS


def test_defrost_is_a_pause_not_the_end() -> None:
    c = _coordinator()
    samples = [_sample(DHW, tank=40.0)] * 10
    samples += [_sample(DEFROST, hp=12.0, t3=50.0, thermal=-3.0, elec=1.0)] * 6
    samples += [_sample(DHW, tank=48.0, hp=35.6, t3=101.1)] * 10
    samples += [_sample(HEATING, tank=48.5)]
    data = _run(c, samples)
    # 26 polls of 30 s in the run, defrost included in the duration
    assert data["dhw_run_duration"] == 13.0
    # energy only from the 20 DHW polls: 20 x 30 s x 2 kW = 1200 kJ
    assert data["dhw_run_energy"] == round(1200 / 3600, 2)
    assert data["dhw_run_heat"] == round(3600 / 3600, 2)
    assert data["dhw_run_cop"] == 3.0
    assert data["dhw_run_tank_start"] == 40.0
    assert data["dhw_run_tank_end"] == 48.5
    assert data["dhw_run_peak_high_pressure"] == 35.6
    assert data["dhw_run_peak_discharge"] == 101.1
    assert data["dhw_run_above_pressure_limit"] == 5.0
    assert data["dhw_run_end"] is not None


def test_pressure_limit_is_an_option() -> None:
    c = _coordinator(limit=36.0)
    data = _run(c, [_sample(DHW, hp=35.6)] * 20 + [_sample(HEATING)])
    assert data["dhw_run_above_pressure_limit"] == 0.0


def test_short_run_is_not_published() -> None:
    c = _coordinator()
    n = int(DHW_RUN_MIN_SECONDS // 30) - 1
    data = _run(c, [_sample(DHW)] * n + [_sample(HEATING)])
    assert not any(k.startswith("dhw_run_") for k in data)
    assert c._dhw_run is None


def test_unreadable_state_does_not_end_the_run() -> None:
    c = _coordinator()
    samples = [_sample(DHW)] * 10 + [_sample(None)] + [_sample(DHW)] * 10
    _run(c, samples)
    assert c._dhw_run is not None


def test_defrost_without_a_run_starts_nothing() -> None:
    c = _coordinator()
    _run(c, [_sample(DEFROST)] * 10)
    assert c._dhw_run is None


def test_a_run_is_restored_after_a_quick_restart() -> None:
    from homeassistant.util import dt as dt_util
    stored = {"seconds": 600.0, "saved_at": dt_util.utcnow().isoformat()}
    assert TECHeatPumpCoordinator._restore_cycle(stored) == {"seconds": 600.0}
