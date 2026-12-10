"""Tests for the reconnect-and-retry around a failed poll and the raw dump."""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.tec_heatpump_modbus import (
    MAX_REGISTERS_PER_READ,
    RAW_DUMP_RANGES,
    TECHeatPumpCoordinator,
)


def _coordinator(failures: int):
    c = MagicMock(spec=TECHeatPumpCoordinator)
    c._modbus_lock = asyncio.Lock()
    c._daily = {"poll_retries": 0}
    c._poll_retries_total = 0
    c._async_get_client = AsyncMock(return_value=object())
    c._async_drop_client = AsyncMock()
    calls = {"n": 0}

    async def read_all(client):
        calls["n"] += 1
        if calls["n"] <= failures:
            raise ConnectionError("Connection reset by peer")
        return {"b4": 45.0}

    c._async_read_all = read_all
    c._add_calculated_values = MagicMock()
    c.calls = calls
    return c


def _update(c):
    with patch("custom_components.tec_heatpump_modbus.asyncio.sleep", AsyncMock()):
        return asyncio.run(TECHeatPumpCoordinator._async_update_data(c))


def test_one_failure_is_retried() -> None:
    c = _coordinator(failures=1)
    assert _update(c) == {"b4": 45.0}
    assert c.calls["n"] == 2
    assert c._daily["poll_retries"] == 1
    assert c._poll_retries_total == 1
    c._async_drop_client.assert_awaited_once()


def test_two_failures_fail_the_poll() -> None:
    c = _coordinator(failures=2)
    with pytest.raises(UpdateFailed):
        _update(c)
    assert c.calls["n"] == 2


def test_a_good_poll_is_not_counted() -> None:
    c = _coordinator(failures=0)
    _update(c)
    assert c._daily["poll_retries"] == 0
    c._async_drop_client.assert_not_awaited()


# --- raw dump -----------------------------------------------------------------


class _Result:
    def __init__(self, n, error=False):
        self._error = error
        self.registers = list(range(n))
        self.bits = [True] * n

    def isError(self):
        return self._error

    def __str__(self):
        return "ExceptionResponse"


def _dump_coordinator(fail_function=None):
    c = MagicMock(spec=TECHeatPumpCoordinator)
    c._modbus_lock = asyncio.Lock()
    c.device_id = 9
    c._async_drop_client = AsyncMock()
    counts = []

    def reader(code):
        def read(address, count, device_id):
            counts.append((code, address, count))
            return _Result(count, error=(code == fail_function))
        return read

    client = MagicMock()
    client.read_coils = reader(1)
    client.read_discrete_inputs = reader(2)
    client.read_holding_registers = reader(3)
    client.read_input_registers = reader(4)
    c._async_get_client = AsyncMock(return_value=client)
    hass = MagicMock()
    hass.async_add_executor_job = AsyncMock(side_effect=lambda f: f())
    c.hass = hass
    c.counts = counts
    return c


def test_dump_covers_the_ranges_in_legal_chunks() -> None:
    c = _dump_coordinator()
    out = asyncio.run(TECHeatPumpCoordinator.async_raw_dump(c))
    assert all(n <= MAX_REGISTERS_PER_READ for _, _, n in c.counts)
    for code, first, count in RAW_DUMP_RANGES:
        name = {1: "coils", 2: "discrete_inputs", 3: "holding_registers", 4: "input_registers"}[code]
        values = out[name]["values"]
        assert len(values) == count
        assert values[0]["address"] == first
        assert all(v["raw"] is not None for v in values)
    # holding register 130 = second chunk (125..249), offset 5
    assert out["holding_registers"]["values"][130]["raw"] == 5


def test_an_error_block_is_reported_and_the_rest_continues() -> None:
    c = _dump_coordinator(fail_function=4)
    out = asyncio.run(TECHeatPumpCoordinator.async_raw_dump(c))
    assert out["input_registers"]["errors"]
    assert all(v["raw"] is None for v in out["input_registers"]["values"])
    assert out["coils"]["values"][0]["raw"] == 1


def test_dump_only_reads() -> None:
    c = _dump_coordinator()
    asyncio.run(TECHeatPumpCoordinator.async_raw_dump(c))
    client = c._async_get_client.return_value
    assert not client.write_register.called
    assert not client.write_coil.called
