# Avatar Moonlight VTX: Sirius host and radio architecture

[Devices](README.md) · [Documentation index](../../README.md)

**Scope:** stock Avatar Moonlight VTX firmware 39.44.18 and live observations
from 2026-12-06 to 2026-12-08. The AR9201 identification is supported by the
firmware and published module architecture; the package marking has not been
inspected. The separate DVR board in the Moonlight VTX kit is in the camera's
physical path. The camera routing below is reported by the device owner and
has not yet been independently traced on the PCB.

For chip-level findings independent of this device layout, see the
[AR9201 SoC study](../soc/ar9201.md).

## Hardware and software map

```mermaid
flowchart LR
    CAM[Camera sensor] -->|MIPI CSI| SPLIT
    subgraph DVR_BOARD[Separate DVR board in Moonlight VTX kit]
        SPLIT[MIPI CSI splitter]
        OTHER[Second splitter output: endpoint unverified]
        DVR[Polestar DVR SoC / Linux]
        SPLIT --> OTHER
    end
    SPLIT -->|MIPI CSI output to VTX board| CAMIF[AR9201 camera interface]
    CAMIF --> ISP[AR9201 ISP / media hardware]
    ISP --> CODEC[AR9201 video encoder hardware]
    subgraph SOC[Artosyn Sirius / AR9201-lineage SoC]
        LINUX[Two Cortex-A7 cores: Linux 4.9.38]
        RTOS[Another A7 core: FreeRTOS services]
        IPC[ICC / RPC and shared-memory facilities]
        BB[Dedicated OFDM baseband hardware]
        ISP
        CODEC
        LINUX <-->|/dev/baseband, /dev/bb_dev-0, /dev/icc| IPC
        IPC <--> RTOS
        RTOS <-->|PHY / MAC / RF control| BB
        RTOS <-->|media control| CODEC
    end
    LINUX -->|boot_assist loads a7_rtos0 at runtime| RTOS
    CODEC -->|encoded video through stock services| RTOS
    BB <-->|RF signal and register control; exact bus unverified| RF[External RF8003-family transceiver]
    RF <-->|2T2R RF paths| ANT[Amplifiers, filters, antennas]
```

This is a **functional** map, not a traced schematic or proof of zero-copy
buffer routing. **Owner-reported physical routing:** the camera first reaches
the DVR board's MIPI CSI splitter, and one splitter output feeds the AR9201
camera interface on the VTX board. The second output's endpoint, exact
camera-to-encoder buffer path and DVR recording path remain unverified. The RF
transceiver is a separate chip; its physical marking and control
bus have not been independently confirmed on this board. The live startup log
selects the `rf8003` software path, although some published module material
describes AR8003S.

## What each processor does

| Layer | Evidence and role |
| --- | --- |
| Linux | **Observed:** `SMP: Total of 2 processors activated`; `/proc/cpuinfo` and CPU `online` show two Cortex-A7 cores. Linux provides the application processes, USB networking, storage and update services. `fpv_ldy` opens camera, pipeline, H.264/H.265 encoder, and baseband device nodes. |
| RTOS boot | **Observed / firmware-derived:** stock `/local/shell/run.sh` invokes `boot_assist /dev/mmcblk0p15 --size0 0xC000000 --cmdline factory_dir=/local/factory/`. Linux logs the FreeRTOS RPC connection at 3.755 s and baseband device registration near 6.4 s. The [loader trace](../firmware/ar9201-rtos-architecture.md#loader-and-start-handshake) identifies image copying, the boot-address/ready handshake and a software-interrupt write; the earlier core parking/reset sequence remains untraced. |
| FreeRTOS | **Firmware-derived:** the raw A7 payload contains `phy_*`, `mac_*`, `mlme_*`, RF8003 initialization, video codec, camera, ISP, audio, RPC and memory-service code. These show available services, not that every service is active on Moonlight VTX. `FreeRTos@cpu3` is a diagnostic string; physical core assignment has not been independently measured. |
| RF8003 | **Observed / inferred:** live RTOS startup selects `chip_type rf8003` and controls RF enable/PA pins. No separate executable upload to the external transceiver was found. RF configuration and calibration are supplied through the factory JSON and RTOS register routines. The high-speed analog/digital boundary and register bus remain untraced. |

Published [AR9201 architecture material](https://opendevices.ru/wp-content/uploads/2025/06/04-ARTOSYN-final.pdf#page=6)
lists four Cortex-A7 cores. Two are assigned to
Linux in the live system and an RTOS image is started on another A7; the
remaining core's state is **unknown**. Do not infer that it is idle.

## Baseband API boundary

See the [detailed RTOS study](../firmware/ar9201-rtos-architecture.md) for
FreeRTOS V9.0.0 task organization, Linux ICC/ioctl formats, media buffer
ownership and hardware coordination.

The live `libar_bb.so` (46,092 bytes) is a Linux **client** library. Its
`ar_bb_open` opens `/dev/baseband`; a common wrapper sends ioctl
`0xc00c4110` with a 12-byte command descriptor. Its exported functions cover
start/stop, pairing, frequency and hopping, bandwidth, MCS, transmit power,
link status and data flow. Linux logs `/dev/baseband` and `/dev/bb_dev-0`
registration after connecting to the FreeRTOS RPC server. The current stock
path is therefore Linux application → client library/device nodes → RPC →
FreeRTOS radio service → AR9201 baseband/RF controls. The library is not a
standalone modem implementation.

## Firmware image boundary

The `a7_rtos0` eMMC image is 10,485,760 bytes, SHA-256
`966b6e3953e2c47df3fc40262d5ba4ec3580f8d7ff86cb6b85768d93c6b5e889`.
Its OTRA header at offset 0 declares a **4,890,364-byte** body starting at
`0x40`; bytes after `0x4a9f3c` are erased padding. The carved body SHA-256 is
`3d3cf8b64e0cf2ce678c6195181369dedd2b85b96238ef189b182136c22aea28`.
It is raw ARM code/data/tables, not a filesystem with independently named
radio and codec files. No separate RF8003 executable was identified. The
DVR/Polestar firmware in the Moonlight VTX kit has its own Linux and a named
`chagall.bin`; that file should not be attributed to the Sirius radio board.

The stock factory file `/local/factory/baseband/bb_factory_cfg.json` sets RF
and link parameters; it is configuration data, not executable modem firmware.

See the [Moonlight VTX radio study](../protocols/moonlight-radio.md) and
[host SDR decode](../experiments/moonlight-sdr-decoding.md). The existing
[AR8030 device study](../soc/ar8030.md) concerns a separate RISC-V radio
processor and its own firmware/loader; the two images are not interchangeable.
