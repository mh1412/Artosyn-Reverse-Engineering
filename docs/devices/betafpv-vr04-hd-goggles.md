# BETAFPV P1 / VR04 HD goggles hardware

[Devices](README.md) · [Documentation index](../../README.md) ·
[Earlier VR04 reference research](betafpv-vr04-reference.md)

This page documents the goggles connected on **December 6, 2026** and identified
by their owner as P1 / VR04 HD. They are the ground/display unit, separate from
the [P1 Air transmitter](betafpv-p1-air.md). The enclosure and PCB revision were
not independently inspected.

For the separate HDMI receiver, see [P1 HD VRX Nano hardware](betafpv-p1-vrx-nano.md).
Its LT9611EX bridge and keypad-enable wiring have their own evidence scope.

The investigation combined read-only live inspection with extraction of the
preserved vendor `dtb1` and `userapp1` partitions. The running host and radio
software were modified; live driver names, USB descriptors and display modes
are therefore diagnostic observations. The preserved application reports
`P1_GND_COMMON`, software **2.1.3.rel**, hardware string `v2.0`. That string is
firmware metadata, not a verified PCB marking. No firmware, GPIO outputs,
display settings or boot selection were changed during this inspection.

## Hardware inventory

| Block | Finding | Evidence |
| --- | --- | --- |
| Application SoC | Artosyn AR9311 / Proxima-9311 platform | Vendor tree compatibility and peripheral map |
| CPU | Two Cortex-A53 r0p4 cores, AArch64 | Live CPU implementer `0x41`, part `0xd03`, revision 4 |
| Memory | Live tree configures 256 MiB at `0x20000000`; Linux boot limit 148 MiB | Configuration, not a new physical capacity test |
| Flash | XTX SPI NAND, 128 MiB; 128 KiB erase blocks, 2,048-byte pages, 128-byte OOB | Live NAND probe; exact package part number unverified |
| Radio | AR8030 companion on four-bit SDIO, reset GPIO23 | Live enumeration, vendor tree and reset scripts |
| LCD | QY45043A0 family, 1920×1080 MIPI DSI path | Live panel binding plus matching vendor panel library |
| Backlight | PWM controller `0x01000000`, channel 1 | Live binding and stock PWM behavior |
| Buttons | ADC channel 0 resistor ladder | Live input device and preserved vendor `adc-keys` node |
| Buzzer | PWM controller `0x01002000`, channel 0 | Vendor tree and stock application disassembly |
| Status LEDs | SPI-driven addressable RGB chain at `0x01102000` | Stock code; earlier hardware research counted three pixels |
| Card slot | Four-bit SD host at `0x01c00000` | Vendor tree and live SDXC enumeration |
| RTC | DS1307-compatible device at I2C0 address `0x68` | Vendor tree and live RTC binding/read |

The preserved vendor tree declares a generic **1 GiB** memory window, despite
its `mem=148m` boot limit. The diagnostic live tree declares 256 MiB, reserving
107 MiB for media and 1 MiB for its loader. Linux reported 137,908 KiB usable
memory at inspection. These figures describe different layers; none is a new
DRAM alias or package-capacity measurement.

## Hardware connections

```mermaid
flowchart LR
    ANT["Antennas"] <-->|"RF"| RADIO["AR8030 companion"]
    RADIO <-->|"Four-bit SDIO"| SOC["AR9311: decoder and VO"]
    SOC -->|"GPIO23: active-low reset"| RADIO
    SOC -->|"MIPI DSI"| LCD["QY45043A0 LCD"]
    SOC -->|"GPIO43 / 95: reset and enable"| LCD
    SOC -->|"GPIO42 / 107: scan straps"| LCD
    SOC -->|"PWM 0x01000000, channel 1"| BL["LCD backlight"]
    SOC -->|"GPIO100"| RAIL["Shared panel / SD I/O supply"]
    RAIL --> LCD
    RAIL --> SD["Removable SD card"]
    SOC <-->|"Four-bit SD host"| SD
    KEYS["Button resistor ladder"] -->|"SAR ADC channel 0"| SOC
    VIN["Supply divider"] -->|"SAR ADC channel 1"| SOC
    SOC -->|"PWM 0x01002000, channel 0"| BEEP["Buzzer drive"]
    SOC -->|"SPI 0x01102000"| LED["Addressable RGB LED chain"]
    SOC <-->|"I²C0: address 0x68"| RTC["DS1307-compatible RTC"]
    SOC <-->|"SPI"| NAND["XTX SPI NAND"]
    SOC <-->|"USB"| USB["Management connection"]
```

This map combines the preserved stock wiring with the inventory and earlier
board observations described below. The GPIO100 branches show the documented
shared supply relationship, not a traced regulator schematic or proof of SD
card-core power control. Button thresholds and the buzzer connection are stock
firmware findings; neither was exercised during the December 6 inspection.
Physical FPC contacts, PCB test pads and package-ball assignments remain open.

