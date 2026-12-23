# TEC Heat Pump Modbus - Home Assistant Integration

![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg) ![GitHub release](https://img.shields.io/github/release/stroeks3/tec_heatpump_modbus.svg) ![License](https://img.shields.io/github/license/stroeks3/tec_heatpump_modbus.svg) ![IoT Class](https://img.shields.io/badge/IoT%20Class-Local%20Polling-blue.svg)

> **Disclaimer:** This is an unofficial integration created by the community, not by TEC (The Energy Combination). TEC does not provide support for it. This is a community project - use it entirely at your own risk. Developed and tested with the TEC RS07VLF 7kW (R32) heat pump.

Home Assistant integration for TEC (The Energy Combination) heat pumps over Modbus TCP. It exposes **131 entities** — every temperature, pressure and alarm the unit reports, plus 53 writable settings — so you can monitor the machine properly and automate around it.

## Features

| Platform | Count | What it covers |
|---|---|---|
| Sensors | **63** | 28 from the unit's registers, 8 status sensors, 15 calculated, 8 unconfirmed (disabled by default) |
| Numbers | **53** | Writable settings, with min/max limits enforced |
| Binary sensors | **11** | Alarms plus derived watchdogs, `device_class: problem` |
| Switches | **3** | AC, DHW, SG Function |
| Buttons | **1** | Manual refresh |

Highlights, each described in full under [Available Entities](#available-entities):

- **Refrigerant circuit diagnostics** — suction and discharge superheat plus expansion-valve position, the earliest warning you get for a drifting charge or liquid returning to the compressor
- **Performance sensors** — live thermal power and COP, hourly and daily energy-weighted COP, and the unit's own energy counters
- **Season Mode** — a firmware parameter that was previously only visible on the PGDX panel, and that explains a lot of otherwise puzzling behaviour
- **Compressor diagnostics** — requested versus actual frequency, so you can watch the firmware throttle for pressure or discharge protection
- **Compressor starts and runtime per day** — whether the machine runs nicely without a lot of start/stops, with yesterday alongside today for comparison
- **23 additional writable settings**, confirmed address-by-address against the supplier installation manual — cooling-mode compressor limits, outdoor fan control, the full defrost tuning block, anti-freeze protection, DHW anti-legionella interval and the pump-flow alarm delay

### Configuration

- Setup through the Home Assistant UI, no YAML
- Configurable update interval and timeout
- Multiple heat pumps supported
- Optional custom device naming

### Languages

The **setup dialog** is available in English and Dutch.

**Entity names are English only, deliberately.** Translating them would make entity IDs depend on the installation's locale, which breaks dashboards and automations when they are shared. The English source strings live in `strings.json`; the Dutch translation in `translations/nl.json` covers the config and options flow.

### Robust Modbus communication

- **Persistent TCP connection** — one connection is opened and reused for all polling and writes, instead of reconnecting every update cycle. This is significantly gentler on RTU-to-TCP gateways, most of which allow only a few simultaneous client connections (the HF2211S used here allows 3). Automatic reconnect on connection loss.
- Reads and writes are serialized, so a parameter write never collides with a polling cycle
- Read errors are logged once per function code when they start, not on every poll, so an outage does not flood the log
- **One retry before unavailable** (since 2026.12.03): when a poll fails on a dropped connection or a socket timeout, the integration reconnects and reads once more after a second, before every entity goes unavailable. Gateways that reset the connection now and then (weekly, on the unit tested) no longer leave a gap in the history. A second failure fails the poll as before, so unavailable still means the connection is really gone. **Poll Retries Today** shows how often it was needed

### Diagnostics

- Standard Home Assistant **Download diagnostics** support (device page → Download diagnostics)
- Includes connection status, coordinator health and a full register dump with current values
- Since 2026.12.03 also a **raw read** of a wider range (holding registers 0–249, input registers 0–99, coils 1–130, discrete inputs 1–99), unscaled and read-only, taken at the moment you download. If you run a different TEC model, attaching this file to the [supported models discussion](https://github.com/stroeks3/tec_heatpump_modbus/discussions/39) shows what your unit has around the known registers
- Host/IP details are automatically redacted — safe to attach to GitHub issues

## Prerequisites

- TEC heat pump with Modbus support
- **Modbus RTU to TCP/IP WiFi module (REQUIRED - see setup below)**
- Home Assistant 2025.10.0 or newer
- Network connectivity between Home Assistant and heat pump

Built and tested on the **TEC RS07V/LF**. Running a different TEC model? See what others found, or add yours, in [Which TEC heat pump do you run?](https://github.com/stroeks3/tec_heatpump_modbus/discussions/39)

## 📡 WiFi Module Setup (Required)

**⚠️ CRITICAL: This integration cannot work without a WiFi module!**

A WiFi module (Modbus RTU to TCP/IP gateway) is essential to enable communication between Home Assistant and your TEC heat pump. The heat pump uses Modbus RTU natively, so you need a converter to bridge to TCP/IP for network connectivity.

### Hardware

**Any transparent Modbus RTU to TCP gateway should work.** The integration talks plain Modbus TCP and does not care which brand sits in between. Pick whatever you can source locally.

**What this integration was built and tested with:**
- **[Hi-Flying HF2211S serial device server (RS485 to WiFi)](https://aliexpress.com/item/1005006115167929.html)**
  - ✅ Easy setup, working within minutes
  - ✅ Reliable performance over months of continuous polling
  - ⚠️ Allows 3 simultaneous TCP clients. Close any other Modbus tool before adding a second one.
  - ⚠️ **Important:** Make sure to choose the correct power adapter for your region when ordering

### Wiring Instructions

**Before connecting, always consult your TEC heat pump's official manual!**

1. **Locate Modbus terminals** on your TEC heat pump control board
2. **Reference official wiring diagrams:**
   - Check your TEC heat pump installation manual
   - Example reference: [VVS-Eksperten Installation Manual](https://www.vvs-eksperten.dk/amfile/file/download/file/371/product/5230/)

3. **Typical wiring connections:**
   - Connect WiFi module to heat pump's Modbus RTU terminals
   - Ensure correct polarity: **A+** and **B-** terminals
   - Use shielded twisted pair cable for best results (recommended but not required)
   - Keep cable length under 10 meters when possible

4. **Power requirements:**
   - Power the WiFi module according to manufacturer specifications
   - Ensure stable power supply to avoid communication dropouts

### WiFi Module Configuration

1. **Initial Setup:**
   - Power up the WiFi module
   - Connect to the module's configuration interface (see manufacturer instructions)
   - Connect module to your local WiFi network

2. **Modbus Settings (Critical):**
   - **Protocol:** Modbus TCP/RTU Gateway mode
   - **Baud Rate:** 9600
   - **Data Bits:** 8
   - **Parity:** Even
   - **Stop Bits:** 2
   - **TCP Port:** **502** (standard Modbus TCP port)

   > ⚠️ **Use 9600 / 8 / Even / 2, even if your TEC documentation says otherwise.** Supplier documentation that reaches users can list other parity and stop-bit settings. With those the gateway sends requests but the heat pump never answers, and swapping A and B does not help. Confirmed on the RS07V/LF and by another user on a different TEC model ([#20](https://github.com/stroeks3/tec_heatpump_modbus/issues/20)).

3. **Network Settings:**
   - Note the module's **IP address** (you'll need this for Home Assistant)
   - Configure static IP or DHCP reservation (recommended for stability)
   - Ensure the module is on the same network as Home Assistant

4. **Verification:**
   - Confirm the module can communicate with the heat pump
   - Test basic connectivity using manufacturer's tools (if available)
   - Note the IP address for the integration setup

Once configured, use the module's IP address when setting up the Home Assistant integration.

## Installation

This is a **custom repository** — it is not in the HACS default store, so it has to be added by URL first.

### Via HACS (Recommended)

1. **Add Custom Repository:**
   - Open HACS in Home Assistant
   - Go to **Integrations** → Click three dots **(⋮)** → **Custom repositories**
   - Add repository URL: `https://github.com/stroeks3/tec_heatpump_modbus`
   - Category: **Integration**
   - Click **ADD**

2. **Install Integration:**
   - Search for "TEC Heat Pump Modbus" in HACS
   - Click **Download**
   - Restart Home Assistant

### Manual Installation

1. Download the latest release
2. Extract and copy the `custom_components/tec_heatpump_modbus` folder to your Home Assistant `custom_components` directory
3. Restart Home Assistant

## Removal

1. Go to **Settings → Devices & Services → TEC Heat Pump Modbus**, open the integration and choose **Delete** (three dots menu) for each configured heat pump. This removes the config entry, its device and all entities, and stops the Modbus polling.
2. If you no longer want the integration available at all:
   - **HACS install:** open HACS → Integrations → TEC Heat Pump Modbus → three dots (⋮) → **Remove**.
   - **Manual install:** delete the `custom_components/tec_heatpump_modbus` folder from your Home Assistant config directory.
3. Restart Home Assistant to complete the removal.

Removing the integration also deletes its persisted per-device energy counters (used for the Thermal/Compressor Energy sensors and daily COP); these cannot be recovered afterwards.

## Configuration

### Setup

1. Navigate to **Settings** → **Devices & Services**
2. Click **+ ADD INTEGRATION** and search for "TEC Heat Pump Modbus"
3. Enter the configuration details:

| Parameter | Description | Default | Required |
|-----------|-------------|---------|----------|
| **Name** | Friendly name for your device | TEC Heat Pump | No |
| **Host** | IP address of Modbus gateway/WiFi module | - | Yes |
| **Port** | Modbus TCP port | 502 | Yes |
| **Device ID** | Modbus device/slave ID | 9 | Yes |
| **Delay** | Update interval in seconds | 5 | Yes |
| **Timeout** | Connection timeout in seconds | 5 | Yes |

4. Click **Submit** - the integration will discover all supported entities

### Multiple Heat Pumps

You can add multiple TEC heat pumps by configuring each with a unique name:

- Example: "TEC Heat Pump Living Room", "TEC Heat Pump Garage"
- Each device must have a unique Device ID or IP address

## Available Entities

### Sensors (98)

#### From the unit's registers (28)

Water inlet and outlet, ambient, suction and discharge temperature, DHW tank, low and high pressure, water flow, compressor frequency (actual and requested), compressor power, compressor current (motor and AC), pump PWM, fan speed, EEV position, suction and discharge superheat, room temperature, operating hours, operating state, the two unit energy counters, two unidentified counters, plus **Season Mode** and **HR 100 High Temp Setting**.

Several of these deserve explanation:

**Suction Superheat / Discharge Superheat** — the earliest warning you get for a refrigerant charge that is drifting, an expansion valve that is not controlling well, or liquid making its way back to the compressor. Both are temperature *differences* in kelvin and carry no `device_class`, so Home Assistant will not mistake them for absolute temperatures and convert 3.5 K to −269.65 °C.

> With the compressor **off** these readings are meaningless, so **both sensors report `unknown` in standby** rather than a misleading number. You do not need to filter on compressor frequency yourself.
>
> Why this matters: read unfiltered, one DHW cycle showed 45% of samples below 2.0 K with a minimum of −5.6 K. The same cycle, counting only samples with the compressor running, gave 6% and +0.2 K. A factor seven, in the alarming direction.

**Room Temperature** is filled only by a room probe wired to the unit's own controller. A wireless room thermostat (Salus and the like) does not report here: it only switches a heat-demand contact on the unit, its temperature never reaches the controller. Without a wired probe the register reads 0, which the sensor shows as unknown rather than as 0.0 °C. The integration does not regulate on room temperature: the unit regulates on water temperature (ST02). To steer on the room, put a temperature sensor in Home Assistant and write ST02 from your own automation.

**EEV Position** — the electronic expansion valve's step position. Read it next to the superheat figures: a valve pinned at an end stop has run out of room to regulate, which the superheat alone would not tell you.

**Season Mode** — whether the unit is set to `Heating` or `Cooling`. This is the firmware's own mode flag (HR 1), set on the PGDX panel and until now only visible there. Read-only over Modbus.

> It is called Season Mode, not Operating Mode, on purpose: it reads `Cooling` all summer regardless of what the unit is doing at that moment. For the current activity use **Operating State**.

**HR 100 High Temp Setting** — a holding register that reads 58.0 and has not moved. It was long taken for ST21, the DHW water-temperature ceiling (shown as *DHW Water Limit* up to 2026.12.01-beta.2). That was disproven: with ST21 changed from 58 to 56 on the panel, and AR03 from 58.0 to 57.9, HR 100 stayed at 58.0. The best guess is ST61 "high temp setting", unconfirmed. The entity keeps its unique ID so its history stays.

**ST21 (DHW water limit)** has no Modbus address on this unit. It is the water temperature the unit holds itself to while heating hot water, and what actually ends a DHW cycle near the top of the tank. Enter the value from the panel (Manufacture menu, screen F20; factory 55 °C) in the integration options. **DHW Limited By Water Temp** and the water heater's `water_limit` attribute use that value.

**Unit Thermal Energy Total / Unit Electrical Energy Total** — the heat pump's own cumulative energy counters, so COP no longer has to be reconstructed from a power register with 0.1 kW resolution. Confirmed against independently integrated energy over a 77-minute DHW cycle: 3.73 against 3.59. Two caveats: they update roughly every 20 minutes of compressor runtime rather than continuously, so do not read them over a short window; and being 16-bit at 0.1 kWh they wrap every 6553.5 kWh, which makes the absolute readings useless as lifetime totals but leaves them perfectly good as an incremental source.

**Compressor Frequency Requested** — the PID's requested speed alongside the actual one. When the firmware throttles for pressure or discharge protection, the two diverge and you can see it happen.

**Compressor Current (Motor / AC)** — finer-grained than the power register (0.1 A ≈ 23 W against 0.1 kW), so they show load changes that the power reading rounds away.

**Fan Speed** — the EC fan's drive voltage. It reads 0 whenever the fan is off, and during operation it runs between CN02 (minimum fan speed) and CN01 (maximum), so it shows you the fan modulating with load.

> Released in 2026.08.04 as *Pump Speed Feedback*, which was wrong. IR 15 tracks the compressor, not the pump: it stays 0 while the pump ramps up, rises seconds before the compressor starts, and returns to 0 the instant the compressor stops, a full minute before the pump does. See [Upgrading to 2026.08.05](#upgrading-to-20260805).

**EVI Valve Position** (IR 27) — the vapour-injection expansion valve (EEV2), in steps. Identified on 2026-11-27 by laying its history over the discharge temperature: it opens from 0 to a peak and closes again within about three minutes at every EVI burst, which pulls the discharge temperature down from about 95 °C to 73–80 °C. Peaks of 56–73 steps were seen in DHW and 90–99 in heating; outside the bursts it reads 0. Until 2026.12.01 this was the disabled *Unit Counter IR27*; the unique ID is unchanged, so its history stays, and it is now enabled by default. The entity ID on an existing install keeps its old name unless you rename it.

**Unit Counter IR16** — exposed for investigation, not for use. It held a constant value through an hour and a half of full load, so it is not a counter — more likely a fixed code (the R290 address list calls it a version number). If you recognise it, please open an issue.

#### Unconfirmed registers, disabled by default (8)

A 2026 TEC Modbus address-list PDF for a different model line (R290-series, not this RS07-11V/LF) claimed several registers this integration didn't have mapped: `Tar_Temp`, `IPM_Temp`, two fan-RPM registers, two COP counters, a return-water duplicate, and a status bitfield. Every one was tested by forcing a DHW cycle and reading it at 55 Hz full compressor load — all read flat 0 where the claimed value couldn't genuinely be 0 (a driver-board temperature that never rises above ambient at full load, a fan RPM of 0 while the fan is certainly spinning, and so on), so none of them hold up on this unit.

They're exposed anyway as `Unknown IR19/30/32/33/36/37/47/48`, disabled by default so they don't clutter the entity list, purely so the raw value stays visible in case a firmware update or a longer observation window ever explains one of them.

#### Status sensors from discrete inputs (8)

Primary pump, secondary pump, AC heater, crankcase heater, DHW circulation pump, DHW electric heater, gas boiler, and **AC Enable Status** — the unit's own confirmation that the AC master enable landed, useful if you drive that switch from an automation.

#### Calculated performance sensors (6)

- **Thermal Power (kW)** — live heat delivered to the water, calculated from water flow × temperature difference (positive = heating, negative = cooling)
- **COP** — live coefficient of performance (thermal power ÷ compressor electrical power). Only shown while the compressor draws at least 0.5 kW: the power register has 0.1 kW resolution, so below that the reading would be dominated by rounding noise. `Unknown` otherwise, so your statistics stay clean.
- **COP (1h Average)** — energy-weighted COP over the past hour (total heat ÷ total electrical energy). The averaging cancels out register rounding noise, so this one is also meaningful during low-load operation, such as summer cooling at minimum compressor speed. Shown once at least 0.05 kWh was consumed within the hour; resets on restart.
- **COP (Today)** — energy-weighted COP since local midnight, built on persistent energy counters, so it survives restarts.
- **Thermal Energy / Compressor Energy (kWh)** — cumulative counters, persisted across restarts. Thermal counts |heat| moved to or from the water, so heating and cooling both add. Usable in the Home Assistant Energy dashboard.

> Electrical power is the compressor inverter reading. The backup electric heater sits on a separate circuit and is **not** included in any COP figure.

#### Compressor starts and runtime (4)

The first thing anyone asks of a heat pump is whether it runs nicely without a lot of start/stops. Until now this integration could not tell you: answering it meant pulling recorder history and counting transitions by hand.

| Sensor | |
|---|---|
| **Compressor Starts Today** | transitions from stopped to running since local midnight |
| **Compressor Runtime Today** | minutes the compressor ran today |
| **Compressor Starts Yesterday** | frozen at midnight |
| **Compressor Runtime Yesterday** | frozen at midnight |

Yesterday's totals are there because today's count says very little at nine in the morning. The comparison is what makes it readable.

Note the deliberate difference from the cycle summary below: **every start counts here, including the short ones**. An anti-short-cycle retry is not a run worth averaging, but a tank filled in six attempts instead of one is exactly what this sensor exists to make visible.

Three things it does not do. A poll where the compressor register fails to read is treated as unknown, not as a stop, so a communication hiccup cannot invent a start/stop pair. Runtime uses the same capped interval as the energy counters, so an outage cannot fabricate hours the compressor never ran. And the running state is persisted along with the counters, so restarting Home Assistant in the middle of a run is not counted as an extra start.

#### DHW element runtime, hot tank and lifetime COP (5) + rapid restarts

| Entity | |
|---|---|
| **DHW E-Heater Runtime Today / Yesterday** | minutes the tank's electric element was on (DI 36). Minutes, not kWh: the element's rating is not readable over Modbus and differs per install, so multiply by your own. It runs at COP 1 where the compressor runs at 3-4, which makes the cost of a boost above ST20 visible. Counted even while the compressor is stopped, which is exactly when the element takes over. |
| **Last Hot Tank** / **Days Since Hot Tank** | the last time the DHW tank sensor read 60 °C or more, and how many days ago. The sensor sits in the upper zone, so this is a proxy for a pasteurising run, not proof that the whole tank got there. Persisted across restarts. |
| **COP (Total)** | thermal over electrical energy since the counters began (at least 1 kWh before it shows). Compressor power only, like the daily COP, so it reads optimistic against a whole-system figure. |
| **Rapid Compressor Restarts** (binary sensor, problem) | on at 4 or more compressor starts within 30 minutes. A warning only; nothing is written to the unit. The window is not persisted across a Home Assistant restart. |

#### Energy by what the compressor was doing (12)

The energy counters above put every kilowatt-hour on one heap, so a mediocre daily COP never told you whether it was the heating, the hot water or the defrosts. These split them by operating state into four pairs: `DHW` goes to the hot-water pair, `Cooling` to the cooling pair, `Defrost` to the defrost pair, everything else (heating, starting, antifreeze) to space heating. The four pairs add up to the totals.

| Sensor | |
|---|---|
| **Space Heating Thermal Energy / Compressor Energy** | cumulative kWh while heating the house |
| **DHW Thermal Energy / Compressor Energy** | cumulative kWh during DHW cycles |
| **Cooling Thermal Energy / Compressor Energy** | cumulative kWh while cooling. Reads zero outside the cooling season. |
| **Defrost Thermal Energy / Compressor Energy** | cumulative kWh during defrosts. Thermal is the heat taken *out* of the water to melt the evaporator, counted as a magnitude like everywhere else. |
| **Defrost Energy (Today)** | compressor kWh spent on defrosting since local midnight: what defrosting costs you |
| **COP Space Heating (Today) / COP DHW (Today) / COP Cooling (Today)** | energy-weighted since local midnight, each shown once its own side has consumed 0.1 kWh. There is no COP for defrost: it is a cost, not a product. |

**Why defrost has its own pair.** Up to 2026.12.03 cooling and defrost were counted as space heating. During a defrost the unit pulls heat out of the water while the compressor runs at full power; the thermal counter adds the magnitude of that heat, so the space-heating COP looked better than it was and its energy was smeared over the heating figures. Now they are apart, and a space-heating COP is a heating COP.

**On upgrade.** The new pairs start at zero. The existing Space Heating counters keep what they have already collected, including the defrost and cooling energy from before, so they never go down; from the update on they only grow while the unit heats the house. The four counters per pair are `total_increasing`, so the Energy dashboard does its own per-day and per-month sums. A poll where only the state register fails keeps the previous bucket: the compressor does not switch circuits because one register timed out.

#### Defrost (7)

Operating state `Defrost` has been read since the first release and never counted. The DF02 to DF16 block is writable, so you could already tune defrost; these let you tell whether the tuning did anything.

| Sensor | |
|---|---|
| **Defrosts Today / Yesterday** | one uninterrupted stretch of state `Defrost` counts once |
| **Last Defrost** | timestamp of the end of the last one |
| **Last Defrost Duration** | minutes, against DF10 |
| **Last Defrost Ambient** | outdoor temperature when it started, which is what the DF parameters are expressed against |
| **Last Defrost Interval** | minutes from the start of the previous defrost to the start of the last one, wall clock |
| **Mean Defrost Interval Today** | the mean of those intervals for defrosts that started today |

A unit found mid-defrost when Home Assistant starts is not counted as a start, and a poll where the state register fails neither starts nor ends one. The last-defrost summary and the start of the last defrost are persisted, so the first interval after a restart is still measured.

The interval is the quickest read on icing. At the same ambient a shorter interval means the evaporator iced up faster: on one RS07V/LF at +2 to +3 °C it was about 50 minutes at a flat 75 Hz and 85–100 minutes in part load, because a lower compressor speed keeps the evaporator warmer.

#### Active setpoint and restart thresholds (4)

| Sensor | |
|---|---|
| **Active Setpoint** | what the unit is aiming at right now: ST09 during DHW, otherwise ST01 or ST02 by Season Mode |
| **Setpoint Deviation** | measured minus target, in kelvin: the tank against ST09 during DHW, the water inlet against ST01/ST02 otherwise. Negative in heating means the water is still below where it should be. |
| **Space Restart Threshold** | the inlet temperature the unit waits for before it restarts: ST01 + ST03 in cooling, ST02 − ST04 in heating |
| **DHW Restart Threshold** | ST09 − ST10, the tank temperature that starts the next DHW cycle |

The restart thresholds are where the real confusion lives. The unit regulates on the water **inlet**, not the outlet, and only restarts once the return has crossed setpoint plus or minus its dT. Confirmed live for cooling on 2026-08-04: ST01 + ST03 had drifted above the return and the unit sat in Standby until ST03 was lowered, at which point it started within one poll. The heating case is the mirror image and still to be confirmed on a real heating cycle. A Standby that will not end is almost always one of these two numbers sitting on the wrong side of the water, and now you can see it.

> The PDF for the R290 series lists an IR19 `Tar_Temp` for exactly this. It reads 0 on this unit, so Active Setpoint is that register done by hand.

#### Last cycle summary (14) and compression ratio

Judging this machine used to mean pulling history and recomputing the same figures by hand every time. The coordinator already sees them go past, so it keeps them.

When the compressor stops, fourteen sensors freeze the run that just finished and hold it until the next one ends:

| Sensor | |
|---|---|
| **Last Cycle Duration** | minutes the compressor ran |
| **Last Cycle Mean Suction Superheat** | averaged over running samples only |
| **Last Cycle Low Superheat Time** | percentage of the run below 2.0 K |
| **Last Cycle Min Suction Superheat** | the worst moment |
| **Last Cycle Peak Discharge** | |
| **Last Cycle Peak High Pressure** | |
| **Last Cycle Tank Rise** | how far the tank actually came up |
| **Last Cycle COP** | heat moved over electricity used, that cycle |
| **Last Cycle Peak EVI Valve** | the widest the vapour-injection valve opened |
| **Last Cycle EVI Openings** | how many times it opened: past 10 steps after having been back at 5 or less. Between bursts the valve parks "armed" at 1–5 steps, which does not count. A valve already open when the cycle started does not count either |
| **Last Cycle EEV Stuck Time** | minutes the main EEV sat still with low superheat (see *EEV Stuck With Low Superheat*) |
| **Last Cycle Mean Frequency** | compressor frequency averaged over the run, in Hz |
| **Last Cycle Peak Frequency** | the highest frequency reached |
| **Last Cycle Time At Min Frequency** | percentage of the run the compressor sat within 1 Hz of its minimum: CM18 during hot water, CM13 while cooling, CM16 otherwise |

The three frequency sensors describe modulation. A unit that modulates well has a mean well below its peak and spends little of the run on the floor; one that sits at its minimum for most of the run is probably oversized for the load, and one with mean close to peak is running flat out. Defrost seconds are left out, because the unit forces the compressor then. If the minimum-frequency setting does not read in a poll, that poll is left out of the percentage instead of counting as "not at minimum".

Trend **Mean Suction Superheat** across cycles and you get a far better alarm than any instantaneous threshold: it tells you the machine is *deteriorating* rather than that it briefly dipped, which it does in the tail of every normal cycle.

Two design notes. Superheat is averaged over running samples only, the same gate the sensor itself applies. And runs shorter than five minutes are skipped: against the ST21 ceiling the firmware produces one- and two-minute retries that are all tail, and summarising those would report a far worse machine than the one that actually ran.

The summary is persisted, so a restart or an update does not cost you a cycle. Since 2026.12.01 the cycle that is still running is saved too: when Home Assistant is back within 15 minutes, as after a restart or an update, the run simply continues and its summary covers the whole of it. After a longer outage the half that was saved is dropped, because the compressor may have stopped and started again in between, and the next start opens a fresh cycle.

#### Last DHW Run (10)

A compressor cycle often mixes heating and hot water (one here ran 30 hours with three DHW runs in it), so since 2026.12.03 each DHW run gets its own summary. A run starts when the operating state becomes DHW and ends when it is anything other than DHW or Defrost: a defrost in the middle is a pause, counted in the duration but not in the energy or the peaks. Runs shorter than three minutes are skipped. Like the cycle, a run in progress survives a restart.

| Sensor | |
|---|---|
| **Last DHW Run Duration** | minutes, defrost pauses included |
| **Last DHW Run Tank Start / Tank End** | tank temperature when it started and ended |
| **Last DHW Run Energy** | kWh of compressor electricity |
| **Last DHW Run Heat** | kWh delivered to the water |
| **Last DHW Run COP** | heat over energy, that run |
| **Last DHW Run Peak High Pressure** | |
| **Last DHW Run Peak Discharge** | |
| **Last DHW Run Time Above Pressure Limit** | minutes above the *DHW pressure limit* option (default 33 bar) |
| **Last DHW Run End** | when it ended |

The end of a DHW run is where a hot tank pushes high pressure and discharge temperature up: to heat a tank at 49 °C the water leaving the unit is around 55 °C, which with R32 means a condensing pressure of 35–36 bar. The pressure limit only counts; the integration never acts on it.

**Compression Ratio** is discharge pressure over suction pressure. It is what actually sets the discharge temperature, so it explains the peaks the other sensors only show you after the fact.

### As a thermostat and a water heater (2)

Everything above is a list of 152 separate entities. Two more bundle the ones that belong together into the entities Home Assistant already knows: a `climate` for the heating circuit and a `water_heater` for the tank. The thermostat card, voice assistants, the Companion app and every blueprint that targets `climate` or `water_heater` work with them out of the box. No new register is read; they write through the same paths as the number and switch entities.

| Entity | Shows | Writes |
|---|---|---|
| **Heating** (`climate`) | current = **Water Inlet**, target = ST02 (heating season) or ST01 (cooling season), limits from ST13/ST14 or ST11/ST12, `hvac_action` from Operating State (`heating`, `cooling`, `defrosting`, `preheating` while starting, `idle` in standby and during DHW) | setpoint; on/off through the AC Switch |
| **DHW** (`water_heater`) | current = DHW Tank, target = ST09, limits from ST15/ST16, state `heat_pump`, `electric` while the element runs, or `off` | setpoint; on/off through the DHW Switch |

Three things to know.

**It regulates on water, not on the room.** That is what the registers are; a climate entity pretending to control the room would be lying. The current temperature is the water **inlet** (return), because that is what the unit itself regulates and restarts on: a stopped unit restarts once the return crosses ST02 − ST04 (heating) or ST01 + ST03 (cooling), both confirmed live. Compare with the **Space Restart Threshold** sensor.

**The season lives on the panel.** HR 1 (heating or cooling season) is read-only over Modbus, so the climate entity offers `off` and whichever of `heat`/`cool` the panel is set to. Asking for the other one raises a clear error instead of silently switching the unit on.

**Turn setpoint writes off if something else owns the setpoint.** If an automation or weather curve writes ST02 every few minutes, a slider on a thermostat card would be overwritten within minutes. The integration options (Settings → Devices & services → TEC Heat Pump → Configure) have two switches, *Thermostat may write the heating/cooling setpoint* and *Water heater may write the DHW setpoint*, both on by default. Off, the slider disappears and `set_temperature` fails loudly; on/off keeps working either way. Note that Home Assistant then also hides the thermostat's target on the card (it only publishes `temperature` on entities that accept it), so the climate entity carries the target as a `setpoint` attribute instead. The water heater keeps showing its target. The same options page sets the poll interval and timeout; host, port and device id are changed through *Reconfigure* on the entry, which keeps entities and history.

### Number Entities (53) — Writable Settings

Adjustable directly from the Home Assistant UI or via `number.set_value`. Limits follow the manual, tightened where a wider range makes no physical sense (a pump *minimum* speed of 100% for instance), and following the unit where the manual contradicts itself: CM17 and CM18 both list a factory default outside their own stated min/max, and this unit shipped with CM17 at 95 against a stated maximum of 80.

- Temperature setpoints (cooling, heating, DHW) and hysteresis
- Heating/cooling curve compensation factors
- Compressor frequency limits (heating, cooling & DHW: rated/min/max)
- Indoor pump parameters (target dT, min/max speed, min flow alarm)
- DHW circulation pump timings, plus the anti-legionella interval
- Room temperature setting
- Outdoor fan control (min/max speed, speed limit, min/max RPM)
- Defrost tuning (start/end conditions, timing, heater setpoint)
- Anti-freeze protection (start setpoint, temperature, differential)
- Pump-flow alarm delay

**Register IDs:** `st01`, `st02`, `st03`, `st04`, `st06`, `st07`, `st08`, `st09`, `st10`, `st11`, `st12`, `st13`, `st14`, `st15`, `st16`, `st17`, `st18`, `st26`, `st33`, `st34`, `room_temperature_setting`, `cm11`, `cm12`, `cm13`, `cm14`, `cm15`, `cm16`, `cm17`, `cm18`, `cn01`, `cn02`, `cn03`, `cn21`, `cn22`, `df02`, `df03`, `df04`, `df05`, `df06`, `df09`, `df10`, `df13`, `df15`, `df16`, `sf06`, `sf08`, `sf09`, `ar04`, `ev03`, `ev04`, `ev05`, `ev06`, `ev07`

The 23 added in `2026.09.03` (`cm11`-`cm13`, `cn01`-`cn22`, `df02`-`df16`, `sf06`-`sf09`, `st26`, `ar04`) were confirmed address-by-address against the RS07-11V/LF supplier installation manual. Bounds come from the manual's factory table where it gives one; `sf06`/`sf08`/`sf09` only appear there in prose, so those three use a conservative estimate around the current tuned value instead.

#### Register code to entity name

The panel and the TEC manual use codes such as ST02 or EV06. Home Assistant shows the entity name instead. The entity ID is the device name plus the name in snake case, for example `number.tec_heat_pump_heating_setpoint` for ST02. The register IDs in the `write_register` service are the codes in lower case. Every number entity also carries its code as the attribute `register` (for example `ST02`), so you can see it in the entity's attributes without opening this table. The room setting has no panel code and therefore no attribute.

| Panel code | Entity name | Unit |
|---|---|---|
| `AR04` | Pump Flow Alarm Delay | s |
| `CM11` | Cooling Rated Freq | Hz |
| `CM12` | Cooling Max Freq | Hz |
| `CM13` | Cooling Min Freq | Hz |
| `CM14` | Heating Rated Freq | Hz |
| `CM15` | Heating Max Freq | Hz |
| `CM16` | Heating Min Freq | Hz |
| `CM17` | DHW Max Freq | Hz |
| `CM18` | DHW Min Freq | Hz |
| `CN01` | Fan Max Speed | V |
| `CN02` | Fan Min Speed | V |
| `CN03` | Fan Max Speed Limit | V |
| `CN21` | Fan Max RPM | rpm |
| `CN22` | Fan Min RPM | rpm |
| `DF02` | Defrost Start Evap Temp | °C |
| `DF03` | Defrost Ext Setpoint | °C |
| `DF04` | Defrost Temp Diff | °C |
| `DF05` | Defrost Start Delay | s |
| `DF06` | Defrost Min Interval | min |
| `DF09` | Defrost End Temp | °C |
| `DF10` | Defrost Max Duration | s |
| `DF13` | Defrost Fan Start Temp | °C |
| `DF15` | Defrost Heater Ext Setpoint | °C |
| `DF16` | Defrost Forced Interval | min |
| `EV03` | Pump Target dT (Cooling) | °C |
| `EV04` | Pump Target dT (Heating) | °C |
| `EV05` | Pump Max Speed | % |
| `EV06` | Pump Min Speed | % |
| `EV07` | Pump Min Flow Alarm | m³/h |
| `SF06` | Anti-Freeze Ext Start Setpoint | °C |
| `SF08` | Anti-Freeze Temp Setpoint | °C |
| `SF09` | Anti-Freeze Temp Diff | °C |
| `ST01` | Cooling Setpoint | °C |
| `ST02` | Heating Setpoint | °C |
| `ST03` | Cooling dT | °C |
| `ST04` | Heating dT | °C |
| `ST06` | Heating Curve Slope | - |
| `ST07` | Aux Heat Start Ambient | °C |
| `ST08` | Cooling Curve Slope | - |
| `ST09` | DHW Setpoint | °C |
| `ST10` | DHW Hysteresis | °C |
| `ST11` | Cooling Setpoint Min | °C |
| `ST12` | Cooling Setpoint Max | °C |
| `ST13` | Heating Setpoint Min | °C |
| `ST14` | Heating Setpoint Max | °C |
| `ST15` | DHW Setpoint Min | °C |
| `ST16` | DHW Setpoint Max | °C |
| `ST17` | SG Heating Offset | °C |
| `ST18` | SG DHW Offset | °C |
| `ST26` | DHW Anti-Legionella Interval | h |
| `ST33` | DHW Circ Pump Off Time | min |
| `ST34` | DHW Circ Pump Run Time | min |
| `Room setting` | Room Setpoint | °C |

### Alarm Binary Sensors (13)

Real `binary_sensor` entities with `device_class: problem` — they show up red in the UI and work directly with notification automations and blueprints:

- Low/high pressure alarm, low/high outlet temperature alarm, low flow alarm
- LP/HP alarm count exceeded (24h protection counters)
- **Inverter Alarm** (latched IGBT failure bit — observed and verified live on an RS07V/LF during a real inverter trip)

The outlet-temperature alarms carry a two-minute delay: they briefly trip when the three-way valve switches back from the DHW circuit and the sensor still sees hot tank water. That transient is not a fault, so it no longer raises an alarm — a genuine fault persists and still comes through.

**Pump Flow Fault** is the one derived entity here: the pump is being commanded but no water is moving. It turns on when pump PWM is above zero while water flow stays under 0.3 m³/h for a full minute.

Why it exists, when the unit already has its own low-flow alarm: below roughly 23% PWM the pump can stop moving water while the controller still believes it is running. With the compressor on, no circulation means nothing carrying heat away from the inverter, which is the documented contributor to one RS07V/LF's IGBT trip. The unit's AL17 uses its own threshold (EV07 × 0.8 for 5 seconds) and clears the moment flow creeps back over the line, so a pump that is barely moving water never latches anything.

The 0.3 m³/h threshold sits well under the 0.6–0.7 measured at the 23% floor and well over the 0.0 seen with the pump off, so it separates "barely turning" from "not moving water at all". The one-minute hold covers the ramp after the pump starts.

**Low Suction Superheat** turns on when suction superheat stays under 2.0 K for two minutes while the compressor runs. Superheat near zero means refrigerant is leaving the evaporator without fully evaporating, so liquid reaches the compressor, dilutes the oil, and in the extreme causes slugging.

Brief dips are ordinary valve regulation and stay quiet. The threshold pair is empirical and the obvious settings do not work: 3 minutes under 1.5 K never fired at all, despite a 273-second dip to −0.2 K in the same cycle, because the reading oscillates and keeps bouncing briefly back over 1.5 K. At 2 minutes under 2.0 K that dip fires and an 81-second one does not.

No compressor condition is needed in your automations: the superheat sensor itself reports `unknown` when the compressor is stopped, and `unknown` is never below the threshold.

**Restricted Water Flow** turns on when the water circuit behaves as if it is closed off: the pump is pushed to 80 % PWM or more while the flow stays at 0.8 m³/h or less, three separate times within ten minutes, with the compressor running outside defrost and DHW. It turns off only after ten minutes without such an episode, so it does not flap while the circuit is still closed. The attributes show the episode count, the thresholds and the live pump and flow.

It was built from a real event. With the bedroom zones closed for winter, the last open upstairs zone closed and shut a whole manifold. Flow fell to 0.7–0.8 m³/h, the pump hunted between 64 and 90 % every 30–60 seconds, the differential bypass valve opened, the return rose 5 K in six minutes and the compressor sat for 84 minutes at 30 Hz with superheat under 1 K. None of the unit's own alarms fired, because the flow never fell below the AL17 threshold. On that circuit an open loop moves 1.1 m³/h or more at 80 % PWM, so 0.8 or less at that effort means the water has nowhere to go. One such reading can be the flow meter lagging a pump step, hence the three episodes. **The thresholds are this installation's:** a circuit with a different pump or resistance may need other numbers.

**EEV Stuck With Low Superheat** (diagnostic) turns on when the main expansion valve has not moved a single step for ten minutes while the compressor runs outside defrost and suction superheat stays under 2.0 K. A regulating valve moves a few steps a minute, and low superheat should make it close. On one RS07V/LF it twice parked at exactly 100 steps for 30–74 minutes with superheat of 0.1–0.8 K, possibly an undocumented lock position. It clears when the valve moves again, the compressor stops or a defrost starts; superheat bouncing back over 2.0 K alone does not clear it. The attributes show the position and how long it has held.

### Safety notices

Some values of this unit have a floor below which it misbehaves in ways that can end in an inverter (IGBT) trip, and nothing in Home Assistant stops a write below them: the number entities keep the factory ranges on purpose. So the integration watches them and tells you.

| Notice | When | Severity |
|---|---|---|
| **Pump Min Speed (EV06) below the safe floor** | EV06 under 23 % for 5 minutes | error |
| **Heating Min Freq (CM16) below the safe floor** | CM16 under 30 Hz for 5 minutes | warning |
| **Cooling Min Freq (CM13) below the safe floor** | CM13 under 30 Hz for 5 minutes | warning |
| **Inverter alarm is latched** | the latched IGBT alarm bit is set, with no wait | critical |

They appear under **Settings → Repairs**, with a dot on the Settings icon, and carry what the floor is, why, and what to do. For the inverter alarm that is the recovery sequence: SG mode off, let the pressures equalise with the pump running, reset on the PGDX panel, power-cycle if that does not clear it. A notice disappears by itself as soon as the value is back on or above its floor or the alarm bit clears. They never write anything: putting the value back is one tap on the number entity.

Where the floors come from: EV06 below about 23 % can stall the pump without the controller noticing, which with the compressor running leaves the inverter without chiller flow. CM16 and CM13 below 30 Hz stop the compressor protectively (28 and 29 Hz stop at once, stepwise test); under a Smart Grid override the same setting becomes inverter stress instead. **They were confirmed on an RS07V/LF.** On other hardware the floors may differ, and the factory CM16/CM13 of 20 Hz sits under them, so a fresh install will show the CM notices until you raise the value or turn the notices off.

Three things to know:
- **Five minutes, not at once**, so a deliberate stepwise test does not light a notice on every step. A floor you cross for a few minutes and restore stays silent. The timer starts again after a Home Assistant restart.
- **A register that does not read changes nothing.** Unknown is not all clear and not a breach.
- **Repairs are passive.** They do not push to your phone. The diagnostic binary sensor **Safety Floor Breach** is on while any of the three floors is breached (its attribute `breaching_registers` names them), which is what a notification automation can trigger on; the existing **Inverter Alarm** sensor does the same for the alarm. The sensor works whether or not the notices are enabled.

Turn the notices off with *Show a notice when a safety floor is crossed* in the integration options (Settings → Devices & services → TEC Heat Pump → Configure).

### Dashboard examples

The two thermostat entities work with the standard cards. Replace the entity ids with yours (they follow the device name).

```yaml
type: thermostat
entity: water_heater.tec_heat_pump
name: Hot water
```

```yaml
type: thermostat
entity: climate.tec_heat_pump
name: Heating (water inlet)
```

With thermostat writes turned off the climate card shows no target, because Home Assistant hides it on an entity that cannot be written. The target is on the `setpoint` attribute:

```yaml
type: entities
title: Heating
entities:
  - entity: climate.tec_heat_pump
    name: Water inlet
  - type: attribute
    entity: climate.tec_heat_pump
    attribute: setpoint
    name: Target
    suffix: " °C"
  - entity: sensor.tec_heat_pump_space_restart_threshold
    name: Restarts below
  - entity: binary_sensor.tec_heat_pump_safety_floor_breach
    name: Safety floors
```

Where space heating and hot water are costing you, side by side:

```yaml
type: entities
title: Heating against hot water
entities:
  - entity: sensor.tec_heat_pump_cop_space_heating_today
    name: COP heating today
  - entity: sensor.tec_heat_pump_cop_dhw_today
    name: COP hot water today
  - entity: sensor.tec_heat_pump_space_heating_thermal_energy
    name: Heat to the house
  - entity: sensor.tec_heat_pump_dhw_thermal_energy
    name: Heat to the tank
  - entity: sensor.tec_heat_pump_dhw_e_heater_runtime_today
    name: Element today
```

### Switches (3)

- AC Switch (DI4)
- DHW Switch (DI5)
- SG Function (TR12)

### Buttons (1)

- Refresh Data

## Writing Values

**Recommended:** use the number entities directly, e.g. in an automation:

```yaml
action: number.set_value
target:
  entity_id: number.tec_heat_pump_cooling_setpoint
data:
  value: 21.3
```

Values are shown and set in display units; the integration converts to raw register values automatically (21.3 °C ↔ raw 213 with scale 0.1).

**Deprecated (still works):** the `tec_heatpump_modbus.write_register` service:

```yaml
action: tec_heatpump_modbus.write_register
data:
  sensor: st01  # Register unique ID
  value: 21.3   # Value (automatically scaled)
```

### Failed writes are loud

Since **2026.08.04**, a write that does not land raises an error instead of only logging one:

- Switching AC, DHW or SG on or off raises `HomeAssistantError` if the Modbus write fails, so the automation stops and you get a trace. Previously a failed write was indistinguishable from a successful one.
- `write_register` raises a validation error when the register name does not exist or is not writable, instead of silently doing nothing.

If an automation of yours starts going red after upgrading, it was already failing — it just was not telling you.

## Versioning

Releases use **CalVer**: `yyyy.MM.NN`, where `NN` counts releases within that month (`2026.08.01`, `2026.08.02`, …) and resets each month. Pre-releases add `-beta.N` and are published as GitHub pre-releases, so HACS only offers them if you opt into betas.

`manifest.json` always carries the **bare** version, betas included, because **Home Assistant does not allow anything else**: hassfest rejects a pre-release suffix outright with `'2026.09.01-beta.2' is not a valid version`.

That has a visible consequence worth knowing about. Home Assistant's integration page reads the manifest, while HACS reads the git tag. So while you run a beta the device page shows the bare version (`2026.09.01`) and HACS shows the tag (`2026.09.01-beta.1`). They are the same install. To tell which code you are actually running, read HACS, or count the entities.

Versions up to and including `v2.3.0-beta.1` used semantic versioning. `2026.08.01` was the first CalVer release; the scheme will not change back, because going from `2026.08.x` to `3.0.0` would read as a downgrade to HACS.

### Upgrading to 2026.12.01 or later

IR 27 is now **EVI Valve Position** with the unit `steps`; before it had no unit. The entity id and history stay, but Home Assistant then stops building long-term statistics for it and logs:

> The unit of sensor.<device>_unit_counter_ir27 (steps) cannot be converted to the unit of previously compiled statistics (None)

Fix it once under **Developer tools → Statistics**: the sensor is listed with an issue; choose **Fix issue** and update the unit to `steps`. Recent history and graphs are not affected, only the hourly and daily statistics.

### ⚠️ Upgrading to 2026.08.05

**`Pump Speed Feedback` is renamed to `Fan Speed`** (breaking, but it only existed in 2026.08.04, for one day).

IR 15 was published as the circulation pump's speed feedback. It is not: it is the EC fan's drive voltage. Watching a full cycle rather than only standby made that plain. The pump ramped from 23% to 90% while the register stayed at 0; it rose to 280 seven seconds *before* the compressor started, and dropped back to 0 the instant the compressor stopped, a full minute before the pump did. The value range settles it: 280–325 against CN02 (minimum fan speed) of exactly 2.80 V and CN01 (maximum) of 3.70 V. So it is volts at scale 0.01, and it is the fan.

- The old entity is orphaned. Delete `sensor.<device>_pump_speed_feedback` from the entity registry; the new `sensor.<device>_fan_speed` appears alongside it.
- History under the old entity is not migrated, and would have been mislabelled anyway.
- The README claim that it "works as a running indicator" for a stalled pump was wrong in the worst direction: in standby the pump genuinely circulates (0.6–0.7 m³/h) while IR 15 reads 0. Anything built on it would have fired constantly.

**New: `binary_sensor.<device>_pump_flow_fault`**, which does what IR 15 was wrongly credited with, using water flow against commanded pump PWM. See [Alarm Binary Sensors](#alarm-binary-sensors-11).

### ⚠️ Upgrading from 1.x to 2.0

Writable settings moved from `sensor.*` to `number.*` entities (**breaking change**):

- `sensor.tec_heat_pump_cooling_setpoint` → `number.tec_heat_pump_cooling_setpoint` (same pattern for all 30 writable registers)
- Update dashboards and automations that reference the old `sensor.*` entity IDs
- The `write_register` service keeps working unchanged
- Long-term statistics recorded under the old sensor entities are not migrated

## Technical Details

### Modbus Implementation

- Efficient batch reading of registers
- Support for all Modbus function codes (1-4)
- Automatic int16/uint16 conversion
- Configurable scaling factors

> **Note for contributors:** register reads (function 3/4) are chunked at 125 registers per request — the Modbus FC03/FC04 hard limit — the same pattern the bit reads (function 1/2) use via `MAX_BITS_PER_READ`. This was added in `2026.09.03` after the holding-register block reached HR 126 (`cn22`) and briefly took the whole integration into `setup_retry` (`"1 < count 126 < 125 !"`) on a single-batch read. A failed chunk only affects the entities whose address falls in it; the rest keep working. When adding a new holding/input register, this removes the address-125 ceiling, but it's still worth checking `REGISTERS.md` for how far the existing block already reaches.

### Based On

- Official TEC Heat Pump PDF manual
- Verified against [wjtje/tec-heat-pump](https://github.com/wjtje/tec-heat-pump) repository

## Troubleshooting

### Connection Issues

- ✅ Verify IP address and port of WiFi module
- ✅ Check network connectivity between Home Assistant and WiFi module
- ✅ Ensure Device ID matches heat pump configuration (typically 9)
- ✅ Verify WiFi module is powered and connected to network
- ✅ Check WiFi module Modbus settings: 9600 baud, 8 data bits, **Even** parity, **2** stop bits (other values from supplier documentation do not work)
- ✅ Try increasing timeout value in integration settings
- ✅ Restart WiFi module and check LED indicators

### Missing Entities

- Check that your heat pump model supports all registers
- Some entities may not be available on all models
- Review Home Assistant logs for errors

### Data Not Updating

- Check update interval (delay) setting
- Verify Modbus communication is stable
- Use **Refresh Data** button for manual update
- Check WiFi module's connection stability
- Review Home Assistant logs for communication errors

### WiFi Module Issues

- **Can't connect to module:** Verify power supply and WiFi connection
- **Communication timeouts:** Check the serial settings: 9600 / 8 / Even / 2. Requests going out with no answer usually means wrong parity or stop bits, not wiring
- **Intermittent connection:** Consider assigning static IP or DHCP reservation
- **No data from heat pump:** Verify correct wiring polarity (A+/B-)

## Contributing

Contributions are welcome!

- 🐛 Report bugs via [GitHub Issues](https://github.com/stroeks3/tec_heatpump_modbus/issues)
- 💡 Suggest features via [GitHub Issues](https://github.com/stroeks3/tec_heatpump_modbus/issues)
- 🔧 Submit pull requests with improvements

When attaching diagnostics to an issue, use the device page's **Download diagnostics** button — host and IP details are redacted automatically.

## Credits

- Based on official TEC Heat Pump documentation
- Inspired by [wjtje/tec-heat-pump](https://github.com/wjtje/tec-heat-pump) repository
- Developed for the Home Assistant community

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Support

Questions, bug reports and feature requests all go through [GitHub Issues](https://github.com/stroeks3/tec_heatpump_modbus/issues).

---

⚠️ **Remember:** This is an unofficial community integration. Use at your own risk.
