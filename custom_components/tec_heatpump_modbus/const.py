"""Constants for the TEC Heat Pump Modbus integration."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.button import ButtonEntityDescription
from homeassistant.components.number import NumberDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory

DOMAIN = "tec_heatpump_modbus"

CONF_NAME = "name"
CONF_DEVICE_ID = "device_id"
CONF_DELAY = "delay"
CONF_TIMEOUT = "timeout"
# Options: whether the climate and water_heater entities may write setpoints.
# Both default to on. Turn the climate one off when something else already
# drives ST02/ST01 (a weather-curve automation, for instance): a thermostat
# card slider would otherwise be overwritten within minutes and confuse.
CONF_CLIMATE_WRITES = "climate_writes"
CONF_WATER_HEATER_WRITES = "water_heater_writes"
# Option: raise Repairs notices when a safety floor is crossed (default on).
CONF_SAFETY_REPAIRS = "safety_repairs"
# Option: ST21, the water-temperature ceiling during DHW (panel screen F20). It has
# no Modbus address (HR 100 was taken for it until 2026-12-02, when ST21 moved
# 58 -> 56 on the panel and HR 100 stayed at 58.0), so the user enters it here.
# Default is the factory value from the QRS07/QRS11 manual.
CONF_DHW_WATER_LIMIT = "dhw_water_limit"
DEFAULT_DHW_WATER_LIMIT = 55.0
# Option: the high pressure counted against in the Last DHW Run summary (bar).
# Only reported, never acted on. 33 bar is the "danger" line this unit's own
# safety notes use; other models and refrigerants will want another value.
CONF_DHW_PRESSURE_LIMIT = "dhw_pressure_limit"
DEFAULT_DHW_PRESSURE_LIMIT = 33.0

# Default values
DEFAULT_NAME = "TEC Heat Pump"
DEFAULT_PORT = 502
DEFAULT_DEVICE_ID = 9
DEFAULT_DELAY = 5
DEFAULT_TIMEOUT = 5

UNIT_STATE_MAPPING = { 1: "Heating", 2: "Cooling", 3: "Antifreeze", 4: "Defrost", 5: "Standby", 6: "Off", 7: "Starting", 8: "On", 9: "DHW" }
BINARY_STATE_MAPPING = { 1: "On", 0: "Off" }
# HR 1. Read-only over Modbus; the mode itself is set on the PGDX panel at
# manufacturer level (unit must be OFF). Exposed so automations can tell heating
# season from cooling season without a trip to the panel.
# Named "Season Mode" rather than "Operating Mode" on purpose: it reads Cooling all
# summer regardless of what the unit is doing, and sitting next to an Operating
# State of Standby that was read as "it is cooling right now".
MODE_MAPPING = { 0: "Heating", 1: "Cooling" }
BUTTONS: tuple[ButtonEntityDescription, ...] = (
    ButtonEntityDescription(
        key="refresh_data",
        translation_key="refresh_data",
        name="Refresh Data",
        icon="mdi:refresh",
    ),
)

# Modbus Function Codes:
# Function 1: Read Coils (read/write, 1 bit)
# Function 2: Read Discrete Inputs (read-only, 1 bit)
# Function 3: Read Holding Registers (read/write, 16 bit)
# Function 4: Read Input Registers (read-only, 16 bit)
#
# Note: "scale" multiplies raw Modbus value to get display value (e.g. 0.1 means raw 213 -> 21.3°C).
#       Writes apply the inverse: display value / scale -> raw (21.3 -> 213).
# Note: "min_value" and "max_value" are RAW register values from TEC documentation;
#       number entities convert them to display units (min_value * scale).

NUMBERS = [
    # Holding Registers (writable) - Function 3
    { "unique_id": "st01", "translation_key": "st01", "name": "Cooling Setpoint", "address": 61, "data_type": "int16", "min_value": 0, "max_value": 600, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st02", "translation_key": "st02", "name": "Heating Setpoint", "address": 62, "data_type": "int16", "min_value": 0, "max_value": 600, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st03", "translation_key": "st03", "name": "Cooling dT", "address": 63, "data_type": "int16", "min_value": 10, "max_value": 100, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st04", "translation_key": "st04", "name": "Heating dT", "address": 64, "data_type": "int16", "min_value": 10, "max_value": 100, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st06", "translation_key": "st06", "name": "Heating Curve Slope", "address": 65, "data_type": "int16", "min_value": 0, "max_value": 30, "unit": None, "device_class": None, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st07", "translation_key": "st07", "name": "Aux Heat Start Ambient", "address": 66, "data_type": "int16", "min_value": -100, "max_value": 200, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st08", "translation_key": "st08", "name": "Cooling Curve Slope", "address": 67, "data_type": "int16", "min_value": 0, "max_value": 30, "unit": None, "device_class": None, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st09", "translation_key": "st09", "name": "DHW Setpoint", "address": 79, "data_type": "int16", "min_value": 0, "max_value": 800, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st10", "translation_key": "st10", "name": "DHW Hysteresis", "address": 80, "data_type": "int16", "min_value": 10, "max_value": 100, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st11", "translation_key": "st11", "name": "Cooling Setpoint Min", "address": 68, "data_type": "int16", "min_value": 0, "max_value": 600, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st12", "translation_key": "st12", "name": "Cooling Setpoint Max", "address": 69, "data_type": "int16", "min_value": 0, "max_value": 600, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st13", "translation_key": "st13", "name": "Heating Setpoint Min", "address": 70, "data_type": "int16", "min_value": 0, "max_value": 800, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st14", "translation_key": "st14", "name": "Heating Setpoint Max", "address": 71, "data_type": "int16", "min_value": 0, "max_value": 800, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st15", "translation_key": "st15", "name": "DHW Setpoint Min", "address": 72, "data_type": "int16", "min_value": 0, "max_value": 800, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st16", "translation_key": "st16", "name": "DHW Setpoint Max", "address": 73, "data_type": "int16", "min_value": 0, "max_value": 800, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st17", "translation_key": "st17", "name": "SG Heating Offset", "address": 74, "data_type": "int16", "min_value": 10, "max_value": 100, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st18", "translation_key": "st18", "name": "SG DHW Offset", "address": 75, "data_type": "int16", "min_value": 10, "max_value": 100, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "st33", "translation_key": "st33", "name": "DHW Circ Pump Off Time", "address": 77, "data_type": "int16", "min_value": 0, "max_value": 180, "unit": "min", "device_class": NumberDeviceClass.DURATION, "writable": True, "function": 3, "scale": 1 },
    { "unique_id": "st34", "translation_key": "st34", "name": "DHW Circ Pump Run Time", "address": 78, "data_type": "int16", "min_value": 0, "max_value": 180, "unit": "min", "device_class": NumberDeviceClass.DURATION, "writable": True, "function": 3, "scale": 1 },
    { "unique_id": "room_temperature_setting", "translation_key": "room_temperature_setting", "name": "Room Setpoint", "address": 9, "data_type": "int16", "min_value": 0, "max_value": 500, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },

    # Compressor frequency limits (writable, Function 3)
    { "unique_id": "cm14", "translation_key": "cm14", "name": "Heating Rated Freq", "address": 115, "data_type": "int16", "min_value": 30, "max_value": 90, "unit": "Hz", "device_class": NumberDeviceClass.FREQUENCY, "writable": True, "function": 3, "scale": 1 },
    { "unique_id": "cm15", "translation_key": "cm15", "name": "Heating Max Freq", "address": 116, "data_type": "int16", "min_value": 30, "max_value": 95, "unit": "Hz", "device_class": NumberDeviceClass.FREQUENCY, "writable": True, "function": 3, "scale": 1 },
    # The supplier manual's own Min./Max. columns for CM17/CM18 are internally
    # contradictory (CM17's default of 90 sits above its own claimed max of 80;
    # CM18's default of 20 sits below its own claimed min of 30 - see
    # REGISTERS.md, checked 2026-08-29). This unit shipped with CM17=95, which
    # the controller accepted without complaint. Bounds here deliberately
    # follow the device (30..95 / 20..60), not the manual's table.
    { "unique_id": "cm17", "translation_key": "cm17", "name": "DHW Max Freq", "address": 117, "data_type": "int16", "min_value": 30, "max_value": 95, "unit": "Hz", "device_class": NumberDeviceClass.FREQUENCY, "writable": True, "function": 3, "scale": 1 },
    { "unique_id": "cm18", "translation_key": "cm18", "name": "DHW Min Freq", "address": 118, "data_type": "int16", "min_value": 20, "max_value": 60, "unit": "Hz", "device_class": NumberDeviceClass.FREQUENCY, "writable": True, "function": 3, "scale": 1 },
    # Factory floor (per manual) is 20 Hz; kept at the factory value rather than
    # the empirically-tuned practical floor of 30 Hz (see SAFETY.md/memory.md) -
    # deliberate choice, not an oversight.
    { "unique_id": "cm16", "translation_key": "cm16", "name": "Heating Min Freq", "address": 121, "data_type": "int16", "min_value": 20, "max_value": 60, "unit": "Hz", "device_class": NumberDeviceClass.FREQUENCY, "writable": True, "function": 3, "scale": 1 },

    # Indoor pump parameters (writable, Function 3)
    { "unique_id": "ev03", "translation_key": "ev03", "name": "Pump Target dT (Cooling)", "address": 18, "data_type": "int16", "min_value": 10, "max_value": 100, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "ev04", "translation_key": "ev04", "name": "Pump Target dT (Heating)", "address": 19, "data_type": "int16", "min_value": 10, "max_value": 100, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "ev05", "translation_key": "ev05", "name": "Pump Max Speed", "address": 20, "data_type": "int16", "min_value": 200, "max_value": 1000, "unit": "%", "device_class": None, "writable": True, "function": 3, "scale": 0.1 },
    # Factory floor (per manual) is 0%; kept at the factory value rather than
    # the empirically-tuned hard floor of 23% (see SAFETY.md/memory.md) -
    # deliberate choice, not an oversight.
    { "unique_id": "ev06", "translation_key": "ev06", "name": "Pump Min Speed", "address": 21, "data_type": "int16", "min_value": 0, "max_value": 500, "unit": "%", "device_class": None, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "ev07", "translation_key": "ev07", "name": "Pump Min Flow Alarm", "address": 22, "data_type": "int16", "min_value": 0, "max_value": 50, "unit": "m³/h", "device_class": None, "writable": True, "function": 3, "scale": 0.1 },

    # Cooling-mode compressor frequency limits (writable, Function 3).
    # Addresses confirmed in REGISTERS.md; bounds from the supplier manual's
    # factory table (internally consistent for this trio, unlike CM17/CM18).
    { "unique_id": "cm11", "translation_key": "cm11", "name": "Cooling Rated Freq", "address": 113, "data_type": "int16", "min_value": 20, "max_value": 100, "unit": "Hz", "device_class": NumberDeviceClass.FREQUENCY, "writable": True, "function": 3, "scale": 1 },
    { "unique_id": "cm12", "translation_key": "cm12", "name": "Cooling Max Freq", "address": 114, "data_type": "int16", "min_value": 20, "max_value": 100, "unit": "Hz", "device_class": NumberDeviceClass.FREQUENCY, "writable": True, "function": 3, "scale": 1 },
    { "unique_id": "cm13", "translation_key": "cm13", "name": "Cooling Min Freq", "address": 122, "data_type": "int16", "min_value": 20, "max_value": 100, "unit": "Hz", "device_class": NumberDeviceClass.FREQUENCY, "writable": True, "function": 3, "scale": 1 },

    # Outdoor fan control (writable, Function 3). CN02/CN03 already back the
    # fan_speed sensor's scale derivation (see that sensor's comment); exposed
    # here as their own entities for the first time.
    { "unique_id": "cn01", "translation_key": "cn01", "name": "Fan Max Speed", "address": 7, "data_type": "int16", "min_value": 10, "max_value": 100, "unit": "V", "device_class": NumberDeviceClass.VOLTAGE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "cn02", "translation_key": "cn02", "name": "Fan Min Speed", "address": 8, "data_type": "int16", "min_value": 10, "max_value": 100, "unit": "V", "device_class": NumberDeviceClass.VOLTAGE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "cn03", "translation_key": "cn03", "name": "Fan Max Speed Limit", "address": 110, "data_type": "int16", "min_value": 100, "max_value": 1000, "unit": "V", "device_class": NumberDeviceClass.VOLTAGE, "writable": True, "function": 3, "scale": 0.01 },
    { "unique_id": "cn21", "translation_key": "cn21", "name": "Fan Max RPM", "address": 125, "data_type": "int16", "min_value": 0, "max_value": 9999, "unit": "rpm", "device_class": None, "writable": True, "function": 3, "scale": 1 },
    { "unique_id": "cn22", "translation_key": "cn22", "name": "Fan Min RPM", "address": 126, "data_type": "int16", "min_value": 0, "max_value": 9999, "unit": "rpm", "device_class": None, "writable": True, "function": 3, "scale": 1 },

    # Defrost tuning (writable, Function 3). Addresses and bounds from the
    # supplier manual's service-parameter table; previously entirely absent
    # from this integration.
    { "unique_id": "df02", "translation_key": "df02", "name": "Defrost Start Evap Temp", "address": 34, "data_type": "int16", "min_value": -100, "max_value": 100, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "df03", "translation_key": "df03", "name": "Defrost Ext Setpoint", "address": 35, "data_type": "int16", "min_value": 30, "max_value": 200, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "df04", "translation_key": "df04", "name": "Defrost Temp Diff", "address": 36, "data_type": "int16", "min_value": 80, "max_value": 200, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "df05", "translation_key": "df05", "name": "Defrost Start Delay", "address": 37, "data_type": "int16", "min_value": 1, "max_value": 1000, "unit": "s", "device_class": NumberDeviceClass.DURATION, "writable": True, "function": 3, "scale": 1 },
    { "unique_id": "df06", "translation_key": "df06", "name": "Defrost Min Interval", "address": 38, "data_type": "int16", "min_value": 15, "max_value": 90, "unit": "min", "device_class": NumberDeviceClass.DURATION, "writable": True, "function": 3, "scale": 1 },
    { "unique_id": "df09", "translation_key": "df09", "name": "Defrost End Temp", "address": 39, "data_type": "int16", "min_value": 50, "max_value": 600, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "df10", "translation_key": "df10", "name": "Defrost Max Duration", "address": 40, "data_type": "int16", "min_value": 1, "max_value": 1000, "unit": "s", "device_class": NumberDeviceClass.DURATION, "writable": True, "function": 3, "scale": 1 },
    { "unique_id": "df13", "translation_key": "df13", "name": "Defrost Fan Start Temp", "address": 41, "data_type": "int16", "min_value": 50, "max_value": 600, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "df15", "translation_key": "df15", "name": "Defrost Heater Ext Setpoint", "address": 42, "data_type": "int16", "min_value": -100, "max_value": 100, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "df16", "translation_key": "df16", "name": "Defrost Forced Interval", "address": 43, "data_type": "int16", "min_value": 60, "max_value": 180, "unit": "min", "device_class": NumberDeviceClass.DURATION, "writable": True, "function": 3, "scale": 1 },

    # Anti-freeze protection (writable, Function 3). Addresses confirmed in
    # REGISTERS.md; the supplier manual describes these only in prose (no
    # factory min/max table), so bounds here are a conservative estimate
    # around the current tuned values rather than a manufacturer figure.
    { "unique_id": "sf06", "translation_key": "sf06", "name": "Anti-Freeze Ext Start Setpoint", "address": 28, "data_type": "int16", "min_value": -200, "max_value": 200, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "sf08", "translation_key": "sf08", "name": "Anti-Freeze Temp Setpoint", "address": 30, "data_type": "int16", "min_value": 0, "max_value": 200, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },
    { "unique_id": "sf09", "translation_key": "sf09", "name": "Anti-Freeze Temp Diff", "address": 31, "data_type": "int16", "min_value": 10, "max_value": 100, "unit": "°C", "device_class": NumberDeviceClass.TEMPERATURE, "writable": True, "function": 3, "scale": 0.1 },

    # DHW anti-legionella interval and pump-flow alarm delay (writable,
    # Function 3). Addresses confirmed in REGISTERS.md.
    { "unique_id": "st26", "translation_key": "st26", "name": "DHW Anti-Legionella Interval", "address": 76, "data_type": "int16", "min_value": 0, "max_value": 1000, "unit": "h", "device_class": NumberDeviceClass.DURATION, "writable": True, "function": 3, "scale": 1 },
    { "unique_id": "ar04", "translation_key": "ar04", "name": "Pump Flow Alarm Delay", "address": 46, "data_type": "int16", "min_value": 1, "max_value": 120, "unit": "s", "device_class": NumberDeviceClass.DURATION, "writable": True, "function": 3, "scale": 1 },
]

SENSORS = [
    # Input Registers (read-only) - Function 4
    { "unique_id": "b1", "translation_key": "b1", "name": "Water Inlet", "address": 1, "data_type": "int16", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "b2", "translation_key": "b2", "name": "Water Outlet", "address": 2, "data_type": "int16", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "t2", "translation_key": "t2", "name": "Ambient", "address": 3, "data_type": "int16", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "t4", "translation_key": "t4", "name": "Suction", "address": 4, "data_type": "int16", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "t3", "translation_key": "t3", "name": "Discharge", "address": 5, "data_type": "int16", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "b6", "translation_key": "b6", "name": "Low Pressure", "address": 6, "data_type": "int16", "unit": "bar", "device_class": SensorDeviceClass.PRESSURE, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "b7", "translation_key": "b7", "name": "High Pressure", "address": 7, "data_type": "int16", "unit": "bar", "device_class": SensorDeviceClass.PRESSURE, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "flow", "translation_key": "flow", "name": "Water Flow", "address": 8, "data_type": "int16", "unit": "m³/h", "device_class": None, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    # A 2026 TEC Modbus address-list PDF claims IR9 is "Evap_Temp" (evaporating
    # temperature), not room temperature. Tested 2026-09-22 with the compressor
    # at 55 Hz full load during a forced DHW cycle: stayed 0 throughout, which a
    # real evaporating temperature could not do. That PDF's register map does
    # not match this unit — see the disproved entries below.
    #
    # IR9 is filled only by a room probe wired to the unit's own controller.
    # Without one it reads exactly 0, which would show as a real 0.0 °C room
    # (GitHub issue #29: a wireless thermostat does not report here either; it
    # only switches a heat-demand contact). "zero_as_unknown" reports that as
    # unknown. A real room at exactly 0.0 °C is not a case worth keeping.
    { "unique_id": "room_temperature", "translation_key": "room_temperature", "name": "Room Temperature", "address": 9, "data_type": "int16", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT, "zero_as_unknown": True },
    { "unique_id": "compressor", "translation_key": "compressor", "name": "Compressor Frequency", "address": 13, "data_type": "int16", "unit": "Hz", "device_class": SensorDeviceClass.FREQUENCY, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "y3", "translation_key": "y3", "name": "Pump PWM", "address": 14, "data_type": "int16", "unit": "%", "device_class": None, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "b4", "translation_key": "b4", "name": "DHW Tank", "address": 17, "data_type": "int16", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "operating_hours", "translation_key": "operating_hours", "name": "Operating Hours", "address": 18, "data_type": "int16", "unit": "h", "device_class": SensorDeviceClass.DURATION, "function": 4, "state_class": SensorStateClass.TOTAL },
    { "unique_id": "mode", "translation_key": "mode", "name": "Season Mode", "address": 1, "data_type": "int16", "function": 3, "value_map": MODE_MAPPING, "device_class": SensorDeviceClass.ENUM, "state_class": None },
    { "unique_id": "operational_state", "translation_key": "operational_state", "name": "Operating State", "address": 20, "data_type": "int16", "function": 4, "value_map": UNIT_STATE_MAPPING, "device_class": SensorDeviceClass.ENUM, "state_class": None },
    { "unique_id": "compressor_power", "translation_key": "compressor_power", "name": "Compressor Power", "address": 26, "data_type": "int16", "unit": "kW", "device_class": SensorDeviceClass.POWER, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    # Compressor current — finer resolution (0.1 A ≈ 23 W) than the power
    # register (0.1 kW), which is what makes the refined power estimate possible.
    { "unique_id": "comp_current_motor", "translation_key": "comp_current_motor", "name": "Compressor Current (Motor)", "address": 24, "data_type": "int16", "unit": "A", "device_class": SensorDeviceClass.CURRENT, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "comp_current_ac", "translation_key": "comp_current_ac", "name": "Compressor Current (AC)", "address": 25, "data_type": "int16", "unit": "A", "device_class": SensorDeviceClass.CURRENT, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    # Requested compressor speed (PID output). Differs from the actual speed
    # whenever the firmware throttles for pressure or discharge protection —
    # comparing the two makes that intervention visible.
    # Refrigerant circuit diagnostics. Superheat is a temperature DIFFERENCE, so it
    # deliberately carries no device_class: with SensorDeviceClass.TEMPERATURE, Home
    # Assistant would treat 3.5 K as an absolute temperature and convert it to -269.65 C
    # on installations configured in Celsius.
    # IR 15 = EC fan speed in volts. Shipped in 2026.08.04 as "Pump Speed Feedback",
    # which was wrong; corrected here after watching a full cycle instead of only
    # standby.
    #
    # It does not track the pump. On 2026-08-29 the pump ramped 23 -> 90% at 04:29:37
    # while IR 15 stayed 0; it rose to 280 at 04:31:38, seven seconds before the
    # compressor started, and dropped back to 0 at 05:36:43 the instant the compressor
    # stopped - a full minute before the pump stopped at 05:37:37. That is the fan's
    # duty cycle, not the pump's.
    #
    # The scale follows from the range. Values ran 280..325 and the floor is exactly
    # CN02 (HR 8, minimum fan speed) = 2.8 V, with CN01 (HR 7, maximum) = 3.7 V well
    # above the peak. So it is volts at scale 0.01, and 0 whenever the fan is off.
    { "unique_id": "fan_speed", "translation_key": "fan_speed", "name": "Fan Speed", "address": 15, "data_type": "int16", "unit": "V", "device_class": SensorDeviceClass.VOLTAGE, "function": 4, "scale": 0.01, "state_class": SensorStateClass.MEASUREMENT },
    # HR 100: reads 58.0 and does not move. Long taken for ST21 (the DHW water
    # ceiling), disproven 2026-12-02: ST21 set 58 -> 56 on panel F20 and HR 100 stayed
    # 58.0; AR03 (HR 45) set 58.0 -> 57.9 the same evening, HR 100 stayed too. Best
    # guess ST61 "high temp setting" (RS04 manual, default 58), unconfirmed. Kept under
    # its old unique_id so the history survives; the DHW limit itself is now an option
    # (CONF_DHW_WATER_LIMIT).
    { "unique_id": "st21", "translation_key": "st21", "name": "HR 100 High Temp Setting", "address": 100, "data_type": "int16", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "function": 3, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "eev_step", "translation_key": "eev_step", "name": "EEV Position", "address": 11, "data_type": "int16", "unit": "steps", "device_class": None, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },
    # Both superheat registers carry "requires_compressor": with the compressor
    # stopped they keep reporting, but the number means nothing - suction superheat
    # drifts to around -4.8 K in standby. Reporting it anyway invites exactly the
    # wrong conclusion: on 2026-08-30 an unfiltered read of one DHW cycle gave 45%
    # of samples below 2.0 K with a minimum of -5.6 K, where the same cycle filtered
    # on a running compressor gave 6% and +0.2 K. A factor seven, in the alarming
    # direction. So the sensor reports unknown instead, and every graph, statistic
    # and automation gets it right without anyone having to know this.
    { "unique_id": "suction_superheat", "translation_key": "suction_superheat", "name": "Suction Superheat", "address": 12, "data_type": "int16", "unit": "K", "device_class": None, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT, "requires_compressor": True },
    { "unique_id": "discharge_superheat", "translation_key": "discharge_superheat", "name": "Discharge Superheat", "address": 28, "data_type": "int16", "unit": "K", "device_class": None, "function": 4, "scale": 0.1, "state_class": SensorStateClass.MEASUREMENT, "requires_compressor": True },
    { "unique_id": "freq_requested", "translation_key": "freq_requested", "name": "Compressor Frequency Requested", "address": 29, "data_type": "int16", "unit": "Hz", "device_class": SensorDeviceClass.FREQUENCY, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },

    # Calculated sensors — derived in the coordinator from the readings above,
    # no Modbus register of their own.
    # Thermal power: water flow (m³/h) x dT (K) x 1.163 kWh/(m³·K).
    # Positive = heating the water, negative = cooling (extraction).
    { "unique_id": "thermal_power", "translation_key": "thermal_power", "name": "Thermal Power", "unit": "kW", "device_class": SensorDeviceClass.POWER, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },
    # Live COP: |thermal power| / compressor electrical power. Only while the
    # compressor draws >= 0.5 kW (power register resolution is 0.1 kW);
    # otherwise unknown.
    { "unique_id": "cop", "translation_key": "cop", "name": "COP", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },
    # Energy-weighted average COP over the past hour — averages the register
    # quantization noise away, so it is also meaningful at low loads.
    { "unique_id": "cop_1h", "translation_key": "cop_1h", "name": "COP (1h Average)", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },
    # Energy-weighted COP since local midnight, from the persistent counters.
    { "unique_id": "cop_daily", "translation_key": "cop_daily", "name": "COP (Today)", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },

    # Discharge pressure over suction pressure. It is what actually sets the
    # discharge temperature, so it explains the peaks the other sensors only
    # show you after the fact. Cheap to publish and otherwise a sum you end up
    # doing in your head every time you read a cycle back.
    { "unique_id": "compression_ratio", "translation_key": "compression_ratio", "name": "Compression Ratio", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },

    # --- Compressor starts and runtime per day ------------------------------
    # The headline health figures for any heat pump, and the ones this machine
    # could never actually be asked for: judging it has always meant pulling
    # recorder history and counting transitions by hand.
    #
    # Unlike the cycle summary below, short runs count. An anti-short-cycle
    # retry is not a cycle worth averaging, but it is absolutely a start worth
    # counting.
    { "unique_id": "starts_today", "translation_key": "starts_today", "name": "Compressor Starts Today", "unit": None, "device_class": None, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    { "unique_id": "runtime_today", "translation_key": "runtime_today", "name": "Compressor Runtime Today", "unit": "min", "device_class": SensorDeviceClass.DURATION, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    # Yesterday's totals, frozen at local midnight. Today's count says little
    # at nine in the morning; the comparison is what makes it readable, and
    # the rollover has to be detected anyway.
    { "unique_id": "starts_yesterday", "translation_key": "starts_yesterday", "name": "Compressor Starts Yesterday", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },
    { "unique_id": "runtime_yesterday", "translation_key": "runtime_yesterday", "name": "Compressor Runtime Yesterday", "unit": "min", "device_class": SensorDeviceClass.DURATION, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },

    # --- Electric heater runtime --------------------------------------------
    # Counts the minutes the DHW element (DI 36, "DHW E-Heater") was on. Minutes
    # and not kWh on purpose: the element's rating is not readable over Modbus
    # and differs per install, so any kWh figure would be a guess. Multiply by
    # your own element rating if you want energy. This is what makes the cost of
    # a boost above ST20 visible: the element runs at COP 1, the compressor at 3-4.
    { "unique_id": "heater_runtime_today", "translation_key": "heater_runtime_today", "name": "DHW E-Heater Runtime Today", "unit": "min", "device_class": SensorDeviceClass.DURATION, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    { "unique_id": "heater_runtime_yesterday", "translation_key": "heater_runtime_yesterday", "name": "DHW E-Heater Runtime Yesterday", "unit": "min", "device_class": SensorDeviceClass.DURATION, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },

    # --- Hot tank (legionella hygiene) ----------------------------------------
    # The last time the DHW tank sensor read HOT_TANK_THRESHOLD or more, and how
    # many days ago that was. The tank sensor sits in the upper zone, so this is
    # a proxy for a pasteurising run, not proof that the whole tank got there.
    # Persisted, so a restart does not make a recent run look like never.
    { "unique_id": "last_hot_tank", "translation_key": "last_hot_tank", "name": "Last Hot Tank", "unit": None, "device_class": SensorDeviceClass.TIMESTAMP, "state_class": None, "calculated": True },
    { "unique_id": "days_since_hot_tank", "translation_key": "days_since_hot_tank", "name": "Days Since Hot Tank", "unit": "d", "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },

    # --- Lifetime COP -----------------------------------------------------------
    # Thermal over electrical energy since the counters began. Compressor power
    # only, like the daily COP: the pump, the controller and the DHW element are
    # not in the register, so this is the compressor COP and reads optimistic
    # against a whole-system figure.
    { "unique_id": "cop_total", "translation_key": "cop_total", "name": "COP (Total)", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },

    # --- Energy split: space heating against hot water ----------------------
    # The counters above put every kilowatt-hour on one heap. These split them
    # by what the compressor was doing: operating state 9 is DHW, everything
    # else (heating, starting, antifreeze) is the house. Until 2026.12.03
    # cooling and defrost landed in the space bucket too. Since 2026.12.04 they
    # have their own pairs below, because defrost is the one that distorted the
    # space COP: the unit pulls heat OUT of the water to melt the evaporator,
    # and |thermal| counted that as delivered heat while the compressor drew
    # full power. Cooling pairs read zero for most of the year; that is the
    # price of an honest space-heating COP.
    #
    # The lifetime counters are TOTAL_INCREASING, so the Energy dashboard can
    # do its own per-day and per-month sums from them. The two COP figures are
    # since local midnight, like COP (Today), and are what finally answers the
    # question the single daily COP could not: whether a mediocre day was the
    # heating or the hot water.
    { "unique_id": "space_thermal_energy", "translation_key": "space_thermal_energy", "name": "Space Heating Thermal Energy", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    { "unique_id": "space_compressor_energy", "translation_key": "space_compressor_energy", "name": "Space Heating Compressor Energy", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    { "unique_id": "dhw_thermal_energy", "translation_key": "dhw_thermal_energy", "name": "DHW Thermal Energy", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    { "unique_id": "dhw_compressor_energy", "translation_key": "dhw_compressor_energy", "name": "DHW Compressor Energy", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    { "unique_id": "cop_space_daily", "translation_key": "cop_space_daily", "name": "COP Space Heating (Today)", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },
    { "unique_id": "cop_dhw_daily", "translation_key": "cop_dhw_daily", "name": "COP DHW (Today)", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },

    # --- Energy split: cooling and defrost (2026.12.04) -------------------------
    # Thermal here is |heat| moved through the water: delivered cold for
    # cooling, heat TAKEN from the water for defrost. Defrost has no COP of its
    # own (it is a cost, not a product); Defrost Energy (Today) is that cost.
    { "unique_id": "cooling_thermal_energy", "translation_key": "cooling_thermal_energy", "name": "Cooling Thermal Energy", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    { "unique_id": "cooling_compressor_energy", "translation_key": "cooling_compressor_energy", "name": "Cooling Compressor Energy", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    { "unique_id": "defrost_thermal_energy", "translation_key": "defrost_thermal_energy", "name": "Defrost Thermal Energy", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    { "unique_id": "defrost_compressor_energy", "translation_key": "defrost_compressor_energy", "name": "Defrost Compressor Energy", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    { "unique_id": "cop_cooling_daily", "translation_key": "cop_cooling_daily", "name": "COP Cooling (Today)", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },
    { "unique_id": "defrost_energy_today", "translation_key": "defrost_energy_today", "name": "Defrost Energy (Today)", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },

    # --- Defrost --------------------------------------------------------------
    # Operating state 4 has been read since the first release and never
    # counted. The DF02-DF16 block is writable, so you can tune defrost; these
    # are what let you tell whether the tuning did anything. A defrost is one
    # uninterrupted stretch of state 4; the ambient is sampled at its start,
    # which is the figure the DF parameters are expressed against.
    { "unique_id": "defrosts_today", "translation_key": "defrosts_today", "name": "Defrosts Today", "unit": None, "device_class": None, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    { "unique_id": "defrosts_yesterday", "translation_key": "defrosts_yesterday", "name": "Defrosts Yesterday", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },
    { "unique_id": "last_defrost", "translation_key": "last_defrost", "name": "Last Defrost", "unit": None, "device_class": SensorDeviceClass.TIMESTAMP, "state_class": None, "calculated": True },
    { "unique_id": "last_defrost_duration", "translation_key": "last_defrost_duration", "name": "Last Defrost Duration", "unit": "min", "device_class": SensorDeviceClass.DURATION, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "last_defrost_ambient", "translation_key": "last_defrost_ambient", "name": "Last Defrost Ambient", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    # Wall-clock time between the starts of the last two defrosts, and the mean
    # of those intervals for defrosts that started today. At the same ambient a
    # shorter interval means faster icing: on 29/30-11 it was about 50 min at a
    # flat 75 Hz and 85-100 min in part load.
    { "unique_id": "last_defrost_interval", "translation_key": "last_defrost_interval", "name": "Last Defrost Interval", "unit": "min", "device_class": SensorDeviceClass.DURATION, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "defrost_interval_today", "translation_key": "defrost_interval_today", "name": "Mean Defrost Interval Today", "unit": "min", "device_class": SensorDeviceClass.DURATION, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },

    # --- Active setpoint and restart thresholds -------------------------------
    # What the unit is aiming at right now, in one number: ST09 during DHW,
    # otherwise ST01 or ST02 by season mode. The IR19 "Tar_Temp" the PDF
    # promised reads 0 on this unit; this is that sensor done by hand.
    #
    # The restart thresholds are where the real confusion lives. The unit
    # regulates on the water INLET (return), not the outlet, and restarts only
    # once the return crosses setpoint plus or minus its dT: ST01 + ST03 in
    # cooling, ST02 - ST04 in heating, and the tank below ST09 - ST10 for DHW.
    # Confirmed live for cooling on 2026-08-04, when ST01 + ST03 had drifted
    # above the return and the unit sat in Standby until ST03 was lowered.
    # The heating case is the mirror image and still to be confirmed on a
    # real heating cycle. A Standby that will not end is almost always one of
    # these two numbers sitting on the wrong side of the water.
    { "unique_id": "active_setpoint", "translation_key": "active_setpoint", "name": "Active Setpoint", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },
    { "unique_id": "setpoint_deviation", "translation_key": "setpoint_deviation", "name": "Setpoint Deviation", "unit": "K", "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True },
    { "unique_id": "restart_threshold", "translation_key": "restart_threshold", "name": "Space Restart Threshold", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "dhw_restart_threshold", "translation_key": "dhw_restart_threshold", "name": "DHW Restart Threshold", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },

    # --- Last completed compressor cycle -----------------------------------
    # Frozen when the compressor stops, held until the next cycle ends, and
    # persisted across restarts. Judging this machine has always meant pulling
    # history and recomputing exactly these figures by hand; the coordinator
    # already sees them go past.
    #
    # Runs shorter than MIN_CYCLE_SECONDS are skipped: against the ST21 water
    # ceiling the firmware produces 1-2 minute retries that are all tail, and
    # summarising those would drag every average down without describing a
    # real cycle.
    { "unique_id": "cycle_duration", "translation_key": "cycle_duration", "name": "Last Cycle Duration", "unit": "min", "device_class": SensorDeviceClass.DURATION, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "cycle_mean_superheat", "translation_key": "cycle_mean_superheat", "name": "Last Cycle Mean Suction Superheat", "unit": "K", "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "cycle_low_superheat_pct", "translation_key": "cycle_low_superheat_pct", "name": "Last Cycle Low Superheat Time", "unit": "%", "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "cycle_min_superheat", "translation_key": "cycle_min_superheat", "name": "Last Cycle Min Suction Superheat", "unit": "K", "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "cycle_peak_discharge", "translation_key": "cycle_peak_discharge", "name": "Last Cycle Peak Discharge", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "cycle_peak_high_pressure", "translation_key": "cycle_peak_high_pressure", "name": "Last Cycle Peak High Pressure", "unit": "bar", "device_class": SensorDeviceClass.PRESSURE, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "cycle_tank_rise", "translation_key": "cycle_tank_rise", "name": "Last Cycle Tank Rise", "unit": "K", "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "cycle_cop", "translation_key": "cycle_cop", "name": "Last Cycle COP", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    # The EVI valve's widest opening in the cycle and how often it opened from
    # fully closed. A valve that opens once and settles is one thing; one that
    # opens again every nine minutes through a DHW run is hunting (29-11).
    { "unique_id": "cycle_peak_evi", "translation_key": "cycle_peak_evi", "name": "Last Cycle Peak EVI Valve", "unit": "steps", "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "cycle_evi_openings", "translation_key": "cycle_evi_openings", "name": "Last Cycle EVI Openings", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    # Minutes of the cycle the main EEV sat still with low superheat (see the
    # EEV Stuck With Low Superheat binary sensor).
    { "unique_id": "cycle_eev_stuck_minutes", "translation_key": "cycle_eev_stuck_minutes", "name": "Last Cycle EEV Stuck Time", "unit": "min", "device_class": SensorDeviceClass.DURATION, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    # Modulation of the last cycle, without defrost seconds. Mean and peak
    # frequency say how hard the compressor worked; time at minimum says how
    # much of the run it sat on the floor set by CM16 (heating), CM18 (DHW) or
    # CM13 (cooling), the number that separates a unit that modulates smoothly
    # from one that runs flat out or idles at the bottom.
    { "unique_id": "cycle_mean_frequency", "translation_key": "cycle_mean_frequency", "name": "Last Cycle Mean Frequency", "unit": "Hz", "device_class": SensorDeviceClass.FREQUENCY, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "cycle_peak_frequency", "translation_key": "cycle_peak_frequency", "name": "Last Cycle Peak Frequency", "unit": "Hz", "device_class": SensorDeviceClass.FREQUENCY, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "cycle_time_at_min_frequency", "translation_key": "cycle_time_at_min_frequency", "name": "Last Cycle Time At Min Frequency", "unit": "%", "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    # One DHW run, from operating state DHW until it is anything other than
    # DHW or Defrost (a defrost mid-run is a pause). A compressor cycle often
    # mixes heating and DHW, so the tank gets its own summary: how fast it
    # heated, what it cost, and how high pressure and discharge got at the
    # end, which is where a hot tank pushes them (35.6 bar on 2026-12-10).
    { "unique_id": "dhw_run_duration", "translation_key": "dhw_run_duration", "name": "Last DHW Run Duration", "unit": "min", "device_class": SensorDeviceClass.DURATION, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "dhw_run_tank_start", "translation_key": "dhw_run_tank_start", "name": "Last DHW Run Tank Start", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "dhw_run_tank_end", "translation_key": "dhw_run_tank_end", "name": "Last DHW Run Tank End", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "dhw_run_energy", "translation_key": "dhw_run_energy", "name": "Last DHW Run Energy", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": None, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "dhw_run_heat", "translation_key": "dhw_run_heat", "name": "Last DHW Run Heat", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": None, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "dhw_run_cop", "translation_key": "dhw_run_cop", "name": "Last DHW Run COP", "unit": None, "device_class": None, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "dhw_run_peak_high_pressure", "translation_key": "dhw_run_peak_high_pressure", "name": "Last DHW Run Peak High Pressure", "unit": "bar", "device_class": SensorDeviceClass.PRESSURE, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "dhw_run_peak_discharge", "translation_key": "dhw_run_peak_discharge", "name": "Last DHW Run Peak Discharge", "unit": "°C", "device_class": SensorDeviceClass.TEMPERATURE, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "dhw_run_above_pressure_limit", "translation_key": "dhw_run_above_pressure_limit", "name": "Last DHW Run Time Above Pressure Limit", "unit": "min", "device_class": SensorDeviceClass.DURATION, "state_class": SensorStateClass.MEASUREMENT, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    { "unique_id": "dhw_run_end", "translation_key": "dhw_run_end", "name": "Last DHW Run End", "unit": None, "device_class": SensorDeviceClass.TIMESTAMP, "state_class": None, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    # Polls that failed once and succeeded after a reconnect (see
    # POLL_RETRY_DELAY_S). Not a fault by itself; a rising count is.
    { "unique_id": "poll_retries_today", "translation_key": "poll_retries_today", "name": "Poll Retries Today", "unit": None, "device_class": None, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    # Cumulative energy counters (persist across restarts). Thermal counts
    # |heat| delivered to the water (heating and cooling both add).
    { "unique_id": "thermal_energy", "translation_key": "thermal_energy", "name": "Thermal Energy", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    { "unique_id": "compressor_energy", "translation_key": "compressor_energy", "name": "Compressor Energy", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "state_class": SensorStateClass.TOTAL_INCREASING, "calculated": True },
    # IR 22 and IR 23 are the unit's own energy totals, confirmed 2026-08-21 by
    # comparing their steps against energy integrated independently over the same
    # 77-minute DHW cycle: +41 / +11 steps against 4.81 / 1.34 kWh, giving 3.73
    # against 3.59. At scale 1 the electrical counter would claim 11 kWh where 1.34
    # was measured, so the scale is 0.1 kWh per step.
    #
    # Two caveats that matter for how these are used:
    #   * They update roughly every 20 minutes of compressor runtime, not
    #     continuously. That cycle's last 19 minutes were still unbooked half an
    #     hour later. Never read them over a short window.
    #   * 16 bits at 0.1 kWh wraps every 6553.5 kWh, so the absolute readings are
    #     not lifetime totals. TOTAL_INCREASING handles a wrap as a meter reset,
    #     which is the behaviour we want.
    { "unique_id": "unit_thermal_energy", "translation_key": "unit_thermal_energy", "name": "Unit Thermal Energy Total", "address": 22, "data_type": "uint16", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "function": 4, "scale": 0.1, "state_class": SensorStateClass.TOTAL_INCREASING },
    { "unique_id": "unit_electrical_energy", "translation_key": "unit_electrical_energy", "name": "Unit Electrical Energy Total", "address": 23, "data_type": "uint16", "unit": "kWh", "device_class": SensorDeviceClass.ENERGY, "function": 4, "scale": 0.1, "state_class": SensorStateClass.TOTAL_INCREASING },
    # Still unidentified. IR 16 held 52041 for an hour and a half of full load, so
    # it is not a counter - more likely a fixed code. The 2026 TEC Modbus
    # address-list PDF calls it "Version" (a fixed program-version code), which a
    # constant value is at least consistent with.
    { "unique_id": "unit_counter_ir16", "translation_key": "unit_counter_ir16", "name": "Unit Counter IR16", "address": 16, "data_type": "uint16", "device_class": None, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },
    # IR 27 is the EVI (vapour-injection) expansion valve, EEV2, in steps.
    # Identified 2026-11-27 by laying its history over the discharge
    # temperature: it rises from 0 to a peak and back within about three
    # minutes at every EVI burst (discharge 95 -> 73-80 C), peaks of 56-73 steps
    # in DHW and 90-99 in heating, and stays 0 outside the bursts. The older
    # "sawtooth" reading was the same valve opening in short bursts. The
    # unique_id keeps its old name so the recorded history stays attached.
    { "unique_id": "unit_counter_ir27", "translation_key": "evi_valve_position", "name": "EVI Valve Position", "address": 27, "data_type": "uint16", "unit": "steps", "device_class": None, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },

    # Unconfirmed registers from the 2026 TEC Modbus address-list PDF. Each one
    # was tested 2026-09-22 by forcing a DHW cycle (raised ST09 to trigger a
    # run) and reading it both at compressor start and at 55 Hz full load; all
    # stayed 0 throughout, which disproves the PDF's claim for that address on
    # this unit (a live discharge temp, tank temp and compressor frequency
    # confirmed the unit really was running hard during the second read). Kept
    # here, disabled by default, only so the raw value stays visible in case a
    # firmware update or a longer observation window ever explains one of them.
    #   IR19 "Tar_Temp"            - PDF: current active setpoint. Read 0 while
    #                                 the real active target (ST09) was 54.0 C.
    #   IR30 "IPM_Temp"             - PDF: driver board temperature. Read 0 at
    #                                 55 Hz, where a real driver-board sensor
    #                                 should read well above ambient.
    #   IR32/IR33 "Fan_Speed_1/2"   - PDF: outdoor fan RPM. Read 0 rpm at 55 Hz
    #                                 full load, where the fan is certainly
    #                                 spinning.
    #   IR36/IR37 "COP_Total/6_Min" - PDF: the unit's own COP counters. Read
    #                                 0.0 during an active, measurable DHW
    #                                 cycle.
    #   IR47 "RT_Temp" (2nd copy)   - PDF: duplicate of IR1. Read 0 while IR1
    #                                 itself read 21.1 C at the same instant.
    #   IR48 (status bitfield)     - PDF: bit0 Comp/bit1 Pump/bit2 Fan among
    #                                 others. Read all-zero while the compressor,
    #                                 pump and fan were all confirmed running.
    { "unique_id": "unknown_ir19", "translation_key": "unknown_ir19", "name": "Unknown IR19 (PDF: Tar_Temp)", "address": 19, "data_type": "int16", "device_class": None, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "unknown_ir30", "translation_key": "unknown_ir30", "name": "Unknown IR30 (PDF: IPM_Temp)", "address": 30, "data_type": "int16", "device_class": None, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "unknown_ir32", "translation_key": "unknown_ir32", "name": "Unknown IR32 (PDF: Fan_Speed_1)", "address": 32, "data_type": "uint16", "device_class": None, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "unknown_ir33", "translation_key": "unknown_ir33", "name": "Unknown IR33 (PDF: Fan_Speed_2)", "address": 33, "data_type": "uint16", "device_class": None, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "unknown_ir36", "translation_key": "unknown_ir36", "name": "Unknown IR36 (PDF: COP_Total)", "address": 36, "data_type": "int16", "device_class": None, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "unknown_ir37", "translation_key": "unknown_ir37", "name": "Unknown IR37 (PDF: COP_6_Min)", "address": 37, "data_type": "int16", "device_class": None, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "unknown_ir47", "translation_key": "unknown_ir47", "name": "Unknown IR47 (PDF: RT_Temp dup)", "address": 47, "data_type": "int16", "device_class": None, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },
    { "unique_id": "unknown_ir48", "translation_key": "unknown_ir48", "name": "Unknown IR48 (PDF: status bitfield)", "address": 48, "data_type": "uint16", "device_class": None, "function": 4, "scale": 1, "state_class": SensorStateClass.MEASUREMENT },

    # Discrete Inputs (read-only) - Function 2
    { "unique_id": "secondary_pump", "translation_key": "secondary_pump", "name": "Secondary Pump", "address": 25, "data_type": "bool", "function": 2, "value_map": BINARY_STATE_MAPPING, "device_class": None, "state_class": None },
    { "unique_id": "primary_pump", "translation_key": "primary_pump", "name": "Primary Pump", "address": 27, "data_type": "bool", "function": 2, "value_map": BINARY_STATE_MAPPING, "device_class": None, "state_class": None },
    { "unique_id": "no4", "translation_key": "no4", "name": "AC Heater", "address": 32, "data_type": "bool", "function": 2, "value_map": BINARY_STATE_MAPPING, "device_class": None, "state_class": None },
    { "unique_id": "d07", "translation_key": "d07", "name": "Crankcase Heater", "address": 33, "data_type": "bool", "function": 2, "value_map": BINARY_STATE_MAPPING, "device_class": None, "state_class": None },
    { "unique_id": "no1", "translation_key": "no1", "name": "DHW Circ Pump", "address": 34, "data_type": "bool", "function": 2, "value_map": BINARY_STATE_MAPPING, "device_class": None, "state_class": None },
    { "unique_id": "no8", "translation_key": "no8", "name": "DHW E-Heater", "address": 36, "data_type": "bool", "function": 2, "value_map": BINARY_STATE_MAPPING, "device_class": None, "state_class": None },
    # Mirrors coil 1 (the AC master enable): it appeared the moment coil 1 went
    # TRUE again at 09:30:17 on 2026-08-21 and was absent for the whole period the
    # DHW blockade held DI4 off. Exposed so an automation writing that coil can
    # confirm the unit actually acted on it.
    { "unique_id": "di31", "translation_key": "di31", "name": "AC Enable Status", "address": 31, "data_type": "bool", "function": 2, "value_map": BINARY_STATE_MAPPING, "device_class": None, "state_class": None },
    { "unique_id": "no6", "translation_key": "no6", "name": "Gas Boiler", "address": 39, "data_type": "bool", "function": 2, "value_map": BINARY_STATE_MAPPING, "device_class": None, "state_class": None }
]

# Alarm bits (Discrete Inputs) exposed as binary sensors with
# device_class "problem" so they surface as real alarms in the UI,
# in notifications and in voice assistants.
# "delay_on" (seconds): the bit must stay set this long before the sensor
# reports a problem. The outlet-temperature alarms briefly trip when the
# three-way valve switches back from the DHW circuit and the sensor still
# sees hot tank water — a transient of well under a minute that is not a
# fault. Without this, every DHW cycle would fire a false alarm.
BINARY_SENSORS = [
    { "unique_id": "al01", "translation_key": "al01", "name": "Low Pressure Alarm", "address": 1, "data_type": "bool", "function": 2, "device_class": BinarySensorDeviceClass.PROBLEM },
    { "unique_id": "al02", "translation_key": "al02", "name": "High Pressure Alarm", "address": 2, "data_type": "bool", "function": 2, "device_class": BinarySensorDeviceClass.PROBLEM },
    { "unique_id": "al03", "translation_key": "al03", "name": "Low Outlet Temp Alarm", "address": 3, "data_type": "bool", "function": 2, "device_class": BinarySensorDeviceClass.PROBLEM, "delay_on": 120 },
    { "unique_id": "al05", "translation_key": "al05", "name": "High Outlet Temp Alarm", "address": 5, "data_type": "bool", "function": 2, "device_class": BinarySensorDeviceClass.PROBLEM, "delay_on": 120 },
    { "unique_id": "al17", "translation_key": "al17", "name": "Low Flow Alarm", "address": 6, "data_type": "bool", "function": 2, "device_class": BinarySensorDeviceClass.PROBLEM },
    { "unique_id": "al18", "translation_key": "al18", "name": "LP Alarm Count Exceeded", "address": 7, "data_type": "bool", "function": 2, "device_class": BinarySensorDeviceClass.PROBLEM },
    { "unique_id": "al19", "translation_key": "al19", "name": "HP Alarm Count Exceeded", "address": 8, "data_type": "bool", "function": 2, "device_class": BinarySensorDeviceClass.PROBLEM },
    # Latched inverter/IGBT failure alarm. Observed live on an RS07V/LF
    # during a real IGBT trip (stays 1 until the alarm is reset on the
    # panel or the unit is power-cycled).
    { "unique_id": "al_inv", "translation_key": "al_inv", "name": "Inverter Alarm", "address": 83, "data_type": "bool", "function": 2, "device_class": BinarySensorDeviceClass.PROBLEM },
    # Derived, not a register: the pump is being commanded but no water is moving.
    #
    # The unit's own AL17 covers this at its own threshold (EV07 x 0.8 for 5 s), but
    # EV07 defaults low and the alarm clears the moment flow creeps back over the
    # line, so a pump that is barely moving water never latches anything. This one
    # watches the pair directly and holds for a minute before it complains.
    #
    # Why it matters: below roughly 23% PWM the pump can stop moving water while the
    # controller still believes it is running. With the compressor on, no circulation
    # means no chiller-side flow to carry heat away from the inverter. That is the
    # documented contributor to this unit's 2026-05-13 IGBT trip.
    #
    # Threshold: 0.3 m³/h sits well under the 0.6-0.7 measured at the 23% floor and
    # well over the 0.0 seen with the pump off, so it separates "barely turning" from
    # "not moving water at all" without guessing at intermediate values.
    { "unique_id": "pump_flow_fault", "translation_key": "pump_flow_fault", "name": "Pump Flow Fault", "device_class": BinarySensorDeviceClass.PROBLEM, "calculated": True, "delay_on": 60 },
    # Derived: suction superheat has stayed too low for too long while running.
    #
    # Superheat near zero means the refrigerant leaving the evaporator is not fully
    # evaporated, so liquid is reaching the compressor. That dilutes the oil and in
    # the extreme causes slugging. Brief dips are ordinary valve regulation; a
    # sustained low reading is not.
    #
    # The threshold pair is empirical, and the obvious settings do not work. Two
    # minutes under 2.0 K was reached only after 3 minutes under 1.5 K never fired
    # at all, despite a 273-second dip to -0.2 K: the value oscillates and keeps
    # bouncing briefly back over 1.5, so "continuously below 1.5" is never true.
    # At 2 min / 2.0 K that dip does fire and an 81-second one does not, which is
    # the sensitivity we want.
    #
    # No compressor condition is needed here: the superheat sensor itself reports
    # unknown when the compressor is stopped (see "requires_compressor" above), and
    # unknown is not below the threshold.
    { "unique_id": "low_suction_superheat", "translation_key": "low_suction_superheat", "name": "Low Suction Superheat", "device_class": BinarySensorDeviceClass.PROBLEM, "calculated": True, "delay_on": 120 },
    # Derived, and NOT a problem: the DHW cycle is being held back by the water
    # temperature limit rather than by the tank setpoint.
    #
    # This is the single most confusing thing this unit does. A DHW cycle does not
    # end when the tank reaches ST09; it ends when the outlet reaches ST21 (58.0 C
    # here). Above that the compressor stops, waits out its minimum-off time,
    # retries, hits the same ceiling, and the electric heater fills the pauses. To
    # an owner it looks like unexplained short cycling well below setpoint.
    #
    # Measured 2026-08-30: three stops in one boost, all at an outlet of 58.0-58.1
    # against ST21 = 58.0, with the tank at 53.5 and a setpoint of 58. Watching
    # this sensor next to DHW Tank explains the whole pattern at a glance.
    #
    # Deliberately no device_class: this is normal, designed behaviour, not a fault.
    # The 0.5 K margin catches the approach rather than only the exact hit.
    { "unique_id": "dhw_water_limited", "translation_key": "dhw_water_limited", "name": "DHW Limited By Water Temp", "device_class": None, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    # Derived: the compressor started RAPID_RESTART_COUNT or more times within
    # the last RAPID_RESTART_WINDOW_S. Short cycling is the thing this machine is
    # tuned against, and the daily start count only shows it after the fact. Holds
    # nothing across a Home Assistant restart: the window is thirty minutes.
    { "unique_id": "rapid_restarts", "translation_key": "rapid_restarts", "name": "Rapid Compressor Restarts", "device_class": BinarySensorDeviceClass.PROBLEM, "calculated": True },
    # Derived: the water circuit is restricted - the pump is pushed hard but the
    # flow stays at the minimum, again and again.
    #
    # Built from the event of 2026-11-29 06:04: with the bedroom groups closed
    # for winter, the last open upstairs zone closed and shut the whole upstairs
    # manifold. Flow fell to 0.7-0.8 m3/h, the pump PID hunted between 64 and
    # 90 % every 30-60 s, the differential bypass valve opened, the return
    # jumped 5 K in 6 minutes and the compressor sat 84 minutes at 30 Hz with
    # superheat under 1 K. None of the unit's own alarms fired: flow never fell
    # below the AL17 threshold.
    #
    # Signature: at 80 % PWM or more an open circuit here moves 1.1 m3/h or more
    # (defrost, start-up, DHW); on 29-11 it moved 0.7-0.8. A single such poll can
    # be the flow meter lagging a pump step, so it takes RESTRICTED_FLOW_EPISODES
    # separate episodes within RESTRICTED_FLOW_WINDOW_S. Defrost and DHW are
    # excluded. The thresholds are this installation's; another system may
    # need others.
    { "unique_id": "restricted_flow", "translation_key": "restricted_flow", "name": "Restricted Water Flow", "device_class": BinarySensorDeviceClass.PROBLEM, "calculated": True },
    # Derived: the main EEV has not moved for EEV_STUCK_SECONDS while suction
    # superheat stays under LOW_SUCTION_SUPERHEAT_THRESHOLD.
    #
    # A regulating valve moves a few steps a minute. On 29-11 (06:20-07:34) and
    # 30-11 (02:50-03:20) it parked at exactly 100 steps for 30-74 minutes with
    # superheat 0.1-0.8 K: low superheat should close the valve, and it did not.
    # Possibly an undocumented lock position; either way it is worth seeing
    # every time it happens. Defrost is excluded: the valve is parked fully open
    # there on purpose.
    { "unique_id": "eev_stuck_low_superheat", "translation_key": "eev_stuck_low_superheat", "name": "EEV Stuck With Low Superheat", "device_class": BinarySensorDeviceClass.PROBLEM, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
    # Derived: one of the empirical hard floors below has been crossed for the
    # debounce period. The same condition raises a Repairs notice; this sensor
    # is what an automation can hang a push notification on, because Repairs
    # are passive.
    { "unique_id": "safety_floor_breach", "translation_key": "safety_floor_breach", "name": "Safety Floor Breach", "device_class": BinarySensorDeviceClass.PROBLEM, "calculated": True, "entity_category": EntityCategory.DIAGNOSTIC },
]

# Empirical hard floors (SAFETY.md), confirmed on an RS07V/LF. Below them the
# unit misbehaves in ways that can end in an IGBT trip (AL143, 2026-05-13):
#   EV06 below 23 %  - the pump can stall without the controller noticing
#   CM16 below 30 Hz - heating compressor stops protectively (28 and 29 Hz stop
#                      at once, stepwise test 2026-05-16); under SG override it
#                      becomes IGBT stress instead
#   CM13 below 30 Hz - same pattern in cooling (2026-05-24)
# The number entities deliberately keep the factory ranges, so nothing else in
# Home Assistant stops a write below these. On other models the floors may
# differ; the safety_repairs option turns the notices off.
SAFETY_FLOORS = {"ev06": 23.0, "cm16": 30.0, "cm13": 30.0}
SAFETY_FLOOR_UNITS = {"ev06": "%", "cm16": "Hz", "cm13": "Hz"}
# A floor must be crossed this long (s) before it is reported, so a deliberate
# stepwise test does not light up a notice on every step.
SAFETY_DEBOUNCE_S = 300.0
# EV06 arrives as raw * 0.1, so 23.0 can read 22.9999999.
SAFETY_TOLERANCE = 0.05

# Tank temperature (C) at or above which the DHW tank counts as having had a
# hot (pasteurising) run.
HOT_TANK_THRESHOLD = 60.0

# Compressor starts inside this window (s) at or above this count are rapid
# restarts. SAFETY.md: more than 3 in 30 minutes is the caution line.
RAPID_RESTART_WINDOW_S = 1800.0
RAPID_RESTART_COUNT = 4

# Operating-state codes the coordinator and the climate entity branch on
# (see UNIT_STATE_MAPPING).
STATE_HEATING = 1
STATE_COOLING = 2
STATE_ANTIFREEZE = 3
STATE_DEFROST = 4
STATE_STANDBY = 5
STATE_OFF = 6
STATE_STARTING = 7
STATE_ON = 8
STATE_DHW = 9

# Season mode (HR 1): set on the PGDX panel, read-only over Modbus.
MODE_HEATING = 0
MODE_COOLING = 1

# Fallback DHW setpoint range (C) when ST15/ST16 do not read.
DHW_TEMP_FALLBACK = (30.0, 80.0)

# How close the outlet must get to ST21 (the dhw_water_limit option) before the
# cycle counts as limited (K).
DHW_WATER_LIMIT_MARGIN = 0.5

# Below this flow, with the pump commanded on, water is not circulating (m³/h).
PUMP_FLOW_FAULT_THRESHOLD = 0.3

# Suction superheat below this (K) risks liquid returning to the compressor.
LOW_SUCTION_SUPERHEAT_THRESHOLD = 2.0

# Restricted water flow (see the binary sensor): PWM at or above this (%) with
# flow at or below this (m3/h) is one episode; this many episodes within the
# window (s) turn the sensor on.
RESTRICTED_FLOW_PWM = 80.0
RESTRICTED_FLOW_MAX = 0.8
RESTRICTED_FLOW_EPISODES = 3
RESTRICTED_FLOW_WINDOW_S = 600.0

# The main EEV counts as stuck after this long (s) without a single step.
EEV_STUCK_SECONDS = 600.0

# EVI valve (IR 27) steps from which it counts as open, and at or below which
# it counts as closed again. Between bursts it parks "armed" at 1-5 steps; real
# bursts open to 50-75 in DHW and 90-99 in heating.
EVI_OPEN_STEPS = 10
EVI_CLOSED_STEPS = 5

# Register readings arrive as raw x 0.1, so 0.8 can read 0.8000000000000002.
READING_TOLERANCE = 0.05

# --- Entity categories -----------------------------------------------------
# Without these, all 87 entities land in one undifferentiated list on the
# device page. Home Assistant renders CONFIG and DIAGNOSTIC in their own
# cards, which leaves the primary card showing what the machine is actually
# doing: temperatures, pressures, flow, state, power and COP.
#
# Every writable parameter is configuration by definition, so NUMBERS is
# stamped wholesale rather than listed.
_DIAGNOSTIC_SENSORS = frozenset({
    # Refrigerant circuit and drive internals: for troubleshooting, not for
    # telling whether the house is warm.
    "eev_step", "suction_superheat", "discharge_superheat",
    "comp_current_motor", "comp_current_ac", "freq_requested", "fan_speed",
    "y3", "operating_hours", "st21",
    # Reads 0.0 on this unit: there is no room sensor wired.
    "room_temperature",
    # Status bits from the discrete inputs.
    "secondary_pump", "primary_pump", "no4", "d07", "no1", "no8", "di31", "no6",
    # Unidentified, exposed for investigation only.
    "unit_counter_ir16",
    # EVI valve: refrigerant-circuit internals, like the main EEV.
    "unit_counter_ir27",
    # PDF-claimed registers disproved 2026-09-22 (read 0 under full compressor
    # load where the claimed value could not genuinely be 0) - see the comment
    # block above their definitions. Exposed only in case they ever start
    # reading something.
    "unknown_ir19", "unknown_ir30", "unknown_ir32", "unknown_ir33",
    "unknown_ir36", "unknown_ir37", "unknown_ir47", "unknown_ir48",
})

# Exposed so someone can help identify them, but off by default: they carry no
# usable meaning yet and would otherwise sit on every dashboard as noise.
_DISABLED_BY_DEFAULT = frozenset({
    "unit_counter_ir16",
    "unknown_ir19", "unknown_ir30", "unknown_ir32", "unknown_ir33",
    "unknown_ir36", "unknown_ir37", "unknown_ir47", "unknown_ir48",
})

for _entity in SENSORS:
    if _entity["unique_id"] in _DIAGNOSTIC_SENSORS:
        _entity.setdefault("entity_category", EntityCategory.DIAGNOSTIC)
    if _entity["unique_id"] in _DISABLED_BY_DEFAULT:
        _entity.setdefault("enabled_default", False)

for _entity in NUMBERS:
    _entity.setdefault("entity_category", EntityCategory.CONFIG)

del _entity

REGISTER_TYPE_COIL = "coil"
REGISTER_TYPE_HOLDING = "holding"

SWITCHES = [
    { "unique_id": "di4", "translation_key": "di4", "name": "AC Switch", "address": 1, "register_type": REGISTER_TYPE_COIL, "function": 1 },
    { "unique_id": "di5", "translation_key": "di5", "name": "DHW Switch", "address": 2, "register_type": REGISTER_TYPE_COIL, "function": 1 },
    { "unique_id": "tr12", "translation_key": "tr12", "name": "SG Mode", "address": 3, "register_type": REGISTER_TYPE_COIL, "function": 1 }
]
