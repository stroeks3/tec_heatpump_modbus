"""Tests for the 2026.12 diagnostics: EVI valve, restricted flow, stuck EEV, defrost interval."""
from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from custom_components.tec_heatpump_modbus import TECHeatPumpCoordinator
from custom_components.tec_heatpump_modbus.binary_sensor import TECHeatPumpBinarySensor
from custom_components.tec_heatpump_modbus.const import (
    BINARY_SENSORS,
    EEV_STUCK_SECONDS,
    RESTRICTED_FLOW_WINDOW_S,
    SENSORS,
    STATE_DEFROST,
    STATE_DHW,
)

HEATING = 1
MONO = "custom_components.tec_heatpump_modbus.time.monotonic"
UTC = "custom_components.tec_heatpump_modbus.dt_util.utcnow"


def _coordinator():
    c = MagicMock(spec=TECHeatPumpCoordinator)
    c._flow_episodes = deque()
    c._in_flow_episode = False
    c._flow_restricted = False
    c._eev_value = None
    c._eev_moved_at = None
    c._eev_stuck = False
    c._cycle = None
    c._last_cycle = {}
    c._daily = {"day": None, "defrosts": 0, "defrosts_yesterday": None,
                "defrost_interval_s": 0.0, "defrost_interval_n": 0}
    c._defrost = None
    c._last_defrost = {}
    c._was_defrosting = None
    c._last_defrost_start = None
    c._last_defrost_interval = None
    c._note_defrost_start = lambda: TECHeatPumpCoordinator._note_defrost_start(c)
    c._store = MagicMock()
    c._storage_payload = lambda: {}
    return c


# --- EVI valve -------------------------------------------------------------

def test_ir27_is_the_evi_valve_and_keeps_its_unique_id() -> None:
    """Renamed, but the unique_id stays so recorded history stays attached."""
    entity = next(s for s in SENSORS if s["unique_id"] == "unit_counter_ir27")
    assert entity["name"] == "EVI Valve Position"
    assert entity["unit"] == "steps"
    assert entity.get("enabled_default", True) is True


def _cycle_sample(freq, evi, sh=4.0, stuck=False):
    return {"compressor": freq, "suction_superheat": sh, "b4": 45.0, "t3": 80.0,
            "b7": 30.0, "thermal_power": 3.0, "compressor_power": 1.0,
            "unit_counter_ir27": evi, "eev_stuck": stuck}


def _run_cycle(c, samples, dt=30.0):
    data = {}
    for s in samples:
        data = dict(s)
        TECHeatPumpCoordinator._track_cycle(c, data, dt)
    return data


def test_cycle_counts_evi_openings_and_peak() -> None:
    c = _coordinator()
    evi = [0] * 5 + [20, 56, 30, 0, 0] + [0] * 5 + [40, 73, 0] + [0] * 5
    data = _run_cycle(c, [_cycle_sample(55, v) for v in evi] + [_cycle_sample(0, 0)])
    assert data["cycle_peak_evi"] == 73
    assert data["cycle_evi_openings"] == 2


def test_armed_flicker_is_not_an_opening() -> None:
    """2026-12-01 09:32-10:00: 1-3 step flicker between bursts counted as openings."""
    c = _coordinator()
    evi = [0, 58, 20, 0, 1, 0, 2, 1, 0, 1, 2, 52, 30, 0, 1, 2, 1, 57, 3, 0, 1, 3, 8, 12, 6, 9, 0]
    data = _run_cycle(c, [_cycle_sample(55, v) for v in evi] + [_cycle_sample(0, 0)])
    assert data["cycle_evi_openings"] == 4
    assert data["cycle_peak_evi"] == 58


def test_a_valve_open_at_the_cycle_start_is_not_an_opening() -> None:
    c = _coordinator()
    evi = [30, 20, 0] + [0] * 10
    data = _run_cycle(c, [_cycle_sample(55, v) for v in evi] + [_cycle_sample(0, 0)])
    assert data["cycle_evi_openings"] == 0
    assert data["cycle_peak_evi"] == 30


def test_cycle_sums_eev_stuck_time() -> None:
    c = _coordinator()
    samples = [_cycle_sample(55, 0)] * 4 + [_cycle_sample(30, 0, sh=0.4, stuck=True)] * 20
    data = _run_cycle(c, samples + [_cycle_sample(0, 0)])
    assert data["cycle_eev_stuck_minutes"] == 10.0


# --- Restricted flow -------------------------------------------------------

