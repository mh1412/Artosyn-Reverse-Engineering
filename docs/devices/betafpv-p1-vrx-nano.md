# BETAFPV P1 HD VRX Nano

[Devices](README.md) · [Documentation index](../../README.md) ·
[P1 Air](betafpv-p1-air.md) · [P1 / VR04 goggles](betafpv-vr04-hd-goggles.md)

The P1 HD VRX Nano is an AR9311-based ground receiver with an external HDMI
output. This page documents the owner-identified Nano connected on
**December 6, 2026**, its preserved stock **2.1.4.rel** firmware, and earlier
Nano hardware observations. It is separate from both the P1 Air transmitter
and the VR04 goggles with their built-in LCD.

## Identity and evidence

The running image was modified Linux 6.18.36 with modified radio software.
Its live device-tree model was `BETAFPV P1 Nano VRX (AR9311)`. Live driver names,
USB descriptors and display status are diagnostic observations, not stock
firmware identity. Inspection did not change firmware, boot selection, GPIO
outputs or display settings, and did not reboot the receiver.

The complete preserved `dtb0` and `userapp0` partition hashes matched the earlier
Nano backup exactly. Both reported zero uncorrectable ECC errors after reading.
The extracted stock `sdk_version.json` identifies `P1_GND_COMMON`, version
`2.1.4.rel`, hardware string `v2.0`. This string is firmware metadata, not a
verified PCB marking. Earlier `c401` / V2.3 / 2.0.8 VRX research must not be
silently substituted for this Nano's identity.