## LCD, backlight and power wiring

GPIO numbers below are vendor controller-global numbers, **not FPC contacts,
connector pins or SoC ball numbers**. The seven GPIO banks at `0x0a10a000` have
bases `0, 23, 45, 71, 77, 83, 94` and widths `23, 22, 26, 6, 6, 11, 16`.
Bank/line notation avoids dependence on Linux's GPIO device numbering.

| Global GPIO | Bank / line | Connection or stock action | Evidence boundary |
| ---: | --- | --- | --- |
| 23 | 1 / 0 | AR8030 reset: low asserts, high releases | Rechecked in preserved vendor startup scripts |
| 42 | 1 / 19 | Horizontal/source scan strap, driven low | Stock board initialization; strap function from earlier hardware research |
| 43 | 1 / 20 | LCD reset/enable | Rechecked in vendor QY45043A0 library |
| 95 | 6 / 1 | LCD second enable/standby control | Rechecked in vendor QY45043A0 library; exact rail topology untraced |
| 100 | 6 / 6 | Shared panel-power / SD I/O supply | Vendor SD regulator mapping plus earlier board observations |
| 107 | 6 / 13 | Vertical/gate scan strap, driven low | Stock board initialization; strap function from earlier hardware research |

The panel library drives GPIO95 and GPIO43 low, waits 10 ms, raises GPIO43,
waits 10 ms, raises GPIO95, then waits 10 ms. Power-off lowers GPIO43.
Earlier hardware experiments established that GPIO42/107 must be low when the
GPIO100 supply rises; floating straps produced a 180° reversal. This inspection
did not repeat the rail cycle or orientation experiment.

The 2.1.3 panel library contains **519 initialization records**, each four
little-endian 32-bit fields: DSI data type, command, parameter and delay in ms.
Its final records are Sleep-Out `0x11` with **800 ms** delay and Display-On `0x29`
with **40 ms** delay. The subsequent read compares panel register `0x98` with
`0x96`. These are static code findings; no new DSI read was issued.

This differs from the older reference's four-byte tuples and 32 ms Sleep-Out
delay. Table representation and delays must remain tied to their binary version.

Stock brightness levels 1–10 use a 500,000 ns period (2 kHz), with duty
`100000 + 40000 × level` ns: 28% through 100%. In the extracted 2.1.3 library,
level 0 writes both duty and enable to zero. The earlier implementation left
enable set when disabling the backlight.

The live diagnostic display reported one connected DSI mode:

| Parameter | Reported value |
| --- | --- |
| Visible image | 1920×1080 |
| Logical pixel clock / refresh | 148.5 MHz / 60.00 Hz |
| Horizontal display / sync start / sync end / total | 1920 / 2008 / 2052 / 2200 |
| Vertical display / sync start / sync end / total | 1080 / 1084 / 1089 / 1125 |
| Sync polarity | Positive horizontal and vertical |
| Backlight | Level 5 of 10 |

These are DRM-reported settings, not measured DSI lane rate, internal VO timing
or optical refresh. The interface reported no physical panel dimensions or EDID.
The FPC pinout, DSI lane-to-contact mapping, backlight driver and supply voltages
still need component inspection or electrical tracing.

## Buttons and ADC wiring

The controls share **SAR ADC channel 0** at controller `0x0a108000`; they are
voltage-coded inputs rather than eight independently assigned GPIOs. The
preserved vendor tree polls every 10 ms and uses 0 µV for the released state.
Direct decoding of its big-endian property cells gives:

| Control label | Configured voltage | Vendor input code |
| --- | ---: | ---: |
| Bind | 200 mV | 73 / `0x49` |
| Back | 400 mV | 66 / `0x42` |
| Record | 600 mV | 77 / `0x4d` |
| Up | 800 mV | 87 / `0x57` |
| Left | 1,000 mV | 65 / `0x41` |
| Right | 1,200 mV | 68 / `0x44` |
| Enter | 1,400 mV | 69 / `0x45` |
| Down | 1,600 mV | 83 / `0x53` |
| `res` | 1,700 mV | 88 / `0x58` |

The `res` entry does **not** establish a ninth populated button. Its physical
contact/function is unresolved. The running diagnostic tree exposes the other
eight controls using different Linux key codes; those codes are software policy.
The idle channel read 0 mV. No individual button presses were recorded in this
session, so these voltages are firmware configuration rather than measured
press voltages. Resistor values, switch contacts and simultaneous-key behavior
remain unverified.