def _flow(c, polls, start=1000.0, step=30.0):
    data = {}
    for i, (state, freq, pwm, flow) in enumerate(polls):
        data = {"operational_state": state, "compressor": freq, "y3": pwm, "flow": flow}
        with patch(MONO, return_value=start + i * step):
            TECHeatPumpCoordinator._track_flow(c, data)
    return data


def _restricted_on(data) -> bool:
    entity = TECHeatPumpBinarySensor.__new__(TECHeatPumpBinarySensor)
    entity.coordinator = MagicMock(data=data)
    entity.entity_description = MagicMock(key="restricted_flow")
    entity._calculated = True
    return entity._raw_state()


# The 29-11 06:09-06:21 pattern at 30 s resolution (scale 0.1 artefacts included).
EVENT_29_11 = [
    (HEATING, 68, 87.0, 0.8), (HEATING, 65, 85.0, 1.1), (HEATING, 62, 80.0, 1.0),
    (HEATING, 30, 72.0, 0.9), (HEATING, 30, 64.0, 0.8), (HEATING, 30, 80.0, 0.8000000000000002),
    (HEATING, 30, 68.0, 0.9), (HEATING, 30, 74.0, 0.8), (HEATING, 30, 85.0, 1.0),
    (HEATING, 30, 74.0, 1.0), (HEATING, 30, 64.0, 0.8), (HEATING, 30, 84.0, 0.7000000000000001),
]


def test_the_29_11_event_turns_restricted_flow_on() -> None:
    c = _coordinator()
    data = _flow(c, EVENT_29_11)
    assert data["restricted_flow_episodes"] == 3
    assert _restricted_on(data) is True


def test_defrost_and_dhw_and_open_circuits_do_not_count() -> None:
    c = _coordinator()
    polls = [
        (STATE_DEFROST, 40, 90.0, 0.8), (HEATING, 75, 64.0, 0.8),
        (STATE_DEFROST, 40, 90.0, 0.8), (HEATING, 75, 82.0, 1.1),
        (STATE_DHW, 55, 90.0, 0.8), (HEATING, 75, 64.0, 0.8),
        (HEATING, 0, 90.0, 0.0), (HEATING, 75, 90.0, 1.2),
    ]
    data = _flow(c, polls)
    assert data["restricted_flow_episodes"] == 0
    assert _restricted_on(data) is False


def test_one_long_episode_counts_once() -> None:
    c = _coordinator()
    data = _flow(c, [(HEATING, 75, 90.0, 0.7)] * 10)
    assert data["restricted_flow_episodes"] == 1


def test_episodes_age_out_of_the_window() -> None:
    c = _coordinator()
    _flow(c, EVENT_29_11)
    data = _flow(c, [(HEATING, 75, 64.0, 0.8)], start=1000.0 + RESTRICTED_FLOW_WINDOW_S + 400)
    assert data["restricted_flow_episodes"] == 0


def test_restricted_flow_holds_until_the_window_is_empty() -> None:
    """Hysteresis: one episode ageing out must not switch it off mid-event."""
    c = _coordinator()
    _flow(c, EVENT_29_11)
    # 5 min later: the first episode (t=1000) has aged out, two remain.
    data = _flow(c, [(HEATING, 30, 64.0, 0.8)], start=1000.0 + RESTRICTED_FLOW_WINDOW_S + 10)
    assert data["restricted_flow_episodes"] == 2
    assert data["restricted_flow"] is True
    data = _flow(c, [(HEATING, 30, 64.0, 0.8)], start=1000.0 + 330 + RESTRICTED_FLOW_WINDOW_S + 10)
    assert data["restricted_flow_episodes"] == 0
    assert data["restricted_flow"] is False


def test_an_unreadable_poll_does_not_end_an_episode() -> None:
    c = _coordinator()
    data = _flow(c, [(HEATING, 75, 90.0, 0.7), (HEATING, 75, None, 0.7), (HEATING, 75, 90.0, 0.7)])
    assert data["restricted_flow_episodes"] == 1


# --- Stuck EEV -------------------------------------------------------------

def _eev(c, polls, start=1000.0, step=30.0):
    data = {}
    for i, (state, freq, eev, sh) in enumerate(polls):
        data = {"operational_state": state, "compressor": freq, "eev_step": eev,
                "suction_superheat": sh}
        with patch(MONO, return_value=start + i * step):
            TECHeatPumpCoordinator._track_eev(c, data)
    return data


def test_eev_parked_at_100_with_low_superheat_is_stuck() -> None:
    c = _coordinator()
    n = int(EEV_STUCK_SECONDS / 30) + 1
    data = _eev(c, [(HEATING, 30, 51, 0.6)] + [(HEATING, 30, 100, 0.4)] * n)
    assert data["eev_stuck"] is True