BETAFPV lists Standard and Nano under the P1_GND_VRX firmware family, and
distinguishes production Nano units shipping with 2.1.4 from beta units shipping
with 2.0.8. Shared firmware does not establish identical populated hardware.
[Official Nano firmware notes](https://support.betafpv.com/hc/en-us/articles/59073157673753-Firmware-for-P1-HD-VRX-Nano).

## Hardware inventory

| Block | Recorded finding | Evidence |
| --- | --- | --- |
| Application SoC | Artosyn AR9311 / Proxima-9311 platform | Preserved vendor tree and live peripheral map |
| CPU | Two Cortex-A53 r0p4 cores, AArch64 | Live implementer `0x41`, part `0xd03`, revision 4 |
| Memory | Diagnostic tree configures 256 MiB; Linux limit 148 MiB, media pool 107 MiB | Configuration, not a physical DRAM-capacity test |
| Flash | XTX SPI NAND, 128 MiB; 128 KiB erase, 2,048-byte pages, 128-byte OOB | Live NAND probe; exact package marking unverified |
| Radio | AR8030-family companion on four-bit SDIO; running ID `4152:8031` | Live enumeration and stock reset scripts |
| Decoder | Wave521C; stock codec image matches the studied P1/goggle blob | Extracted firmware SHA-256 |
| HDMI bridge | Lontium LT9611EX interface on I²C0 at `0x41` | Stock bridge library, earlier VRX research and live driver binding |
| Buttons | SAR ADC channel 0 ladder, enabled by GPIO97 | Preserved vendor tree and stock `adc.sh` |
| Buzzer | PWM controller `0x01002000`, channel 0 | Stock application and earlier Nano audible confirmation |
| Status LEDs | SPI-driven RGB chain at `0x01102000` | Stock reconstruction and earlier Nano color tests |
| Removable card | Four-bit SD host `0x01c00000`, I/O rail GPIO100 | Preserved vendor tree; no card enumerated in this inspection |
| RTC | DS1307-compatible device on I²C0 at `0x68` | Preserved tree and live RTC binding/read |

The preserved vendor tree declares a generic 1 GiB memory window, while its
boot arguments limit Linux to 148 MiB. The diagnostic live configuration uses
256 MiB with a 107 MiB media reservation and a 1 MiB loader reservation; Linux
reported 137,904 KiB usable memory. These are distinct configuration layers.

## Hardware connections

```mermaid
flowchart LR
    ANT["Antennas"] <-->|"RF"| RADIO["AR8030-family radio"]
    RADIO <-->|"Four-bit SDIO"| SOC["AR9311: decoder and VO"]
    SOC -->|"GPIO23: active-low reset"| RADIO
    SOC -->|"MIPI DSI"| HDMI["LT9611EX HDMI bridge"]
    SOC <-->|"I²C0: address 0x41"| HDMI
    SOC -.->|"GPIO96: reset candidate"| HDMI
    HDMI -.->|"GPIO94: IRQ from earlier VRX map"| SOC
    HDMI --> OUT["Mini HDMI output"]
    SOC -->|"GPIO97: keypad enable"| KEYS["Button resistor ladder"]
    KEYS -->|"SAR ADC channel 0"| SOC
    VIN["Supply divider"] -->|"SAR ADC channel 1"| SOC
    SOC -->|"PWM 0x01002000, channel 0"| BEEP["Buzzer drive"]
    SOC -->|"SPI 0x01102000"| LED["RGB status LED chain"]
    SOC <-->|"I²C0: address 0x68"| RTC["DS1307-compatible RTC"]
    SOC <-->|"Four-bit SD host"| SD["Removable SD card"]
    SOC -->|"GPIO100: SD I/O rail"| SD
    SOC <-->|"QSPI"| NAND["XTX SPI NAND"]
    SOC <-->|"USB"| USB["Management connection"]
```

Dashed connections retain the HDMI GPIO evidence limits below. The diagram is
a functional wiring map, not a connector pinout or traced regulator schematic.
GPIO numbers belong to the AR9311 host, not the companion radio.

## GPIO wiring

Global numbers follow the vendor bank layout: bank B begins at 23 and bank G
at 94. These are not PCB connector contacts or SoC package-ball numbers.

| Global GPIO | Bank/line | Function or stock action | Evidence boundary |
| --- | --- | --- | --- |
| 23 | B0 | Radio reset, low asserts and high releases | Preserved `rst_ar813x.sh` and release script |
| 42 | B19 | Shared ground-unit initialization drives low | Actual Nano load untraced; do not label it an LCD scan strap here |
| 94 | G0 | HDMI interrupt in earlier VRX map | Current diagnostic driver polls; Nano physical connection not independently traced |
| 96 | G2 | HDMI reset candidate | Preserved LT9611EX library contains a hardcoded GPIO96 reset-probe sequence; diagnostic binding uses it |
| 97 | G3 | Keypad enable, high | Preserved `adc.sh` explicitly exports, drives high and unexports it |
| 100 | G6 | SD I/O voltage selection | Vendor `vqmmc sdmmc1`: high selects 3.3 V, low selects 1.8 V; not a complete card-power map |
| 105 | G11 | Shared ground-unit code configures output | Nano load and board-specific use unresolved |
| 107 | G13 | Shared ground-unit initialization drives low | Nano function unresolved; not the confirmed HDMI reset assignment |

The library's GPIO96 probe routine at `0x1cd4` waits 10 ms after setting output
direction, writes high, waits 10 ms, writes low for 100 ms, then high and waits
500 ms. This corroborates the earlier reset inference. The library also has
a configurable GPIO initialization path; finding the probe routine does not
prove which path the stock Nano executes or establish measured pin timing.

## HDMI output

The control bus is **I²C0 at `0x01200000`, address `0x41`**, with 400 kHz timing
in the preserved vendor tree. The stock package contains `libpn_lt9611ex.so`;
the live driver bound at `0-0041`. The exact package marking was not inspected.
This is a different interface from the Ascent VRX's LT9611-compatible bridge
at I²C1 `0x3b`; its reset GPIO and register operations must not be reused here.

Earlier VRX research recovered a five-byte bridge command interface for output
control, hotplug and EDID. The bridge handles HDMI-side display discovery.
The Nano uses MIPI-DSI video from the AR9311; the earlier VRX mode study describes
four lanes for 1080p60, but exact stock Nano lane timing and burst/sync-event
selection were not measured in this inspection.

The December 6 DRM connector reported **disconnected**, no modes and an empty
EDID. This establishes no new visible-output result. Earlier Nano recovery
notes record the owner's confirmation that stock video, buttons and buzzer
worked; later diagnostic HDMI testing required an output-mode override when
EDID supplied no modes. Those are separate observations.

The vendor's 2.1.4 release notes add 720p HDMI output and describe switching
between 1080p and 720p using Down plus Back, followed by an automatic restart.
That mode change was not performed here.
[Official output-mode notes](https://support.betafpv.com/hc/en-us/articles/59073157673753-Firmware-for-P1-HD-VRX-Nano).

## Buttons and supply ADC

The stock keypad is a resistor ladder on **SAR ADC channel 0**, not the external
I²C ADC used by Ascent. GPIO97 enables it. The vendor tree polls every 10 ms,
with 0 µV representing release:

| Control label | Configured threshold | Vendor input code |
| --- | ---: | ---: |
| Bind | 200 mV | 73 / `0x49` |
| Back | 400 mV | 66 / `0x42` |
| Record | 600 mV | 77 / `0x4d` |
| Up | 800 mV | 87 / `0x57` |
| Left | 1,000 mV | 65 / `0x41` |
| Right | 1,200 mV | 68 / `0x44` |
| Enter / center | 1,400 mV | 69 / `0x45` |
| Down | 1,600 mV | 83 / `0x53` |
| `res` | 1,700 mV | 88 / `0x58` |

These are firmware thresholds, not individual switch measurements. Earlier
Nano notes record working buttons and Bind; the `res` entry does not establish
a ninth physical control. The December 6 channel-0 reading was 0 mV at idle.
No button sequence was requested, and no resistor values or simultaneous-key
behavior were measured.

**Channel 1 senses the local supply.** The preserved application's
`hamingGndGetVoltage` at `0x490a70` reads channel 1 in millivolts and divides by
approximately `0.048525214`, truncating to an integer. This agrees with the
reconstructed 100 kΩ / 5.1 kΩ divider ratio; physical resistor markings remain
unchecked. The diagnostic driver reported 11,125 mV supply and 46.732 °C on-chip
temperature. A later channel-1 sample was 574 mV at the ADC. These samples were
not simultaneous or meter-calibrated and do not specify an allowable supply
voltage range.

## Buzzer and status LEDs

Stock `hamingGndInit` calls `boardCommBuzzerInit(8, 260000, 10)` at `0x490bf0`.
Global PWM 8 maps to **channel 0 of the second controller, `0x01002000`**; the
period is 260,000 ns, approximately 3.846 kHz. Earlier Nano tests confirmed
audible PWM8 tones, and the owner separately confirmed the stock buzzer worked.
The standard VRX HD's earlier silent test must not override those Nano results.

No PWM controller was registered by the running diagnostic image during this
inspection, and no new tone was generated. Absence of a live PWM sysfs entry
does not contradict the stock mapping. The buzzer part, amplifier/transistor
circuit and physical SoC pad remain unidentified.

The VRX LED study identifies **SPI1 at `0x01102000`, CS0, mode 3, 6.25 MHz**,
with GRB order and three encoded pixel slots. Each color-data bit is expanded
to a SPI byte, `0xc0` for zero and `0xfc` for one. Earlier Nano tests confirmed
LED operation. This does not independently establish the number of visible
emitters in the current enclosure. No LED color or brightness was changed here.

## Radio, storage, RTC and USB

The radio uses SDIO host `0x01b00000`; the removable-card host is `0x01c00000`.
Linux MMC numbering can change: this diagnostic boot enumerated the radio as
`mmc1`. GPIO100 controls SD I/O voltage, not a demonstrated independently
switchable card-core supply. The antenna feeds, PA/LNA controls and radio-local
GPIO routing still require physical tracing.

The preserved vendor tree and current partition map describe different layers
of the boot configuration. The live map exposes paired kernel, DTB and
application banks, separate factory storage and persistent `usr_data`.
This inspection verified only the complete preserved `dtb0` at `0x01640000`
and `userapp0` at `0x01700000`; it is not a whole-chip integrity or stock-boot
test. See the related [P1 boot/NAND study](../firmware/p1-boot-and-recovery.md)
for shared boot concepts, retaining each board's actual layout.

The DS1307-compatible RTC at I²C0 `0x68` returned a date/time and supplied the
diagnostic system clock at boot. Backup-cell presence and retention across
power loss were not tested. UART0 is configured at 1,152,000 baud, 8N1; its
physical TX/RX/ground pads and electrical levels remain unmapped.

Stock startup selects USB VID:PID `1d6b:0101` with RNDIS, MTP and serial
functions. Earlier stock Nano enumeration recorded Sirius at that ID. The
current diagnostic USB identity is different and is not a vendor descriptor.
USB/HDMI connector solder contacts, power routing and ESD circuitry were not
traced in this study.

## Identified firmware artifacts

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Preserved `dtb0`, full partition | 393,216 | `1f56aca51eb93e705d86c467cb3e469dd532be8ab600eb76971f7e29cb2d8685` |
| Preserved `userapp0`, full partition | 47,185,920 | `a95474deb011f99e364f6118559705cc524dcd3bfc22b6c2c54ed4f99ea003a3` |
| 2.1.4 `arlink_fpv` | 1,254,600 | `4a39baf33921428af7ef41c8607be31a84c4fc3a558c03cff339a4508a6cddd5` |
| 2.1.4 `libpn_lt9611ex.so` | 42,528 | `eac4a5a6f5194fba64a8221296013960e1e182e4cd31d556de14cb42641b43b5` |
| Decompressed `chagall.bin` | 999,616 | `308b96351168cc7dbbe936de1490f9ab553aa9ae7e1679d8e9a8c4ab8cd5bf86` |

The first two hashes were computed on the connected Nano and matched the saved
backup. The remaining hashes identify files from that backup's stock extraction.
The codec hash matches the studied P1 Air/goggle image, not the Ascent codec.

## Open wiring questions and related studies

Physical connector/test-pad numbering, bridge IRQ/reset continuity, GPIO42/105/107
loads, buzzer circuitry, LED population, supply limits and RTC backup power
remain unresolved. Individual key-voltage measurements, SD-card operation and
a fresh stock HDMI/RF video test were not performed during this inventory.

- [P1 / VR04 goggles: LCD and board wiring](betafpv-vr04-hd-goggles.md)
- [P1 Air and SC231AI camera](betafpv-p1-air.md)
- [AR9311 platform and GPIO numbering](../soc/ar9311-platform.md)
- [ADC, temperature and PWM hardware](../soc/ar9311-analog-and-pwm.md)
- [AR8030 companion radio](../soc/ar8030.md)
- [P1 calibration and persistent storage](../firmware/p1-calibration-and-settings.md)
