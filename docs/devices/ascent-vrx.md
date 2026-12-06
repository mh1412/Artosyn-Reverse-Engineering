# Ascent VRX / Gnd485

[Devices](README.md) · [Documentation index](../../README.md)

## Identity and scope

The standard Ascent VRX uses an Artosyn Proxima-9311 application SoC and a
separate AR8030-family radio/baseband device. This study concerns Gnd485, not
the RK3568-based VRX Pro.

The initial receiver identified as `Ascent_VRX`, board
`FPV-Ascent-Gnd-485-V1.2-1.0`, running `Ascent_G_Gnd_17_5_3`.
Architecture observations were collected on 2026-10-05. Later work used
18.21.10; results from those versions must retain their individual scope.

## Evidence and board scope

The wiring below combines the preserved **18.21.10** startup script and backend,
the **17.5.8** vendor device tree and UI, earlier physical button/beeper tests,
and a read-only inventory on **2026-12-06**. That inventory ran a modified Linux
6.18.36 image; its device tree and driver reports are corroborating evidence,
not a capture of stock boot behavior. The retained vendor root identifies
`BOARD_TYPE=Gnd485`, `APP_VERSION=18.21.10`, build `202608141800`.

Stock-script comments identify intended signals, but shared LCD/Wi-Fi labels do
not prove that the corresponding component is fitted to this HDMI receiver.
The map gives host GPIOs and peripheral connections; physical connector pin
numbers and a complete traced schematic are still unavailable.

## Platform

| Component | Recorded observation |
| --- | --- |
| Application SoC | Live DT compatible `artosyn,proxima-9311` |
| CPU | Two Cortex-A53 cores; observed 800 MHz with performance governor |
| Stock OS | Linux 4.9.38, AArch64, BusyBox 1.25.0 and glibc 2.25 |
| Memory | Live DT describes 512 MiB; 256 MiB Linux region and 256 MiB vendor media region |
| Storage | Driver reports 128 MiB GigaDevice SPI NAND |
| Radio | Separate AR8030-family device; running SDIO ID `4152:8031` |
| Radio host driver | `sdio_artosyn` |
| USB | Management serial and USB networking functions |
| Display | Four-lane MIPI-DSI to an external Lontium HDMI bridge |
| Menu buttons | External I²C ADC at bus 3, address `0x54` |
| LINK button | Separate active-low GPIO2 input |
| Buzzer | Channel 0 of PWM controller `0x01000000` |
| Status LED | GPIO103, enabled low by the stock script |
| Local sensing | SAR ADC channel 1 for supply; on-chip temperature engine |

The memory result describes the live configuration and allocation, not a
destructive physical DRAM capacity test. An earlier reference DT described a
different memory range and should not override the live board observation.

## Hardware connections

```mermaid
flowchart LR
    RF[RF / antennas] <--> RADIO[AR8030-family radio]
    RADIO <-->|4-bit SDIO| SOC[AR9311]
    SOC -->|VO / four-lane DSI| HDMI[HDMI bridge]
    SOC <-->|I²C1: 0x3b| HDMI
    HDMI --> OUT[HDMI connector]
    KEYS[Menu key ladder] --> ADC[External ADC: 0x54]
    ADC -->|I²C3| SOC
    LINK[LINK switch] -->|GPIO2| SOC
    SOC -->|PWM 0x01000000: channel 0| BEEP[Buzzer drive]
    VIN[Supply divider] -->|SAR ADC channel 1| SOC
    SOC <-->|QSPI| NAND[SPI NAND]
    SOC <-->|SD host| SD[Removable card]
    SOC <-->|USB role / mux| USB[Management USB]
```

The ADC model, ladder resistor values, buzzer driver circuit and physical
DSI/SDIO pin ordering have not been traced. AR8030 firmware GPIO numbers belong
to the radio device and must not be substituted for the AR9311 host numbers.

### Host GPIO wiring