**ADC channel 1 measures the local supply.** The extracted application calls
`ar_hal_adc_get_millivolt(1)` and divides by approximately `0.048525214` in
`hamingGndGetVoltage` at `0x490a70`. That ratio is consistent with the documented
100 kΩ / 5.1 kΩ divider (`5100 / 105100`); resistor markings were not checked.
The live input was 576 mV at one read. A later scaled hwmon reading was 10,962 mV;
the samples were not simultaneous and neither was checked against a meter.
They do not identify the battery chemistry or nominal pack voltage.

## Buzzer

The preserved tree enables both eight-channel PWM controllers. Stock
`hamingGndInit` calls `boardCommBuzzerInit(8, 260000, 10)` at `0x490bf0`.
The helper maps global PWM 8 to the second controller, channel 0: physical
controller **`0x01002000`**, historically exposed as `pwmchip8/pwm0`.

The period is 260,000 ns, approximately 3.846 kHz. The worker computes duty as
`13000 × volume` ns for volume 0–10, reaching 50% at level 10, and gates enable
for the requested on/off intervals. This describes the vendor drive signal;
the transducer part, amplifier/transistor circuit, SoC pad and PCB contact are
not identified.

Only the backlight PWM controller was registered by the running diagnostic
image. No buzzer channel was enabled and no audible test was performed. A
missing live PWM device therefore does not contradict the stock buzzer mapping.

## Other wiring and interfaces

- **Status LEDs:** the vendor tree enables SPI at `0x01102000`, chip select 0,
  with a 20 MHz device limit. The extracted board initialization selects
  6.25 MHz. Earlier stock reconstruction established GRB order and three pixel
  slots, encoding zero as `0xc0` and one as `0xfc`. The physical pixel count and
  color behavior were not retested here.
- **Radio and card:** `0x01b00000` is the four-bit SDIO radio host;
  `0x01c00000` is the four-bit removable-card host. A 119 GiB SDXC card enumerated
  during this boot. Linux `mmc0`/`mmc1` numbering can differ from these physical
  controller names. GPIO100 maps to the stock SD I/O regulator and is shared
  with the panel; independent SD power cycling cannot be assumed.
- **Clock:** I2C0 at `0x01200000`, address `0x68`, bound to `rtc-ds1307` and
  returned a date. Backup-cell presence and time retention across power loss
  were not checked on this unit. Earlier reports of a removed battery apply
  only to that earlier experiment.
- **Console:** the preserved vendor tree selects UART0 at `0x01500000`,
  `ttyS0`, **1,152,000 baud**. TX/RX/ground test pads and signal voltage are
  not established. USB management is a separate connection.
- **USB:** the live USB network/serial functions provided inspection access.
  Their descriptors belong to the running diagnostic image and are not stock
  USB identity evidence.
- **Unresolved GPIO97/105:** the vendor `adc.sh` drives GPIO97 (bank 6/3) high;
  its electrical load is unknown. `hamingGndInit` configures GPIO105 (bank 6/11)
  as an output and raises it for hardware string `V2.1` or when hardware lookup
  fails. Its physical purpose is unresolved; neither line is assigned to a fan,
  charger or power latch without further evidence.

## Evidence identities and remaining work

The vendor DTB was read from the partition at `0x016a0000`; its FDT length is
19,064 bytes. The application was extracted offline from the 45 MiB partition
at `0x04400000`, through UBI into its LZ4 SquashFS volume. Extraction and
disassembly do not establish that this bank was booted during this session.

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| Preserved vendor FDT | 19,064 | `724487cfb80e5bf107409128da0e0dd19db7d3d6f1c99b0b0555ccbe5a5eeeea` |
| `userapp1` partition read | 47,185,920 | `4459314149691d41b3f9271f908182ee3c04997200ffb82354a5110689ef70d0` |
| `arlink_fpv` | 1,254,600 | `906e575def6767e53564a6a539e713c212d77be05ed478997d257885b0232bd8` |
| `libpn_qy45043a0.so` | 19,072 | `93fb18da9c919955109da6eb011958d8dae071d1f589e7b782d9a1e00530b8b6` |

The panel table is at library virtual address `0x12088`, 519 × 16 bytes,
SHA-256 `7ba893904fc3160c3cbd872f7a2c70b4de6bf859d056366557df20b338514a48`.
Its send helper at `0xce8` multiplies the delay field by 1,000 before `usleep`,
establishing milliseconds and the 800 ms Sleep-Out delay.

A complete physical schematic still needs PCB/package photographs, connector
pin numbering, continuity checks, measured button voltages and buzzer/output
confirmation. The maps above identify controller signals and stock software
actions; they are not a verified connector-level wiring diagram.

Related: [ADC and PWM registers](../soc/ar9311-analog-and-pwm.md),
[AR8030 SDIO transport](../protocols/vr04-sdio-transport.md),
[stock UI and controls](../protocols/vr04-stock-ui.md), and
[stock media graph](../systems/vr04-stock-media.md).