def test_not_stuck_before_the_time_or_with_healthy_superheat() -> None:
    c = _coordinator()
    data = _eev(c, [(HEATING, 30, 100, 0.4)] * 5)
    assert data["eev_stuck"] is False
    c = _coordinator()
    n = int(EEV_STUCK_SECONDS / 30) + 1
    data = _eev(c, [(HEATING, 30, 63, 4.8)] * n)
    assert data["eev_stuck"] is False


def test_a_moving_valve_is_never_stuck() -> None:
    c = _coordinator()
    polls = [(HEATING, 30, 100 + (i % 2), 0.4) for i in range(40)]
    assert _eev(c, polls)["eev_stuck"] is False


def test_defrost_and_standby_are_not_stuck() -> None:
    c = _coordinator()
    n = int(EEV_STUCK_SECONDS / 30) + 1
    assert _eev(c, [(STATE_DEFROST, 40, 480, -18.0)] * n)["eev_stuck"] is False
    c = _coordinator()
    assert _eev(c, [(5, 0, 124, None)] * n)["eev_stuck"] is False


def test_stuck_holds_while_superheat_bounces_and_clears_when_the_valve_moves() -> None:
    c = _coordinator()
    n = int(EEV_STUCK_SECONDS / 30) + 1
    data = _eev(c, [(HEATING, 30, 50, 1.2)] * n + [(HEATING, 30, 50, 2.6), (HEATING, 30, 50, 1.4)])
    assert data["eev_stuck"] is True
    data = _eev(c, [(HEATING, 30, 54, 2.6)], start=1000.0 + (n + 3) * 30)
    assert data["eev_stuck"] is False


def test_unreadable_superheat_is_unknown_not_stuck() -> None:
    c = _coordinator()
    n = int(EEV_STUCK_SECONDS / 30) + 1
    assert _eev(c, [(HEATING, 30, 100, None)] * n)["eev_stuck"] is None


# --- Defrost interval ------------------------------------------------------

T0 = datetime(2026, 12, 3, 6, 0, tzinfo=timezone.utc)


def _defrost_at(c, when, ambient=2.0):
    """One defrost of two polls starting at `when`, then back to heating."""
    data = {}
    with patch(UTC, return_value=when):
        for state in (HEATING, STATE_DEFROST, STATE_DEFROST, HEATING):
            data = {"operational_state": state, "t2": ambient}
            TECHeatPumpCoordinator._track_defrost(c, data, 30.0)
    return data


def test_first_defrost_has_no_interval() -> None:
    c = _coordinator()
    data = _defrost_at(c, T0)
    assert data["last_defrost_interval"] is None
    assert data["defrost_interval_today"] is None


def test_intervals_and_daily_mean() -> None:
    c = _coordinator()
    _defrost_at(c, T0)
    _defrost_at(c, T0 + timedelta(minutes=50))
    data = _defrost_at(c, T0 + timedelta(minutes=140))
    assert data["last_defrost_interval"] == 90.0
    assert data["defrost_interval_today"] == 70.0


def test_daily_counters_reset_the_interval_mean() -> None:
    """The midnight rollover in _track_daily clears the day's interval sum."""
    c = _coordinator()
    c._daily.update({"day": "2026-12-02", "starts": 0, "runtime_s": 0.0,
                     "starts_yesterday": None, "runtime_yesterday": None,
                     "heater_s": 0.0, "heater_yesterday": None,
                     "defrost_interval_s": 6000.0, "defrost_interval_n": 2})
    c._was_running = None
    c._start_times = deque()
    c._publish_daily = lambda data: None
    with patch("custom_components.tec_heatpump_modbus.dt_util.now", return_value=T0):
        TECHeatPumpCoordinator._track_daily(c, {"compressor": 0}, 30.0)
    assert c._daily["defrost_interval_n"] == 0
    assert c._daily["defrost_interval_s"] == 0.0


def test_new_entities_have_translations() -> None:
    import json
    from pathlib import Path

    root = Path(__file__).parent.parent / "custom_components" / "tec_heatpump_modbus"
    strings = json.loads((root / "strings.json").read_text(encoding="utf-8"))["entity"]
    for s in SENSORS:
        if s.get("translation_key"):
            assert s["translation_key"] in strings["sensor"], s["translation_key"]
    for b in BINARY_SENSORS:
        if b.get("translation_key"):
            assert b["translation_key"] in strings["binary_sensor"], b["translation_key"]