The global numbers below use the vendor's bank layout, not package-ball or
connector-pin numbers. For example, bank B starts at 23, C at 45 and G at 94,
so **G8 is GPIO102**, not GPIO8. See the
[GPIO register and numbering map](../soc/ar9311-platform.md#gpio-registers-and-numbering).

| Global GPIO | Bank/line | Signal or connection | Evidence and behavior |
| --- | --- | --- | --- |
| 2 | A2 | LINK / pairing switch | Stock backend reads low as pressed; separate physical press trace confirmed it |
| 3 | A3 | Radio reset | Stock `ar8032_rst` label; driven high to release reset; board reconstruction identifies active-low reset |
| 4, 5, 6 | A4, A5, A6 | `hwID1`, `hwID2`, `hwID3` | Stock script configures inputs; strap truth table is unresolved |
| 9 | A9 | USB role selection | Stock `usb_id`: 0 = host, 1 = device; initialized high |
| 10 | A10 | USB path switch | Stock comment: 0 = debug, 1 = `ar8032`; initialized low |
| 12 | A12 | Radio 3.3 V rail enable | Prior board reconstruction assigns high enable and 100 ms startup delay; absent from the examined application startup script |
| 14 | A14 | SD supply enable | Stock `SD1_WP_SDIO1_PWREN`, driven high |
| 35 | B12 | Radio I/O voltage selector | Vendor DT regulator: high selects 3.3 V, low selects 1.8 V |
| 36 | B13 | SD I/O voltage selector | Vendor DT regulator: high selects 3.3 V, low selects 1.8 V |
| 41 | B18 | RF power enable | Stock `rf enable`, driven high; reconstructed supply topology places it upstream of the radio rail |
| 42 | B19 | `wifi_power_en` | Stock script drives low; fitted load and circuit remain untraced |
| 103 | G9 | LED enable | Stock comment explicitly says 0 = LED on; initialized low; LED color/driver topology unresolved |
| 104 | G10 | `3V3_WIFI_ENABLE` | Stock script drives high; shared label does not establish a fitted Wi-Fi module or fan control |
| 105 | G11 | `LCD_UPDN_3V3` / UD | Stock script drives low; actual load on Gnd485 unresolved |
| 106 | G12 | HDMI bridge interrupt input | Stock `LT9611_INT_input`; also carries shared `LCD_SHLR` label; configured input, not the LINK button |
| 107 | G13 | HDMI bridge reset | Stock `LT9611_RSTN`: driven low, then high, followed by a 300 ms wait |

GPIO107's stock low-to-high sequence is the relevant electrical observation.
An active-high descriptor in a reconstructed driver configuration does not
establish that the bridge's reset input is electrically active high.

The following additional connections appear in the **17.5.8 vendor DT**. They
are firmware descriptions, not confirmation of populated components or tested
connector outputs:

| Global GPIO | Bank/line | Vendor description | Validation boundary |
| --- | --- | --- | --- |
| 65 | C20 | SPI IMU chip select | SPI controller `0x01102000`; `tdk,mpu6509`, mode 3, maximum 1 MHz |
| 70 | C25 | IMU interrupt | Same bank as chip select; interrupt flag describes high-level triggering |
| 102 | G8 | USB OTG 5 V VBUS regulator enable | Host-mode power path has not been electrically verified |

Stock startup loads MPU6509 modules, which supports the firmware configuration
but does not establish an installed or functioning IMU.

### Menu buttons and LINK

The seven menu controls share an external ADC on **I²C3**, controller
`0x01206000`, configured for 400 kHz, at 7-bit address **`0x54`**. The stock read
writes register pointer `0x00`, then reads two bytes with a combined transaction.
For the big-endian returned word:

```text
code = (word >> 4) & 0xff
key_mV = trunc(code × 3300 / 256)
```

These are ADC-derived millivolts, not independent multimeter measurements. The
stock path collects ten usable readings, discards the minimum and maximum,
and averages the remaining eight. It also applies its key ADC offset and uses
nominal windows of ±89 mV. The
Gnd485 board-485/project-type-2 branch uses this mapping:

| Physical control | Stock nominal mV | Earlier manual press trace, mV |
| --- | ---: | ---: |
| REC | 400 | 386 |
| UP | 800 | 786 |
| LEFT | 1000 | 992 |
| RIGHT | 1200 | 1185–1198 |
| OK | 1400 | 1392 |
| DOWN | 1600 | 1585–1598 |
| ESC | 1800 | 1778 |
| Idle | 0 | 0 |

The generic 600 mV ESC entry is not the board-485 mapping. A transient 464 mV
sample occurred while releasing LEFT, illustrating why a single threshold
sample is insufficient to classify a press.

LINK is independent: **GPIO2 reads 1 released and 0 pressed**, while the menu
ADC stayed at zero during its measured press. The stock backend distinguishes
short release from an approximately eight-second hold used for an upgrade
path. GPIO106 is the HDMI bridge input, not LINK.

The December 6 inventory repeated only the known ADC register read and returned
`00 00` at idle. It did not repeat the manual press sequence or long-hold action.

### Buzzer and PWM

Gnd485's buzzer uses **channel 0 of controller `0x01000000`**. The stock script
accesses it as `pwmchip0/pwm0`; chip allocation numbers can change between
kernels, so the controller address and channel are the durable identification.
This differs from the VR04 goggle buzzer on controller `0x01002000`.

| Stock source | Period / frequency | Duty and duration |
| --- | --- | --- |
| 18.21.10 startup script | 1,000,000 ns / 1 kHz | 100,000 ns = 10%, enabled for 5 ms, then disabled |
| 17.5.8 UI short feedback | 1,000,000 ns / 1 kHz | Volume-dependent 1–11%, 5% fallback, 40 ms |
| 17.5.8 UI fixed feedback | 1,000,000 ns / 1 kHz | 20%, 100 ms |
| 17.5.8 UI duration-controlled feedback | 1,000,000 ns / 1 kHz | 50%, caller-supplied duration |

An earlier bounded test at 1 kHz and 20% duty produced two short pulses and one
long pulse; the operator confirmed that exact audible pattern. PWM was disabled
and unexported afterward. This confirms the audible output path, but not the
transistor wiring, buzzer part number or a calibrated relationship between duty
and loudness. No beep was generated during the December 6 inventory.

The stock script also enables **channel 5** of the first PWM controller at
**50 kHz, 95% duty** (`period=20000`, `duty=19000` ns), under shared `LCD_A` /
`LCD_K` comments. Its physical load on this HDMI receiver remains unidentified.
It must not be labeled a proven fan or LCD-backlight connection.

### HDMI display wiring

The receiver drives an external HDMI bridge, rather than the VR04's built-in
LCD. Its reported marking is **LT9511 / C1311133B**; software uses the
LT9611-compatible register interface, with identity bytes `17 02 e2`.

| Connection | Recorded wiring |
| --- | --- |
| Video input | AR9311 VO → MIPI-DSI, four RGB888 data lanes |
| Control bus | I²C1, controller `0x01202000`, 400 kHz, address `0x3b` |
| Reset | GPIO107 / G13, stock low → high sequence |
| Interrupt | GPIO106 / G12, configured input; examined diagnostic Linux path polls connector status |
| Video output | External HDMI connector; physical connector-to-bridge routing not traced |
| Supply rails | Reconstructed 1.8 V / 3.3 V fixed-rail definitions; not measured regulator sequencing |

The December 6 driver bound at `1-003b`, reported revision `e2`, and logged
1920×1080 input with vertical total 1125. That inventory is not a new optical
output or EDID validation. The [stock display timing study](../systems/ar9311-display-pipeline.md)
contains the recovered DSI clock, lane-rate and timing register values.

### Supply sensing, temperature and fan

The board reconstruction assigns local supply measurement to **on-chip SAR ADC
channel 1**, separate from the external key ADC. The preserved 18.21.10
`fpv_gnd_fitting_raw_voltage` function implements this board-485 conversion:

| Raw ADC code | Fitted supply voltage, mV |
| --- | --- |
| `raw <= 476` | `trunc(53.53 × raw - 12415.2)` |
| `477 <= raw <= 671` | `trunc(44.8 × raw - 8260.26)` |
| `raw > 671` | `trunc(48.47 × raw - 10810.4)` |

The 150 mV adjustment in another project branch does not apply to Gnd485.
These are stock software calibration coefficients, not a measured divider
schematic or a specification of safe input-voltage limits. The December 6
inventory reported `vin=8033 mV` and on-chip temperature `58.436 °C` through the
diagnostic hwmon driver. Neither reading was independently calibrated during
that inventory. Local receiver sensing also differs from remote air-unit
voltage/temperature telemetry.

**Fan wiring remains unresolved.** An earlier investigation recorded a fan
that ran at constant speed under stock firmware but stopped under a diagnostic
image. Applying the stock PWM5 setting did not start it. Holding GPIO104 high
also did not start it; the original states were restored. No fan-specific
control was identified in the inspected stock scripts, modules or backend.
Those negative tests do not prove either signal is unrelated to the fan, or
identify whether its missing prerequisite is power, enable or another circuit.
Connector pin count, supply voltage, switching device and any tach/PWM line
still require physical tracing.

### Radio, storage, USB and remaining connectors

| Path | Host connection and control | Limits of the map |
| --- | --- | --- |
| AR8030-family radio | SDIO host `0x01b00000`, four data bits; reset GPIO3, radio rails GPIO12/41, I/O selector GPIO35 | RF switch/PA/LNA and antenna-feed routing are not a traced schematic |
| Removable SD | Host `0x01c00000`; supply GPIO14, I/O selector GPIO36 | Socket pin numbers, detect/write-protect routing and tested UHS behavior are incomplete |
| SPI NAND | QSPI controller `0x01e00000`, GigaDevice 128 MiB | Exact marking suffix/package pinout remains unresolved; see flash identification below |
| Management USB | DWC2 `0x08000000`; role GPIO9, path select GPIO10 | Stock script selects device/debug path; physical mux and connector pinout untraced |
| Debug UART | UART0 `0x01500000`, nominal 1,152,000 baud, 8N1 | Board pad numbering and definitive electrical-level measurement remain open |

The measured diagnostic SDIO/SD profile used 3.3 V, four-bit buses with card
clocks capped at 50 MHz. The older vendor DT advertises additional SD/UHS
capabilities, so that diagnostic limit is not a claim about every stock mode.
Stock USB setup provides RNDIS networking and CDC serial, with VID:PID
`1d75:0101`; this describes the selected management path, not radio USB wiring.

An internal RTC investigation did not establish a working counter or retained
time on Gnd485. The external DS1307 found on P1/VR04 goggles must not be assumed
present here. See [RTC observations](../soc/ar9311-platform.md#rtc-investigation).

## Software architecture

BusyBox init starts the filesystem and application scripts. The vendor stack
includes radio firmware loading, `daemon_sdio`, the `ar_ldy_gnd` backend,
management services and a Qt framebuffer UI. Clean-mode selection provides a
separate maintenance/update path.

The detailed [stock service architecture](../systems/ascent-stock-architecture.md)
maps process/socket ownership, Binder/CUSE media services, memory and persistent
mounts. `/tmp/fpvdata` is UBIFS-backed persistent storage despite its pathname;
it differs from the RAM copy of the USB updater.

The 17.5.3 architecture capture was taken after access modifications: a password
startup wrapper and an explicitly selected 17.5.8 continuation script were in
the boot path. It therefore records a modified running system, not a pristine
17.5.3 startup trace.

The [access study](../firmware/ascent-root-access.md) distinguishes the uninstalled
rootfs patch, the 17.5.3 startup wrapper and later reboot-verified 18.21.10
passwd/shadow overlays. [Startup hooks](../firmware/ascent-startup-hooks.md)
document the tested one-shot clean-mode route and its normal-boot boundaries.

## Compressed-video extraction

A passive capture of the receiver's existing loopback TCP session exposed
compressed video before the receiver decoded it:

```text
VTX encoder → RF → daemon_sdio → TCP 50000 → ar_ldy_gnd
                                      │
                                passive copy
                                      ↓
                        TCP reassembly and deframing
                                      ↓
                             HEVC → host decoder
```

The experiment decoded 316 frames of 1920×1080 HEVC Main video on the host.
Vendor metadata reported 60 fps; the sample was remuxed at that rate without
re-encoding. Its raw elementary stream did not supply container timestamps,
so the playback rate alone is not a measured RF cadence or latency result.

The [stock compressed-video study](../systems/ascent-groundstation.md) records
the passive capture, framing, decoder bootstrap requirements and evidence
boundaries in detail.

## Debug UART

The initial [UART0 investigation](../experiments/ascent-uart0.md) found that the
original CP2102 adapter clamped a requested 1,152,000 baud to 1,000,000. No
tested rate produced readable console text. A boot-burst scope measurement
supported approximately 1.15 Mbaud and likely 1.8 V signaling, conditional on
probe attenuation. Post-boot adapter garbage was not established console traffic.
Later [U-Boot access](../firmware/gnd485-ram-boot.md) did obtain a usable console;
the early adapter failure does not mean UART0 is unavailable.

## Flash identification

The reported marking was GigaDevice, `AJ2507`, `5F1GM7RFWIG`. The original
lookup identified the GD5F1GM7R family but did not resolve the RF ordering suffix.
The lot/date interpretation of `AJ2507` was not verified.

The recorded GD5F1GM7RE family reference specifies 1 Gbit main data, nominal
1.8 V (1.7–2.0 V), SPI x1/x2/x4 and 2-KiB pages. Its Linux definition uses
manufacturer/device ID `c8 81`, 128-byte OOB, 64 pages per block and 1,024 blocks:
128 MiB main data or 136 MiB with all OOB. These family facts do not establish
the exact package/pinout or programmer configuration for the unresolved marking.

The saved live boot log adds evidence beyond the original marking-only study:
it identifies GigaDevice SPI NAND, reports 128 MiB / 128-KiB erase / 2,048-byte
page / 128-byte OOB, and logs repeated `c8 81` ID bytes. The same probe sequence
first reports a failed NOR probe and all-zero intermediate NAND ID, then changes
B0 from `0x11` to `0x51` before another ID-like read. These lines require their
operation context; they are not all independent part identifications. This is
driver-log evidence, not a standalone programmer read or exact RF-suffix proof.

Flash-family supply voltage and UART voltage are separate evidence. Supply-only
level conversion does not establish matching clock/data I/O levels. The
[Sky482 Winbond repair](../firmware/sky482-nand-layout.md) concerns a different
chip/controller layout. The [Gnd485 NAND study](../firmware/gnd485-nand-and-gpt.md)
distinguishes logical MTD readback from an OOB-inclusive physical dump.

## Identified firmware artifacts

These hashes identify the offline evidence used for the wiring study. They are
individual artifacts, not a whole-device stock-restoration claim.

| Artifact | Bytes | SHA256 |
| --- | ---: | --- |
| Preserved 18.21.10 `ar_ldy_gnd` | 4,163,312 | `243c11864d266caebdc76d9c4357ca6517fd1afdbbfcbaf9d6c59c113d6d6216` |
| Preserved 18.21.10 `run.sh` | 6,658 | `a5723f47884216070b6db75e39548db31f711f88c8e121bc6afa6f259fe89c76` |
| 17.5.8 padded `dtb.bin` component | 393,216 | `10021643622ae949d8892152ea0b0ac2e281db5c292eabd7d8b6fa52e120970d` |
| 17.5.8 `GlassesUI` | 19,145,376 | `ff7d03aa946239b48a96c2cf880ba6e307d63eef83a3ac64270a4e9f7983b84b` |

Useful 18.21.10 backend symbols are `i2c_read_2byte` at `0x418d08`,
`get_i2c_key_voltage_average_mv` at `0x41cad8`, `check_bb_match_gpio_key` at
`0x41ccf4`, `Fxn_key_i2c_detect` at `0x41cdac`, and
`fpv_gnd_fitting_raw_voltage` at `0x4192f8`. The 17.5.8 UI's beeper helper is at
`0x487110`. Addresses apply only to their identified binaries.

## Related studies

- [AR9311 CPU, media and platform](../soc/ar9311.md)
- [GPIO registers and platform peripherals](../soc/ar9311-platform.md)
- [ADC, temperature and PWM hardware](../soc/ar9311-analog-and-pwm.md)
- [Stock HDMI display timing](../systems/ar9311-display-pipeline.md)
- [AR8030 stock radio firmware](../soc/ar8030.md)
- [System video paths](../systems/video-paths.md)
- [Firmware and update boundaries](../firmware/architecture-and-updates.md)
- [NAND/GPT layout and environment](../firmware/gnd485-nand-and-gpt.md)
- [U-Boot access and source-kernel RAM boot](../firmware/gnd485-ram-boot.md)
- [Stock backend commands and telemetry fields](../protocols/ascent-backend-control.md)
- [18.21.10 serial/MSP forwarding](../protocols/ascent-stock-msp.md)
