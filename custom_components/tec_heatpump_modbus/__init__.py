"""The TEC Heat Pump Modbus integration."""
from __future__ import annotations
import asyncio
import logging
import time
from datetime import date, timedelta
from collections import defaultdict, deque
from typing import Any
import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from .const import (
    CONF_NAME,
    CONF_DEVICE_ID,
    CONF_DELAY,
    CONF_TIMEOUT,
    DEFAULT_NAME,
    DEFAULT_DELAY,
    DEFAULT_TIMEOUT,
    DOMAIN,
    BINARY_SENSORS,
    NUMBERS,
    SENSORS,
    SWITCHES,
    REGISTER_TYPE_COIL,
    LOW_SUCTION_SUPERHEAT_THRESHOLD,
    HOT_TANK_THRESHOLD,
    RAPID_RESTART_COUNT,
    RAPID_RESTART_WINDOW_S,
    STATE_COOLING,
    STATE_DEFROST,
    STATE_DHW,
    CONF_SAFETY_REPAIRS,
    CONF_DHW_WATER_LIMIT,
    DEFAULT_DHW_WATER_LIMIT,
    CONF_DHW_PRESSURE_LIMIT,
    DEFAULT_DHW_PRESSURE_LIMIT,
    RESTRICTED_FLOW_PWM,
    RESTRICTED_FLOW_MAX,
    RESTRICTED_FLOW_EPISODES,
    RESTRICTED_FLOW_WINDOW_S,
    EEV_STUCK_SECONDS,
    EVI_OPEN_STEPS,
    EVI_CLOSED_STEPS,
    READING_TOLERANCE,
)
from . import safety

_LOGGER = logging.getLogger(__name__)
PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.BUTTON,
    Platform.SWITCH,
    Platform.CLIMATE,
    Platform.WATER_HEATER,
]

# Bit-based Modbus functions (coils / discrete inputs) are read in chunks:
# some RTU-to-TCP gateways and devices are unreliable with large bit reads.
MAX_BITS_PER_READ = 32

# Modbus FC03/FC04 hard protocol limit: the byte-count field is one byte, so
# a single read can return at most 250 bytes = 125 16-bit registers.
MAX_REGISTERS_PER_READ = 125

# Modbus function codes read on the slow cadence instead of every poll.
# Function 3 is the holding-register block: writable parameters plus two
# read-only settings, all of which only change when something writes them.
SLOW_FUNCTIONS = frozenset({3})
SLOW_READ_INTERVAL_S = 60.0

SAFETY_LEARN_MORE_URL = "https://github.com/stroeks3/tec_heatpump_modbus#safety-notices"

# A compressor run shorter than this is not summarised. Against the ST21
# ceiling the firmware produces 1-2 minute retries that are all tail and
# would drag every average down without describing a real cycle.
MIN_CYCLE_SECONDS = 300.0

# A cycle saved at shutdown is only continued if Home Assistant was back
# within this many seconds (see _restore_cycle).
CYCLE_RESTORE_MAX_AGE_S = 900.0

# A DHW run shorter than this is not summarised: like the short compressor
# retries, a run of a minute or two is all start and no tank.
DHW_RUN_MIN_SECONDS = 180.0

# After a failed poll (dropped connection, socket timeout) the coordinator
# reconnects and reads once more after this pause, before giving up and
# letting every entity go unavailable. Seen on this unit: the gateway resets
# the connection about once a week and recovers within seconds.
POLL_RETRY_DELAY_S = 1.0

# Ranges read raw for the diagnostics download: (function code, first address,
# count). Wider than the known registers, so a different TEC model can show
# what sits around them. Reading only; nothing is written.
RAW_DUMP_RANGES = (
    (3, 0, 250),
    (4, 0, 100),
    (1, 1, 130),
    (2, 1, 99),
)


