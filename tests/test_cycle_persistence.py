"""A running cycle survives a quick Home Assistant restart, not a long outage."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from custom_components.tec_heatpump_modbus import (
    CYCLE_RESTORE_MAX_AGE_S,
    TECHeatPumpCoordinator,
)

NOW = datetime(2026, 12, 2, 7, 0, tzinfo=timezone.utc)
UTC = "custom_components.tec_heatpump_modbus.dt_util.utcnow"
CYCLE = {"seconds": 14400.0, "sh_sum": 400.0, "sh_n": 100, "peak_evi": 58, "evi_openings": 9}


def _restore(saved_ago_s):
    stored = {**CYCLE, "saved_at": (NOW - timedelta(seconds=saved_ago_s)).isoformat()}
    with patch(UTC, return_value=NOW):
        return TECHeatPumpCoordinator._restore_cycle(stored)


def test_quick_restart_continues_the_cycle() -> None:
    restored = _restore(90)
    assert restored == CYCLE
    assert "saved_at" not in restored


def test_long_outage_drops_the_cycle() -> None:
    assert _restore(CYCLE_RESTORE_MAX_AGE_S + 60) is None


def test_missing_or_unstamped_cycle_is_dropped() -> None:
    with patch(UTC, return_value=NOW):
        assert TECHeatPumpCoordinator._restore_cycle(None) is None
        assert TECHeatPumpCoordinator._restore_cycle(dict(CYCLE)) is None


def test_a_saved_at_in_the_future_is_dropped() -> None:
    """A clock that stepped backwards cannot vouch for the gap."""
    assert _restore(-600) is None


def test_payload_carries_the_running_cycle_stamped() -> None:
    c = MagicMock(spec=TECHeatPumpCoordinator)
    c._energy = {}
    c._last_cycle = {}
    c._daily = {}
    c._was_running = True
    c._last_hot = None
    c._last_defrost = {}
    c._was_defrosting = False
    c._last_defrost_start = None
    c._last_defrost_interval = None
    c._cycle = dict(CYCLE)
    c._last_dhw_run = {}
    c._dhw_run = {"seconds": 60.0}
    with patch(UTC, return_value=NOW):
        payload = TECHeatPumpCoordinator._storage_payload(c)
    assert payload["cycle"] == {**CYCLE, "saved_at": NOW.isoformat()}
    assert "saved_at" not in c._cycle
    assert payload["dhw_run"] == {"seconds": 60.0, "saved_at": NOW.isoformat()}
    c._cycle = None
    assert TECHeatPumpCoordinator._storage_payload(c)["cycle"] is None