type TECHeatPumpConfigEntry = ConfigEntry[TECHeatPumpCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: TECHeatPumpConfigEntry) -> bool:
    """Set up from a config entry."""
    coordinator = TECHeatPumpCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    async def write_register_service(call: ServiceCall):
        """Service handler to write a value to a register.

        Kept for backwards compatibility with existing automations;
        writable registers are also exposed as number entities.
        """
        sensor_name = call.data.get("sensor")
        value_to_write = call.data.get("value")
        sensor_config = next(
            (s for s in NUMBERS if s.get("unique_id") == sensor_name and s.get("writable")),
            None,
        )
        if not sensor_config:
            raise ServiceValidationError(
                f"Register '{sensor_name}' is not found or not writable."
            )
        # Convert scaled value back to raw register value (e.g., 21.3°C -> 213).
        # round() instead of int(): int(21.3 / 0.1) truncates to 212.
        raw_value = round(value_to_write / sensor_config.get("scale", 1.0))
        # Two's complement for signed registers (e.g. -10.0°C -> 65436)
        if raw_value < 0:
            raw_value += 65536
        device_id = coordinator.device_id
        address = sensor_config["address"]
        _LOGGER.info(
            "Service 'write_register' called for %s. Writing raw value %s to address %s on device %s",
            sensor_name,
            raw_value,
            address,
            device_id,
        )
        await coordinator.api_write_register(
            address=address, value=raw_value, device_id=device_id
        )
        await coordinator.async_request_refresh()

    write_register_schema = vol.Schema(
        {
            vol.Required("sensor"): cv.string,
            vol.Required("value"): vol.Coerce(float),
        }
    )
    # The service goes up BEFORE the platforms. The platforms bring the entities
    # back, and an automation that triggers on one of them (the AC switch coming
    # back after a reload) must find the service already there: registered
    # after them, its first run failed with "Service not found".
    hass.services.async_register(
        DOMAIN, "write_register", write_register_service, schema=write_register_schema
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Options (poll interval, timeout, setpoint writes) take effect through a
    # reload; the coordinator saves its counters on unload, so nothing is lost.
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: TECHeatPumpConfigEntry) -> None:
    """Reload the entry when its options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_remove_entry(hass: HomeAssistant, entry: TECHeatPumpConfigEntry) -> None:
    """Take this entry's safety notices with it when the entry is removed.

    A plain reload leaves them in place; the coordinator re-judges them on its
    first poll.
    """
    for issue_id in safety.ISSUE_IDS:
        ir.async_delete_issue(hass, DOMAIN, f"{entry.entry_id}_{issue_id}")


async def async_unload_entry(hass: HomeAssistant, entry: TECHeatPumpConfigEntry) -> bool:
    """Unload a config entry.

    The service is removed after the platforms, mirroring setup, and only when
    they really unloaded: a failed unload leaves the entry running, and it
    keeps its service.
    """
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.services.async_remove(DOMAIN, "write_register")
        await entry.runtime_data.async_close()
    return unload_ok


class TECHeatPumpCoordinator(DataUpdateCoordinator):
    """Data coordinator for the TEC Heat Pump.

    Maintains a single persistent Modbus TCP connection that is shared by
    the polling loop and all writes (serialized by a lock). This avoids a
    connect/disconnect cycle every poll, which matters on RTU-to-TCP
    gateways with a limited number of simultaneous client slots.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        self.host = entry.data[CONF_HOST]
        self.port = entry.data[CONF_PORT]
        self.device_id = entry.data[CONF_DEVICE_ID]
        self.entry = entry
        self.timeout = self.option(CONF_TIMEOUT, entry.data.get(CONF_TIMEOUT, DEFAULT_TIMEOUT))
        self._client = None
        self._modbus_lock = asyncio.Lock()
        # Rolling window of (monotonic time, |thermal kW|, electrical kW)
        # samples for the 1h-average COP
        self._cop_samples: deque = deque()
        # Persistent energy counters (kJ) for the energy sensors and the
        # daily COP; survive restarts via HA storage.
        self._store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.energy")
        self._energy = {
            "thermal_kj": 0.0,
            "elec_kj": 0.0,
            "day": None,
            "day_start_thermal_kj": 0.0,
            "day_start_elec_kj": 0.0,
            # The same energy split by what the compressor was doing: DHW
            # (operating state 9) against everything else. Missing from older
            # storage files, so they start at zero on upgrade.
            "space_thermal_kj": 0.0,
            "space_elec_kj": 0.0,
            "dhw_thermal_kj": 0.0,
            "dhw_elec_kj": 0.0,
            "day_start_space_thermal_kj": 0.0,
            "day_start_space_elec_kj": 0.0,
            "day_start_dhw_thermal_kj": 0.0,
            "day_start_dhw_elec_kj": 0.0,
            # Cooling (state 2) and defrost (state 4) used to land in the space
            # bucket. They have their own pairs since 2026.12.04; storage files
            # from before that lack the keys, so they start at zero.
            "cooling_thermal_kj": 0.0,
            "cooling_elec_kj": 0.0,
            "defrost_thermal_kj": 0.0,
            "defrost_elec_kj": 0.0,
            "day_start_cooling_thermal_kj": 0.0,
            "day_start_cooling_elec_kj": 0.0,
            "day_start_defrost_thermal_kj": 0.0,
            "day_start_defrost_elec_kj": 0.0,
        }
        # Which bucket the last poll with a readable operating state fell in,
        # so a poll where only that register failed does not drop its energy.
        self._bucket = "space"
        self._last_poll_t = None
        self._last_store_save = 0.0
        # Function codes currently failing to read; used to log a Modbus
        # read error only once per outage instead of on every poll.
        self._logged_read_errors: set[int] = set()
        # Holding registers are configuration, not measurements: they change
        # only when something writes them. Re-reading all 121 of them every
        # few seconds is almost pure waste on a 9600-baud RS485 line, where
        # that one read costs roughly 310 ms against 80 ms for the whole
        # input-register block. So they are polled on a slow cadence, their
        # values cached between reads, and refreshed immediately after any
        # write so the UI never shows a stale setpoint.
        self._slow_cache: dict[str, Any] = {}
        self._slow_last_read: float | None = None
        self._slow_read_due = True
        # Running accumulator for the current compressor cycle, and the frozen
        # summary of the last completed one. Every diagnosis of this machine so
        # far has meant pulling history and recomputing these by hand; the
        # coordinator already sees the numbers go past, so it may as well keep
        # them. Persisted alongside the energy counters so a restart does not
        # discard a cycle.
        self._cycle: dict[str, Any] | None = None
        self._last_cycle: dict[str, Any] = {}
        # Compressor starts and runtime per calendar day. The first question
        # asked of this machine was whether it runs nicely without a lot of
        # start/stops, and answering it has meant pulling recorder history by
        # hand every single time. Persisted with the rest, so a restart does
        # not reset the day to zero.
        self._daily: dict[str, Any] = {
            "day": None,
            "starts": 0,
            "runtime_s": 0.0,
            "starts_yesterday": None,
            "runtime_yesterday": None,
            # DHW element on-time, same day boundaries as the compressor.
            "heater_s": 0.0,
            "heater_yesterday": None,
            # Defrost starts, same day boundaries.
            "defrosts": 0,
            "defrosts_yesterday": None,
            # Sum and count of today's defrost intervals, for the daily mean.
            "defrost_interval_s": 0.0,
            "defrost_interval_n": 0,
            # Polls that needed a reconnect-and-retry, same day boundaries.
            "poll_retries": 0,
        }
        # Retries since Home Assistant started, for the diagnostics download.
        self._poll_retries_total = 0
        # Running accumulator for the current DHW run and the frozen summary of
        # the last completed one. A compressor cycle often mixes heating and
        # DHW (one ran 30 hours with three DHW runs in it), so DHW gets its own
        # summary. Persisted like the cycle.
        self._dhw_run: dict[str, Any] | None = None
        self._last_dhw_run: dict[str, Any] = {}
        # ISO start of the most recent defrost and the interval (min) between
        # the last two starts. Persisted, so a restart does not lose the
        # reference point for the next interval.
        self._last_defrost_start: str | None = None
        self._last_defrost_interval: float | None = None
        # Restricted-flow episodes (monotonic start times) and whether the
        # previous poll was inside one. Not persisted: the window is minutes.
        self._flow_episodes: deque = deque()
        self._in_flow_episode = False
        self._flow_restricted = False
        # Main EEV position at the last poll and when it last moved (monotonic),
        # and whether it is currently judged stuck.
        self._eev_value: float | None = None
        self._eev_moved_at: float | None = None
        self._eev_stuck = False
        # Defrost in progress (seconds so far, ambient at its start) and the
        # frozen summary of the last completed one. Persisted like the cycle.
        # _was_defrosting is None until the first readable state, so a unit
        # found mid-defrost at startup is not counted as a defrost start.
        self._defrost: dict[str, Any] | None = None
        self._last_defrost: dict[str, Any] = {}
        self._was_defrosting: bool | None = None
        # Safety floors: when each register was first seen under its floor
        # (monotonic, not persisted), what is in breach after the debounce, and
        # which Repairs notices are up. _issues_synced makes the first poll
        # sweep away notices that expired while the entry was unloaded.
        self._below_since: dict[str, float] = {}
        self._breached: set[str] = set()
        self._issues_active: dict[str, tuple] = {}
        self._issues_synced = False
        # Compressor state at the previous poll, so a start can be detected as
        # a transition. None means "not known yet" (first poll on a fresh
        # install), where a running compressor must not be counted as a start.
        self._was_running: bool | None = None
        # Monotonic times of recent compressor starts, for the rapid-restart
        # sensor. Not persisted: the window is half an hour.
        self._start_times: deque = deque()
        # ISO timestamp of the last poll that saw the tank at or above
        # HOT_TANK_THRESHOLD. Persisted, so a restart cannot make a pasteurising
        # run from last night look like it never happened.
        self._last_hot: str | None = None
        device_name = entry.data.get(CONF_NAME, entry.title or DEFAULT_NAME)
        delay = self.option(CONF_DELAY, entry.data.get(CONF_DELAY, DEFAULT_DELAY))
        update_interval = timedelta(seconds=delay)
        # config_entry is required since HA 2026.8 (hard error when omitted)
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=update_interval,
            config_entry=entry,
        )
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, self.entry.entry_id)},
            name=device_name,
            manufacturer="TEC",
            model="Heat Pump",
        )

    def option(self, key: str, default: Any) -> Any:
        """An entry option, falling back to the given default.

        Options written by the options flow win over the original setup data,
        which only ever carried delay and timeout.
        """
        return self.entry.options.get(key, default)

    @property
    def client_connected(self) -> bool:
        """Return True if the persistent Modbus connection is open."""
        return self._client is not None and self._client.is_socket_open()

    async def _async_get_client(self):
        """Return a connected Modbus client, (re)connecting if needed.

        Must be called while holding self._modbus_lock.
        """
        from pymodbus.client import ModbusTcpClient

        if self._client is None:
            self._client = ModbusTcpClient(
                host=self.host, port=self.port, timeout=self.timeout
            )
        if not self._client.is_socket_open():
            if not await self.hass.async_add_executor_job(self._client.connect):
                raise UpdateFailed(f"Failed to connect to {self.host}:{self.port}")
            _LOGGER.debug("Modbus connection (re)established to %s:%s", self.host, self.port)
        return self._client

    async def _async_drop_client(self) -> None:
        """Close the connection so the next call starts with a clean socket.

        Must be called while holding self._modbus_lock.
        """
        if self._client is None:
            return
        try:
            await self.hass.async_add_executor_job(self._client.close)
        except Exception:  # noqa: BLE001 - best effort cleanup
            pass

    async def _async_setup(self) -> None:
        """Load the persisted energy counters and last cycle before the first refresh."""
        stored = await self._store.async_load()
        if stored:
            self._last_cycle = stored.pop("last_cycle", None) or {}
            self._cycle = self._restore_cycle(stored.pop("cycle", None))
            self._last_dhw_run = stored.pop("last_dhw_run", None) or {}
            self._dhw_run = self._restore_cycle(stored.pop("dhw_run", None))
            daily = stored.pop("daily", None)
            if daily:
                self._daily.update(daily)
            # Restoring this is what keeps an HA restart in the middle of a
            # run from being counted as an extra compressor start.
            self._was_running = stored.pop("was_running", None)
            self._last_hot = stored.pop("last_hot_tank", None)
            self._last_defrost = stored.pop("last_defrost", None) or {}
            self._was_defrosting = stored.pop("was_defrosting", None)
            self._last_defrost_start = stored.pop("last_defrost_start", None)
            self._last_defrost_interval = stored.pop("last_defrost_interval", None)
            self._energy.update(stored)

    @staticmethod
    def _restore_cycle(stored: dict | None) -> dict | None:
        """Take back a cycle that was running when Home Assistant stopped.

        Only after a short gap: on a restart the compressor keeps running and
        the cycle simply continues. After a longer outage the compressor may
        have stopped and started again in between, and gluing the halves
        together would describe a run that never happened, so the stored
        cycle is dropped and the next start opens a fresh one. The periodic
        save runs every five minutes and a clean shutdown saves at once, so
        CYCLE_RESTORE_MAX_AGE_S leaves room for both.
        """
        if not stored:
            return None
        cycle = dict(stored)
        saved_at = dt_util.parse_datetime(cycle.pop("saved_at", "") or "")
        if saved_at is None:
            return None
        age = (dt_util.utcnow() - saved_at).total_seconds()
        if not 0 <= age <= CYCLE_RESTORE_MAX_AGE_S:
            return None
        return cycle

    async def async_close(self) -> None:
        """Close the Modbus connection (called on unload)."""
        await self._store.async_save(self._storage_payload())
        async with self._modbus_lock:
            await self._async_drop_client()
            self._client = None

    async def _async_update_data(self) -> dict:
        """Fetch data from the unit, with one reconnect-and-retry.

        A dropped connection or a socket timeout used to fail the poll at
        once, and Home Assistant then marks every entity unavailable until the
        next poll. On this unit the gateway resets the connection about once
        a week and is back within seconds, so one fresh connection and one
        more read after POLL_RETRY_DELAY_S covers almost all of it. A second
        failure fails the poll as before: unavailable keeps meaning that the
        connection is really gone.

        A Modbus error *answer* on one block is not retried here: that is the
        unit replying, not the line failing, and the block is handled where it
        is read (unknown, or the slow cache).
        """
        async with self._modbus_lock:
            for attempt in (1, 2):
                try:
                    client = await self._async_get_client()
                    data = await self._async_read_all(client)
                    break
                except Exception as err:
                    # Drop the socket so the next attempt reconnects cleanly
                    await self._async_drop_client()
                    if attempt == 2:
                        if isinstance(err, UpdateFailed):
                            raise
                        raise UpdateFailed(f"Error communicating with device: {err}") from err
                    self._daily["poll_retries"] = self._daily.get("poll_retries", 0) + 1
                    self._poll_retries_total += 1
                    _LOGGER.debug("Poll failed (%s); reconnecting and retrying once", err)
                    await asyncio.sleep(POLL_RETRY_DELAY_S)

        self._add_calculated_values(data)
        return data

    async def _async_read_all(self, client) -> dict:
        """Read every register group once. Must hold self._modbus_lock."""
        all_entities = SENSORS + BINARY_SENSORS + NUMBERS + SWITCHES
        data = {}

        # Group entities by device_id and function code for efficient batch reading
        entity_groups = defaultdict(list)
        for entity_config in all_entities:
            function_code = entity_config.get("function")
            # Fallback for switches: use function 2 (read discrete inputs) for coils
            if not function_code and entity_config.get("register_type") == REGISTER_TYPE_COIL:
                function_code = 2
            if not function_code:
                continue
            key = (self.device_id, function_code)
            entity_groups[key].append(entity_config)

        # Decide once per poll whether the slow group is due, so every
        # slow function code in this cycle is treated consistently.
        now_m = time.monotonic()
        slow_due = (
            self._slow_read_due
            or self._slow_last_read is None
            or (now_m - self._slow_last_read) >= SLOW_READ_INTERVAL_S
        )
        slow_read_ok = True

        for (device_id, function_code), entities in entity_groups.items():
            if function_code in SLOW_FUNCTIONS and not slow_due:
                # Serve from the previous read. Missing keys stay absent
                # rather than being written as None, so a genuine read
                # failure still surfaces as unknown.
                for entity in entities:
                    uid = entity["unique_id"]
                    if uid in self._slow_cache:
                        data[uid] = self._slow_cache[uid]
                continue

            modbus_func_map = {
                1: client.read_coils,
                2: client.read_discrete_inputs,
                3: client.read_holding_registers,
                4: client.read_input_registers,
            }
            read_func = modbus_func_map.get(function_code)
            if not read_func:
                continue

            min_addr = min(s["address"] for s in entities)
            max_addr = max(s["address"] for s in entities)

            if function_code in (1, 2):
                # Bit reads: chunked, sparse addresses allowed
                bits_by_addr = {}
                addr = min_addr
                while addr <= max_addr:
                    chunk = min(MAX_BITS_PER_READ, max_addr - addr + 1)
                    result = await self.hass.async_add_executor_job(
                        lambda a=addr, c=chunk: read_func(address=a, count=c, device_id=device_id)
                    )
                    if result.isError():
                        if function_code not in self._logged_read_errors:
                            self._logged_read_errors.add(function_code)
                            _LOGGER.warning(
                                f"Modbus error reading function {function_code} at {addr}: {result}"
                            )
                    else:
                        self._logged_read_errors.discard(function_code)
                        for i in range(chunk):
                            bits_by_addr[addr + i] = result.bits[i]
                    addr += chunk
                for entity in entities:
                    data[entity["unique_id"]] = bits_by_addr.get(entity["address"])
                continue

            # Register reads: chunked, like the bit reads above. Modbus
            # FC03/FC04 allow at most 125 registers per read; spanning
            # min..max in one request breaks the moment that span exceeds
            # 125 (it did in 2026.09 once CN21/CN22 at HR 125/126 pushed
            # the holding-register block past the limit, taking the whole
            # integration into setup_retry). Chunking removes that ceiling.
            registers_by_addr = {}
            chunk_failed = False
            addr = min_addr
            while addr <= max_addr:
                chunk = min(MAX_REGISTERS_PER_READ, max_addr - addr + 1)
                result = await self.hass.async_add_executor_job(
                    lambda a=addr, c=chunk: read_func(address=a, count=c, device_id=device_id)
                )
                if result.isError():
                    chunk_failed = True
                    if function_code not in self._logged_read_errors:
                        self._logged_read_errors.add(function_code)
                        _LOGGER.warning(
                            f"Modbus error reading function {function_code} at {addr}: {result}"
                        )
                else:
                    self._logged_read_errors.discard(function_code)
                    for i in range(chunk):
                        registers_by_addr[addr + i] = result.registers[i]
                addr += chunk

            if chunk_failed and function_code in SLOW_FUNCTIONS:
                # Do not restart the slow timer on a failed read.
                slow_read_ok = False

            for entity in entities:
                uid = entity["unique_id"]
                raw_value = registers_by_addr.get(entity["address"])
                value = None
                if raw_value is not None:
                    # Convert unsigned to signed int16 if needed
                    value = (
                        raw_value - 65536
                        if entity.get("data_type") == "int16" and raw_value > 32767
                        else raw_value
                    )
                    # Apply scaling factor (e.g., 0.1 to convert 250 to 25.0°C)
                    if "scale" in entity:
                        value *= entity["scale"]
                    data[uid] = value
                    if function_code in SLOW_FUNCTIONS:
                        self._slow_cache[uid] = value
                elif function_code in SLOW_FUNCTIONS and uid in self._slow_cache:
                    # This entity's chunk failed - keep serving its last
                    # good value rather than flipping it to unknown.
                    data[uid] = self._slow_cache[uid]
                else:
                    data[uid] = None

        if slow_due and slow_read_ok:
            self._slow_last_read = now_m
            self._slow_read_due = False

        return data

    def _add_calculated_values(self, data: dict) -> None:
        """Derive thermal power, live COP and 1h-average COP.

        Thermal power (kW) = flow (m³/h) x dT (K) x 1.163 kWh/(m³·K).
        Positive while heating the water, negative while cooling.

        Live COP = |thermal| / electrical, only while the compressor draws
        at least 0.5 kW: the power register has 0.1 kW resolution, so below
        ~0.5 kW the quantization error dominates the ratio. Otherwise None,
        so HA shows "unknown" instead of a bogus number.

        1h-average COP is energy-weighted over the past hour
        (sum of heat / sum of electrical energy), which averages the
        quantization noise away and therefore also works at low loads.
        Shown once at least 0.05 kWh was consumed within the window.
        """
        inlet = data.get("b1")
        outlet = data.get("b2")
        flow = data.get("flow")
        elec = data.get("compressor_power")
        freq = data.get("compressor")

        thermal = None
        if None not in (inlet, outlet, flow):
            thermal = round(flow * (outlet - inlet) * 1.163, 2)
        data["thermal_power"] = thermal

        cop = None
        if thermal is not None and freq and elec is not None and elec >= 0.5:
            ratio = abs(thermal) / elec
            # Guard against sensor glitches (COP outside 0..15 is not real)
            if 0 < ratio <= 15:
                cop = round(ratio, 2)
        data["cop"] = cop

        # --- 1h energy-weighted average COP ---
        now = time.monotonic()
        # Samples count while the compressor RUNS (freq > 0). Selecting by
        # state instead of by measured power avoids selection bias: at very
        # low loads the 0.1 kW power register rounds down half the time, and
        # dropping exactly those samples would systematically under-count
        # the electrical energy (inflating the COP). Standby (freq = 0)
        # still contributes nothing.
        if thermal is not None and elec is not None and freq:
            self._cop_samples.append((now, abs(thermal), elec))
        cutoff = now - 3600
        while self._cop_samples and self._cop_samples[0][0] < cutoff:
            self._cop_samples.popleft()

        heat_kj = 0.0
        energy_kj = 0.0
        prev_t = None
        for t, th, el in self._cop_samples:
            if prev_t is not None:
                # Cap the gap so pauses between runs don't fabricate energy
                dt = min(t - prev_t, 30.0)
                heat_kj += th * dt
                energy_kj += el * dt
            prev_t = t

        cop_1h = None
        # 0.05 kWh = 180 kJ minimum consumed energy in the window
        if energy_kj >= 180.0:
            ratio = heat_kj / energy_kj
            if 0 < ratio <= 15:
                cop_1h = round(ratio, 2)
        data["cop_1h"] = cop_1h

        # --- Persistent energy counters + daily COP ---
        e = self._energy
        today = dt_util.now().date().isoformat()
        if e["day"] != today:
            # Local midnight rollover: snapshot the counters as the
            # baseline for today's COP
            e["day"] = today
            for key in ("thermal_kj", "elec_kj", "space_thermal_kj", "space_elec_kj",
                        "dhw_thermal_kj", "dhw_elec_kj", "cooling_thermal_kj",
                        "cooling_elec_kj", "defrost_thermal_kj", "defrost_elec_kj"):
                e[f"day_start_{key}"] = e[key]

        dt_s = 0.0
        if self._last_poll_t is not None:
            # Cap the gap so restarts/hiccups don't fabricate energy
            dt_s = min(now - self._last_poll_t, 30.0)
        self._last_poll_t = now
        # Which of four buckets the compressor is working for. A failed state
        # read keeps the previous bucket: the compressor does not switch
        # circuits because one register timed out.
        state = data.get("operational_state")
        if state is not None:
            self._bucket = {
                STATE_DHW: "dhw",
                STATE_COOLING: "cooling",
                STATE_DEFROST: "defrost",
            }.get(state, "space")
        bucket = self._bucket
        # Same state-based criterion as the 1h window (see above)
        if dt_s > 0 and thermal is not None and elec is not None and freq:
            e["thermal_kj"] += abs(thermal) * dt_s
            e["elec_kj"] += elec * dt_s
            e[f"{bucket}_thermal_kj"] += abs(thermal) * dt_s
            e[f"{bucket}_elec_kj"] += elec * dt_s

        data["thermal_energy"] = round(e["thermal_kj"] / 3600.0, 2)
        data["compressor_energy"] = round(e["elec_kj"] / 3600.0, 2)
        data["space_thermal_energy"] = round(e["space_thermal_kj"] / 3600.0, 2)
        data["space_compressor_energy"] = round(e["space_elec_kj"] / 3600.0, 2)
        data["dhw_thermal_energy"] = round(e["dhw_thermal_kj"] / 3600.0, 2)
        data["dhw_compressor_energy"] = round(e["dhw_elec_kj"] / 3600.0, 2)
        data["cooling_thermal_energy"] = round(e["cooling_thermal_kj"] / 3600.0, 2)
        data["cooling_compressor_energy"] = round(e["cooling_elec_kj"] / 3600.0, 2)
        data["defrost_thermal_energy"] = round(e["defrost_thermal_kj"] / 3600.0, 2)
        data["defrost_compressor_energy"] = round(e["defrost_elec_kj"] / 3600.0, 2)
        data["defrost_energy_today"] = round(
            (e["defrost_elec_kj"] - e["day_start_defrost_elec_kj"]) / 3600.0, 2
        )

        # 0.1 kWh = 360 kJ minimum consumed energy today before a daily COP
        # is shown; same guard for the split figures.
        data["cop_daily"] = self._daily_cop(e, "")
        data["cop_space_daily"] = self._daily_cop(e, "space_")
        data["cop_dhw_daily"] = self._daily_cop(e, "dhw_")
        data["cop_cooling_daily"] = self._daily_cop(e, "cooling_")

        # Lifetime COP, same guards as the daily one. 1 kWh = 3600 kJ before it
        # is shown, so a fresh install does not publish a ratio of two noisy
        # first readings.
        cop_total = None
        if e["elec_kj"] >= 3600.0:
            ratio = e["thermal_kj"] / e["elec_kj"]
            if 0 < ratio <= 15:
                cop_total = round(ratio, 2)
        data["cop_total"] = cop_total

        # Discharge over suction pressure: what actually sets discharge
        # temperature. Guarded against a zero or missing suction reading.
        hp = data.get("b7")
        lp = data.get("b6")
        data["compression_ratio"] = (
            round(hp / lp, 2) if hp is not None and lp else None
        )

        self._track_daily(data, dt_s)
        self._track_tank(data)
        self._track_defrost(data, dt_s)
        self._track_flow(data)
        self._track_eev(data)
        self._track_cycle(data, dt_s)
        self._track_dhw_run(data, dt_s)
        self._add_setpoints(data)
        self._check_safety(data)

        # Persist periodically so the counters also survive a crash or
        # power loss (a plain debounce would be postponed by every poll
        # and only ever flush on clean shutdown).
        if now - self._last_store_save >= 300:
            self._last_store_save = now
            self._store.async_delay_save(self._storage_payload, 1)

    @staticmethod
    def _daily_cop(e: dict, prefix: str) -> float | None:
        """Energy-weighted COP since local midnight for one counter pair."""
        day_thermal = e[f"{prefix}thermal_kj"] - e[f"day_start_{prefix}thermal_kj"]
        day_elec = e[f"{prefix}elec_kj"] - e[f"day_start_{prefix}elec_kj"]
        if day_elec >= 360.0:
            ratio = day_thermal / day_elec
            if 0 < ratio <= 15:
                return round(ratio, 2)
        return None

    def _storage_payload(self) -> dict:
        """What gets written to HA storage."""
        return {
            **self._energy,
            "last_cycle": dict(self._last_cycle),
            # The running cycle, stamped so a restore can tell a quick restart
            # from a long outage (see _restore_cycle).
            "cycle": (
                {**self._cycle, "saved_at": dt_util.utcnow().isoformat()}
                if self._cycle is not None
                else None
            ),
            "last_dhw_run": dict(self._last_dhw_run),
            "dhw_run": (
                {**self._dhw_run, "saved_at": dt_util.utcnow().isoformat()}
                if self._dhw_run is not None
                else None
            ),
            "daily": dict(self._daily),
            "was_running": self._was_running,
            "last_hot_tank": self._last_hot,
            "last_defrost": dict(self._last_defrost),
            "was_defrosting": self._was_defrosting,
            "last_defrost_start": self._last_defrost_start,
            "last_defrost_interval": self._last_defrost_interval,
        }

    def _track_daily(self, data: dict, dt_s: float) -> None:
        """Count compressor starts and runtime since local midnight.

        Deliberately different from _track_cycle: *every* start counts here,
        including the one- and two-minute retries that the cycle summary
        throws away. There they would poison the averages; here they are
        precisely the symptom worth seeing, because a machine that restarts
        six times to fill the tank is not running well even if each attempt
        looks fine on its own.

        Runtime uses the same capped dt_s as the energy counters, so an
        outage or a restart cannot fabricate hours the compressor never ran.
        """
        d = self._daily
        today = dt_util.now().date()
        previous = date.fromisoformat(d["day"]) if d["day"] else None

        if previous != today:
            if previous is not None and previous == today - timedelta(days=1):
                d["starts_yesterday"] = d["starts"]
                d["runtime_yesterday"] = round(d["runtime_s"] / 60.0, 1)
                d["heater_yesterday"] = round(d["heater_s"] / 60.0, 1)
                d["defrosts_yesterday"] = d["defrosts"]
            else:
                # A gap of more than one day: whatever we have is not
                # yesterday, and labelling it so would be a lie.
                d["starts_yesterday"] = None
                d["runtime_yesterday"] = None
                d["heater_yesterday"] = None
                d["defrosts_yesterday"] = None
            d["day"] = today.isoformat()
            d["starts"] = 0
            d["runtime_s"] = 0.0
            d["heater_s"] = 0.0
            d["defrosts"] = 0
            d["defrost_interval_s"] = 0.0
            d["defrost_interval_n"] = 0
            d["poll_retries"] = 0
            self._store.async_delay_save(self._storage_payload, 1)

        # The DHW element is independent of the compressor (it takes over when
        # the compressor stops at ST21), so it is counted before the compressor
        # register's possible early return. Same rule as everywhere: a failed
        # read (None) adds nothing.
        if data.get("no8"):
            d["heater_s"] += dt_s

        freq = data.get("compressor")
        if freq is None:
            # The compressor register did not read this poll. Unknown is not
            # the same as stopped, and treating it as stopped would invent a
            # stop/start pair out of a communication hiccup.
            self._publish_daily(data)
            return

        running = bool(freq)
        if running:
            if self._was_running is False:
                d["starts"] += 1
                self._start_times.append(time.monotonic())
                # Save immediately, so the counter and the running flag are
                # written together: a crash after this point must not be able
                # to replay the same start.
                self._store.async_delay_save(self._storage_payload, 1)
            d["runtime_s"] += dt_s
        self._was_running = running

        self._publish_daily(data)

    def _publish_daily(self, data: dict) -> None:
        """Copy the daily counters into the poll data."""
        d = self._daily
        data["starts_today"] = d["starts"]
        data["runtime_today"] = round(d["runtime_s"] / 60.0, 1)
        data["starts_yesterday"] = d["starts_yesterday"]
        data["runtime_yesterday"] = d["runtime_yesterday"]
        data["heater_runtime_today"] = round(d["heater_s"] / 60.0, 1)
        data["heater_runtime_yesterday"] = d["heater_yesterday"]
        data["poll_retries_today"] = d.get("poll_retries", 0)
        # Prune on every poll, not only on a start, so the count falls back
        # below the threshold once the window has passed.
        cutoff = time.monotonic() - RAPID_RESTART_WINDOW_S
        while self._start_times and self._start_times[0] < cutoff:
            self._start_times.popleft()
        data["starts_in_window"] = len(self._start_times)

    def _track_tank(self, data: dict) -> None:
        """Remember when the DHW tank last reached HOT_TANK_THRESHOLD.

        An unreadable tank sensor changes nothing: unknown is not cold.
        """
        tank = data.get("b4")
        if tank is not None and tank >= HOT_TANK_THRESHOLD:
            # No explicit save: this fires every poll while the tank is hot, and
            # the periodic five-minute save already persists it.
            self._last_hot = dt_util.utcnow().isoformat()

        last = dt_util.parse_datetime(self._last_hot) if self._last_hot else None
        data["last_hot_tank"] = last
        data["days_since_hot_tank"] = (
            round((dt_util.utcnow() - last).total_seconds() / 86400.0, 1)
            if last is not None
            else None
        )

    def _track_defrost(self, data: dict, dt_s: float) -> None:
        """Count defrosts and summarise the last one.

        A defrost is one uninterrupted stretch of operating state 4. The start
        is a transition from a known other state, so a unit found mid-defrost
        on the first poll is not counted, and a poll where the state register
        failed neither starts nor ends one: unknown is not a state change.
        The ambient is sampled at the start, which is the condition the DF
        parameters are written against.
        """
        state = data.get("operational_state")
        if state is not None:
            defrosting = state == STATE_DEFROST
            if defrosting:
                if self._was_defrosting is False:
                    self._daily["defrosts"] += 1
                    self._defrost = {"seconds": 0.0, "ambient": data.get("t2")}
                    self._note_defrost_start()
                    self._store.async_delay_save(self._storage_payload, 1)
                if self._defrost is not None:
                    self._defrost["seconds"] += dt_s
                    if self._defrost["ambient"] is None:
                        self._defrost["ambient"] = data.get("t2")
            elif self._defrost is not None:
                d = self._defrost
                self._defrost = None
                self._last_defrost = {
                    "at": dt_util.utcnow().isoformat(),
                    "duration": round(d["seconds"] / 60.0, 1),
                    "ambient": d["ambient"],
                }
                self._store.async_delay_save(self._storage_payload, 1)
            self._was_defrosting = defrosting

        last = self._last_defrost
        data["defrosts_today"] = self._daily["defrosts"]
        data["defrosts_yesterday"] = self._daily["defrosts_yesterday"]
        data["last_defrost"] = (
            dt_util.parse_datetime(last["at"]) if last.get("at") else None
        )
        data["last_defrost_duration"] = last.get("duration")
        data["last_defrost_ambient"] = last.get("ambient")
        data["last_defrost_interval"] = self._last_defrost_interval
        n = self._daily.get("defrost_interval_n", 0)
        data["defrost_interval_today"] = (
            round(self._daily.get("defrost_interval_s", 0.0) / n / 60.0, 1) if n else None
        )

    def _note_defrost_start(self) -> None:
        """Measure the interval from the previous defrost start to this one.

        Wall clock, start to start, so standby time counts: that is what an
        owner sees as "how often does it defrost". The interval goes into the
        mean of the day this defrost started on.
        """
        now = dt_util.utcnow()
        previous = (
            dt_util.parse_datetime(self._last_defrost_start)
            if self._last_defrost_start
            else None
        )
        self._last_defrost_start = now.isoformat()
        if previous is None:
            return
        seconds = (now - previous).total_seconds()
        if seconds <= 0:
            # A clock step backwards; no honest interval to report.
            return
        self._last_defrost_interval = round(seconds / 60.0, 1)
        self._daily["defrost_interval_s"] = self._daily.get("defrost_interval_s", 0.0) + seconds
        self._daily["defrost_interval_n"] = self._daily.get("defrost_interval_n", 0) + 1

    def _track_flow(self, data: dict) -> None:
        """Count restricted-flow episodes in a rolling window.

        An episode starts on the first poll where the compressor runs outside
        defrost and DHW with the pump at RESTRICTED_FLOW_PWM or more and the
        flow at RESTRICTED_FLOW_MAX or less, and lasts until that stops being
        true. A poll where any of the inputs did not read neither starts nor
        ends one: unknown is not a change.
        """
        state = data.get("operational_state")
        freq = data.get("compressor")
        pwm = data.get("y3")
        flow = data.get("flow")
        now = time.monotonic()
        if None not in (state, freq, pwm, flow):
            restricted = (
                bool(freq)
                and state not in (STATE_DEFROST, STATE_DHW)
                and pwm >= RESTRICTED_FLOW_PWM - READING_TOLERANCE
                and flow <= RESTRICTED_FLOW_MAX + READING_TOLERANCE
            )
            if restricted and not self._in_flow_episode:
                self._flow_episodes.append(now)
            self._in_flow_episode = restricted
        cutoff = now - RESTRICTED_FLOW_WINDOW_S
        while self._flow_episodes and self._flow_episodes[0] < cutoff:
            self._flow_episodes.popleft()
        count = len(self._flow_episodes)
        # Hysteresis: on at RESTRICTED_FLOW_EPISODES, off only once the window
        # holds no episode at all. Replayed on the 27-11 and 29-11 events, a
        # plain threshold flipped on and off every minute or two as single
        # episodes aged out while the circuit was still closed.
        if count >= RESTRICTED_FLOW_EPISODES:
            self._flow_restricted = True
        elif count == 0:
            self._flow_restricted = False
        data["restricted_flow_episodes"] = count
        data["restricted_flow"] = self._flow_restricted

    def _track_eev(self, data: dict) -> None:
        """Judge whether the main EEV is stuck while superheat is low.

        data["eev_unchanged_s"] is how long the valve has held its position;
        data["eev_stuck"] is True when it has held still for EEV_STUCK_SECONDS
        with the compressor running outside defrost and suction superheat
        under LOW_SUCTION_SUPERHEAT_THRESHOLD, None when an input did not read.
        """
        now = time.monotonic()
        eev = data.get("eev_step")
        if eev is not None and eev != self._eev_value:
            self._eev_value = eev
            self._eev_moved_at = now
        unchanged = (
            now - self._eev_moved_at
            if self._eev_moved_at is not None and eev is not None
            else None
        )
        data["eev_unchanged_s"] = round(unchanged) if unchanged is not None else None

        freq = data.get("compressor")
        state = data.get("operational_state")
        sh = data.get("suction_superheat")
        if None in (freq, state, unchanged):
            # Unknown is not a change: keep the verdict, report unknown.
            data["eev_stuck"] = None
            return
        if not freq or state == STATE_DEFROST or unchanged < EEV_STUCK_SECONDS:
            # Stopped, defrosting, or the valve moved: that ends it.
            self._eev_stuck = False
        elif sh is not None and sh < LOW_SUCTION_SUPERHEAT_THRESHOLD:
            self._eev_stuck = True
        elif sh is None and not self._eev_stuck:
            data["eev_stuck"] = None
            return
        # Superheat bouncing back over the threshold does not clear it: the
        # finding is about the valve, and the replay of 27-11 showed the
        # superheat crossing 2 K every minute while the valve sat at 50.
        data["eev_stuck"] = self._eev_stuck

    def _check_safety(self, data: dict) -> None:
        """Judge the hard floors and the inverter alarm, and keep the notices in step.

        data["safety_breaches"] lists the registers that are in breach after the
        debounce; the Safety Floor Breach sensor reads it whether or not the
        Repairs notices are switched on. A register that did not read keeps
        whatever it showed before: unknown is not all clear.
        """
        active, unknown = safety.evaluate(data, time.monotonic(), self._below_since)
        self._breached = (self._breached & unknown) | set(active)
        data["safety_breaches"] = sorted(
            issue_id.removeprefix("floor_")
            for issue_id in self._breached
            if issue_id.startswith("floor_")
        )
        self._sync_issues(active)

    def _sync_issues(self, active: dict) -> None:
        """Create, update or delete the Repairs notices."""
        enabled = self.option(CONF_SAFETY_REPAIRS, True)
        first = not self._issues_synced
        self._issues_synced = True
        for issue_id in safety.ISSUE_IDS:
            full_id = f"{self.entry.entry_id}_{issue_id}"
            breach = active.get(issue_id) if enabled else None
            if breach is not None:
                marker = (breach.value, breach.floor)
                # Only touch the registry when something changed: this runs
                # every poll, and the value only moves when someone writes it.
                if self._issues_active.get(issue_id) != marker:
                    placeholders = {}
                    if breach.value is not None:
                        placeholders = {
                            "value": f"{breach.value:g}",
                            "floor": f"{breach.floor:g}",
                            "unit": breach.unit,
                        }
                    ir.async_create_issue(
                        self.hass,
                        DOMAIN,
                        full_id,
                        is_fixable=False,
                        severity=ir.IssueSeverity(breach.severity),
                        translation_key=issue_id,
                        translation_placeholders=placeholders,
                        learn_more_url=SAFETY_LEARN_MORE_URL,
                    )
                    self._issues_active[issue_id] = marker
            elif enabled and issue_id in self._breached:
                # Did not read this poll; leave the notice as it is.
                continue
            elif issue_id in self._issues_active or first:
                ir.async_delete_issue(self.hass, DOMAIN, full_id)
                self._issues_active.pop(issue_id, None)

    def _add_setpoints(self, data: dict) -> None:
        """Publish the active setpoint, its deviation and the restart thresholds.

        The unit regulates on the water inlet, not the outlet: a stopped unit
        restarts once the return crosses ST01 + ST03 (cooling) or ST02 - ST04
        (heating), and a DHW cycle once the tank drops under ST09 - ST10. The
        deviation is measured minus target, so negative in heating means the
        water is still below where it should be.
        """
        dhw = data.get("operational_state") == STATE_DHW
        cooling = data.get("mode") == 1

        def _diff(a, b, sign=1):
            return round(a + sign * b, 1) if a is not None and b is not None else None

        if dhw:
            target = data.get("st09")
            measured = data.get("b4")
        elif cooling:
            target = data.get("st01")
            measured = data.get("b1")
        else:
            target = data.get("st02")
            measured = data.get("b1")
        data["active_setpoint"] = target
        data["setpoint_deviation"] = _diff(measured, target, -1)
        data["restart_threshold"] = (
            _diff(data.get("st01"), data.get("st03"))
            if cooling
            else _diff(data.get("st02"), data.get("st04"), -1)
        )
        data["dhw_restart_threshold"] = _diff(data.get("st09"), data.get("st10"), -1)
        # ST21 has no register (see CONF_DHW_WATER_LIMIT): the configured value.
        data["dhw_water_limit"] = float(self.option(CONF_DHW_WATER_LIMIT, DEFAULT_DHW_WATER_LIMIT))

    def _track_cycle(self, data: dict, dt_s: float) -> None:
        """Accumulate per-cycle statistics, and freeze them when it ends.

        A "cycle" is one uninterrupted run of the compressor. While it runs,
        the readings that matter for judging the machine are summed here;
        when it stops, they are turned into the Last Cycle sensors.

        Suction superheat is only counted while running, which is the same
        gate the sensor itself applies: with the compressor stopped the
        register keeps reporting but the value means nothing.
        """
        freq = data.get("compressor")
        running = bool(freq)

        if running:
            if self._cycle is None:
                self._cycle = {
                    "seconds": 0.0,
                    "sh_sum": 0.0,
                    "sh_n": 0,
                    "sh_low_n": 0,
                    "sh_min": None,
                    "peak_discharge": None,
                    "peak_hp": None,
                    "tank_start": data.get("b4"),
                    "thermal_kj": 0.0,
                    "elec_kj": 0.0,
                    "peak_evi": None,
                    "evi_openings": 0,
                    "evi_open": None,
                    "eev_stuck_s": 0.0,
                    "freq_sum": 0.0,
                    "freq_s": 0.0,
                    "freq_peak": None,
                    "min_freq_s": 0.0,
                    "min_freq_known_s": 0.0,
                }
            c = self._cycle
            c["seconds"] += dt_s
            # A cycle restored from an older storage file lacks these.
            c.setdefault("peak_evi", None)
            c.setdefault("evi_openings", 0)
            c.setdefault("evi_open", None)
            c.setdefault("eev_stuck_s", 0.0)
            c.setdefault("freq_sum", 0.0)
            c.setdefault("freq_s", 0.0)
            c.setdefault("freq_peak", None)
            c.setdefault("min_freq_s", 0.0)
            c.setdefault("min_freq_known_s", 0.0)

            # Modulation. A defrost is not modulation (the unit forces the
            # compressor), so those seconds stay out. The floor the unit is
            # sitting on depends on what it is doing: CM18 for hot water, CM13
            # for cooling, CM16 for heating. Within 1 Hz of it counts as "at
            # minimum"; if that setting did not read, the poll is left out of
            # that percentage rather than counted as not-at-minimum.
            state = data.get("operational_state")
            if state != STATE_DEFROST and dt_s > 0:
                c["freq_sum"] += freq * dt_s
                c["freq_s"] += dt_s
                if c["freq_peak"] is None or freq > c["freq_peak"]:
                    c["freq_peak"] = freq
                floor_key = (
                    "cm18" if state == STATE_DHW
                    else "cm13" if state == STATE_COOLING
                    else "cm16"
                )
                floor = data.get(floor_key)
                if floor is not None:
                    c["min_freq_known_s"] += dt_s
                    if freq <= floor + 1.0:
                        c["min_freq_s"] += dt_s

            evi = data.get("unit_counter_ir27")
            if evi is not None:
                if c["peak_evi"] is None or evi > c["peak_evi"]:
                    c["peak_evi"] = evi
                # Between bursts the valve sits "armed" at 1-5 steps and
                # flickers there; counting every 0 -> 1 made 30 openings out
                # of 9 real bursts on 2026-12-01. So it counts as open from
                # EVI_OPEN_STEPS and as closed again at EVI_CLOSED_STEPS or
                # less; in between it keeps its previous state.
                if evi >= EVI_OPEN_STEPS:
                    is_open = True
                elif evi <= EVI_CLOSED_STEPS:
                    is_open = False
                else:
                    is_open = c["evi_open"] if c["evi_open"] is not None else False
                # An opening is closed -> open. The first reading of a cycle
                # only sets the reference: a valve already open at the start
                # opened in the previous cycle.
                if is_open and c["evi_open"] is False:
                    c["evi_openings"] += 1
                c["evi_open"] = is_open
            if data.get("eev_stuck"):
                c["eev_stuck_s"] += dt_s

            sh = data.get("suction_superheat")
            if sh is not None:
                c["sh_sum"] += sh
                c["sh_n"] += 1
                if sh < LOW_SUCTION_SUPERHEAT_THRESHOLD:
                    c["sh_low_n"] += 1
                if c["sh_min"] is None or sh < c["sh_min"]:
                    c["sh_min"] = sh

            for key, src in (("peak_discharge", "t3"), ("peak_hp", "b7")):
                v = data.get(src)
                if v is not None and (c[key] is None or v > c[key]):
                    c[key] = v

            thermal = data.get("thermal_power")
            if thermal is not None:
                c["thermal_kj"] += abs(thermal) * dt_s
            elec = data.get("compressor_power")
            if elec is not None:
                c["elec_kj"] += elec * dt_s

            if c["tank_start"] is None:
                c["tank_start"] = data.get("b4")

        elif self._cycle is not None:
            # Compressor just stopped: freeze the summary.
            c = self._cycle
            self._cycle = None
            # Ignore blips too short to mean anything (anti-short-cycle
            # retries produce 1-2 minute runs that would otherwise swamp
            # the averages with tail-only data).
            if c["seconds"] >= MIN_CYCLE_SECONDS and c["sh_n"]:
                tank_end = data.get("b4")
                rise = None
                if tank_end is not None and c["tank_start"] is not None:
                    rise = round(tank_end - c["tank_start"], 1)
                cop = None
                if c["elec_kj"] > 0:
                    ratio = c["thermal_kj"] / c["elec_kj"]
                    if 0 < ratio <= 15:
                        cop = round(ratio, 2)
                self._last_cycle = {
                    "duration": round(c["seconds"] / 60.0, 1),
                    "mean_superheat": round(c["sh_sum"] / c["sh_n"], 2),
                    "low_superheat_pct": round(100.0 * c["sh_low_n"] / c["sh_n"], 1),
                    "min_superheat": round(c["sh_min"], 1),
                    "peak_discharge": c["peak_discharge"],
                    "peak_high_pressure": c["peak_hp"],
                    "tank_rise": rise,
                    "cop": cop,
                    "peak_evi": c.get("peak_evi"),
                    "evi_openings": c.get("evi_openings", 0),
                    "eev_stuck_minutes": round(c.get("eev_stuck_s", 0.0) / 60.0, 1),
                    "mean_frequency": (
                        round(c["freq_sum"] / c["freq_s"], 1) if c.get("freq_s") else None
                    ),
                    "peak_frequency": c.get("freq_peak"),
                    "time_at_min_frequency": (
                        round(100.0 * c["min_freq_s"] / c["min_freq_known_s"], 1)
                        if c.get("min_freq_known_s")
                        else None
                    ),
                }
                self._store.async_delay_save(self._storage_payload, 1)

        for key, value in self._last_cycle.items():
            data[f"cycle_{key}"] = value

    def _track_dhw_run(self, data: dict, dt_s: float) -> None:
        """Accumulate one DHW run and freeze its summary when it ends.

        A run starts when the operating state becomes DHW and ends when it is
        anything other than DHW or Defrost: a defrost in the middle of a DHW
        run is a pause, not the end. The pause counts in the duration but not
        in the energy or the peaks, which describe heating the tank.

        An unreadable state changes nothing, like everywhere else: unknown is
        not "stopped".
        """
        state = data.get("operational_state")
        run = self._dhw_run
        limit = float(self.option(CONF_DHW_PRESSURE_LIMIT, DEFAULT_DHW_PRESSURE_LIMIT))

        if state == STATE_DHW or (state == STATE_DEFROST and run is not None):
            if run is None:
                run = self._dhw_run = {
                    "seconds": 0.0,
                    "tank_start": data.get("b4"),
                    "thermal_kj": 0.0,
                    "elec_kj": 0.0,
                    "peak_hp": None,
                    "peak_discharge": None,
                    "above_s": 0.0,
                }
            run["seconds"] += dt_s
            if state == STATE_DHW:
                if run["tank_start"] is None:
                    run["tank_start"] = data.get("b4")
                thermal = data.get("thermal_power")
                elec = data.get("compressor_power")
                if data.get("compressor"):
                    if thermal is not None:
                        run["thermal_kj"] += abs(thermal) * dt_s
                    if elec is not None:
                        run["elec_kj"] += elec * dt_s
                hp = data.get("b7")
                if hp is not None:
                    if run["peak_hp"] is None or hp > run["peak_hp"]:
                        run["peak_hp"] = hp
                    if hp > limit + READING_TOLERANCE:
                        run["above_s"] += dt_s
                discharge = data.get("t3")
                if discharge is not None and (
                    run["peak_discharge"] is None or discharge > run["peak_discharge"]
                ):
                    run["peak_discharge"] = discharge

        elif state is not None and run is not None:
            self._dhw_run = None
            if run["seconds"] >= DHW_RUN_MIN_SECONDS:
                cop = None
                if run["elec_kj"] > 0:
                    ratio = run["thermal_kj"] / run["elec_kj"]
                    if 0 < ratio <= 15:
                        cop = round(ratio, 2)
                self._last_dhw_run = {
                    "duration": round(run["seconds"] / 60.0, 1),
                    "tank_start": run["tank_start"],
                    "tank_end": data.get("b4"),
                    "energy": round(run["elec_kj"] / 3600.0, 2),
                    "heat": round(run["thermal_kj"] / 3600.0, 2),
                    "cop": cop,
                    "peak_high_pressure": run["peak_hp"],
                    "peak_discharge": run["peak_discharge"],
                    "above_pressure_limit": round(run["above_s"] / 60.0, 1),
                    "end": dt_util.utcnow().isoformat(),
                }
            self._store.async_delay_save(self._storage_payload, 1)

        for key, value in self._last_dhw_run.items():
            if key == "end":
                value = dt_util.parse_datetime(value) if value else None
            data[f"dhw_run_{key}"] = value

    async def async_raw_dump(self) -> dict[str, Any]:
        """Read RAW_DUMP_RANGES unscaled, for the diagnostics download.

        Read-only, under the same lock as the poll. A block that answers with
        an error is listed with that error and the rest carries on; a broken
        connection ends the dump with what was read so far.
        """
        names = {1: "coils", 2: "discrete_inputs", 3: "holding_registers", 4: "input_registers"}
        out: dict[str, Any] = {}
        async with self._modbus_lock:
            try:
                client = await self._async_get_client()
            except Exception as err:  # noqa: BLE001 - report, never raise
                return {"error": str(err)}
            funcs = {
                1: client.read_coils,
                2: client.read_discrete_inputs,
                3: client.read_holding_registers,
                4: client.read_input_registers,
            }
            for function_code, first, count in RAW_DUMP_RANGES:
                bits = function_code in (1, 2)
                step = MAX_BITS_PER_READ if bits else MAX_REGISTERS_PER_READ
                read_func = funcs[function_code]
                values: dict[int, int] = {}
                errors: list[str] = []
                addr, end = first, first + count
                broken = False
                while addr < end:
                    n = min(step, end - addr)
                    try:
                        result = await self.hass.async_add_executor_job(
                            lambda a=addr, c=n: read_func(address=a, count=c, device_id=self.device_id)
                        )
                    except Exception as err:  # noqa: BLE001 - report, never raise
                        errors.append(f"{addr}-{addr + n - 1}: {err}")
                        await self._async_drop_client()
                        broken = True
                        break
                    if result.isError():
                        errors.append(f"{addr}-{addr + n - 1}: {result}")
                    else:
                        raw = result.bits if bits else result.registers
                        for i in range(n):
                            values[addr + i] = int(raw[i])
                    addr += n
                out[names[function_code]] = {
                    "first": first,
                    "count": count,
                    "values": [{"address": a, "raw": values.get(a)} for a in range(first, end)],
                    "errors": errors,
                }
                if broken:
                    break
        return out

    def force_slow_read(self) -> None:
        """Make the next poll re-read the slow (holding-register) group.

        Called after any write and by the Refresh Data button, so a changed
        setpoint shows up at once instead of on the next slow cadence.
        """
        self._slow_read_due = True

    async def api_write_register(self, address: int, value: int, device_id: int) -> None:
        """Write a single holding register."""
        async with self._modbus_lock:
            client = await self._async_get_client()
            try:
                result = await self.hass.async_add_executor_job(
                    lambda: client.write_register(address=address, value=value, device_id=device_id)
                )
            except Exception as e:
                await self._async_drop_client()
                raise UpdateFailed(f"Error writing register {address}: {e}")
            if result.isError():
                _LOGGER.error("Failed to write register %s: %s", address, result)
                raise UpdateFailed("Failed to write register")
        # Holding registers are on the slow cadence, so without this the UI
        # would keep showing the old setpoint for up to a minute after a write.
        self.force_slow_read()

    async def write_coil(self, address: int, value: bool, device_id: int) -> None:
        """Write a single coil."""
        async with self._modbus_lock:
            client = await self._async_get_client()
            try:
                result = await self.hass.async_add_executor_job(
                    lambda: client.write_coil(address=address, value=value, device_id=device_id)
                )
            except Exception as e:
                await self._async_drop_client()
                raise UpdateFailed(f"Error writing coil {address}: {e}")
            if result.isError():
                _LOGGER.error(f"Failed to write coil {address}: {result}")
                raise UpdateFailed("Failed to write coil")
