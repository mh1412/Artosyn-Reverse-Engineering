# AR9201 FreeRTOS architecture on Moonlight VTX

[Firmware](README.md) · [AR9201 SoC](../soc/ar9201.md) · [Documentation index](../../README.md)

**Scope:** Avatar Moonlight VTX stock firmware 39.44.18. Static reconstruction
on 2026-12-08, checked against saved Linux process observations and RTOS logs
from 2026-12-06 to 2026-12-08. No new device execution or register writes were
performed for this study. Findings apply to this firmware, not every AR9201
product. Function names recovered from diagnostic strings are attributed by
code references; this is not a recovered vendor source tree or complete symbol table.

The VTX uses an **asymmetric multiprocessing** arrangement: Linux runs the
application and operating-system services, while another Cortex-A7 runs a
FreeRTOS image containing device services, media pipelines, and radio control.
Dedicated camera, codec, DMA and baseband hardware performs the heavy data
processing. The RTOS schedules and coordinates that hardware; it does not
implement all image processing or modulation as ARM software.

## Architecture within the RTOS

```mermaid
flowchart TB
    subgraph LINUX[Linux on the VTX SoC]
        APP[fpv_ldy and stock control applications]
        LIB[libmultimedia / libar_bb / libartosyn]
        PROXY[RPC device proxies and ICC driver]
        APP --> LIB --> PROXY
    end
    PROXY <-->|Requests, responses, events and buffer metadata| ICC
    subgraph RTOS[FreeRTOS V9.0.0 on another Cortex-A7]
        ICC[ICC shared-memory receive and client dispatch]
        RPC[rpc_fs remote-device registration and request workers]
        LAUNCH[Application launcher / driver initialization]
        MEDIA[Pipeline and element framework]
        CAM[Camera server and ISP workers]
        VPU[Codec control and completion workers]
        RADIO[Baseband command router / PHY / MAC / MLME]
        MEM[Buffer pools / reference counting / DMA memory / SMMU]
        ICC <--> RPC
        LAUNCH --> RPC
        RPC <--> MEDIA
        RPC <--> CAM
        RPC <--> VPU
        RPC <--> RADIO
        MEDIA <--> CAM
        MEDIA <--> VPU
        MEDIA <--> MEM
        CAM <--> MEM
        VPU <--> MEM
        RADIO <--> MEM
    end
    CAM <-->|Control, statistics, interrupts| ISP[Camera interface and ISP hardware]
    VPU <-->|Commands and completion interrupts| CODEC[Video codec hardware]
    RADIO <-->|MMIO and interrupts| BB[OFDM baseband hardware]
    RADIO -->|RF initialization and calibration| RF[External RF8003-family transceiver]
    BB <--> RF
```

The diagram identifies functional dependencies. It does not establish a direct
camera-to-radio buffer route, the number of runtime threads in each block, or
which generic SDK services are active on this product.

## 1. Boot, execution environment and core handoff

The image contains the literal `FreeRTOS V9.0.0` at payload offset `0x4009a0`.
Source-path suffixes identify an `ARM_CA7` GCC port and `heap_3.c`; diagnostics
also show custom heap tracking, DMA allocation and task backtracing. Retained
API names include `xTaskCreate`, `xQueueGenericCreate`, `vTaskList` and an
`osThread*` wrapper layer. Thus this is a FreeRTOS-based SDK with additional
services, not a Linux kernel embedded in the RTOS partition.

Stock Linux startup selects board/factory configuration, merges user settings,
then invokes:

```sh
boot_assist /dev/mmcblk0p15 --size0 0xC000000 \
  --cmdline factory_dir=/local/factory/
```

`0xC000000` is the 192 MiB size argument for the boot memory setup; it is
**not the RTOS executable size**. The application later waits for
`/dev/ar_lancher` (vendor spelling) before starting `fpv_ldy`. There is a
matching launcher registration path inside the RTOS.

### Loader and start handshake

The Linux `boot_assist` ELF provides a stronger trace than the startup strings:

| Code or field | Recovered operation |
| --- | --- |
| `boot_load_img`, ELF VA `0x1201c` | Reads the 64-byte OTRA header; checks the magic and body byte sum; maps the header-specified address through `/dev/mem`; copies the body from a temporary allocation into that mapping. |
| Image header `+0x0c` | Contains `0x8a000800`. The loader aligns this down to `0x8a000000` for its mapping. The body has an ARM vector entry at offset `0x800`, branching to `0x8a00085c`. |
| `boot_set_boot_args`, ELF VA `0x12394` | Initializes memory-region descriptions and boot arguments using ION allocation and physical-address translation. |
| `boot_start_a7`, ELF VA `0x11e94` | Maps the control page at `0x60610000`, stores its supplied boot address at `+0x2c`, clears the ready word at `+0x48`, then maps `0x2c001000` and writes `0x00080000` at `+0xf00`. It polls the ready word until nonzero, with a timeout configured through `alarm()`. |

The second write is **consistent with a GIC software-generated interrupt
addressed to CPU3**. That interpretation agrees with the RTOS's `FreeRTos@cpu3`
diagnostic. It does not establish whether an earlier boot stage parked that
core in a holding loop, powered it up, or configured its reset vector. This
study identifies the Linux start/ready handshake, not the complete silicon
reset sequence. Two Linux CPUs were observed; the fourth advertised A7 core
remains unaccounted for.

### RTOS startup and service construction

At `0x8a00085c` the ARM startup clears registers, installs exception vectors,
sets mode-specific stacks, clears a memory range and performs cache/TLB/FPU
setup before entering higher-level code. The initialization code has tables of
driver/application callbacks, an application-start task and the launcher
registration. The path at `0x8a001650` checks kernel readiness, prints
`start osKernel`, then calls the scheduler-start wrapper at `0x8a0054a0`.

The `app_start_task` construction at `0x8a0015a4` passes entry
`0x8a001388` to the thread wrapper `0x8a0056b8`; nearby code registers
`ar_lancher` through the remote-device layer. Callback tables and on-demand
application control mean that being linked into the image does not establish
that a service starts at every boot.

## 2. Linux communication: ICC below remote device RPC

There are two visible interface layers:

1. **ICC:** inter-core clients, message IDs, target cores and shared-memory
   transport. `libartosyn.so` exposes `/dev/icc` operations.
2. **Remote device RPC:** RTOS services register devices and handlers; the
   Linux side presents misc device nodes with familiar open/control/data
   operations. Application libraries wrap those nodes.

Saved Linux logs show connection to the FreeRTOS RPC server at about 3.755 s,
then registration of `/dev/baseband`, `bb_dev-0` and
`icc_proxy_rpc_sink-0` near 6.39–6.42 s. The live `fpv_ldy` process opened
camera, pipeline, AVC/HEVC encoder and baseband nodes. These observations
corroborate use of the remote-service architecture, rather than merely
finding unused device names in an SDK binary.

### ICC transport and backpressure

The Linux client has these decoded ioctl operations:

| `libartosyn.so` entry | Ioctl request | Evidence |
| --- | --- | --- |
| `ar_icc_send`, VA `0x35ec` | `0xc0144900` | Builds a 20-byte descriptor, then calls `ioctl`. |
| `ar_icc_receive`, VA `0x3614` | `0xc0144901` | Uses a 20-byte descriptor; reads returned length/status fields. |
| `ar_icc_register_msgid`, VA `0x3598` | `0xc0044902` | Message-ID registration wrapper. |
| `ar_icc_unregister_msgid`, VA `0x35b4` | `0xc0044903` | Message-ID removal wrapper. |

On the RTOS side, `icc_shm_init` at `0x8a18d7c4` validates a shared-memory
header containing magic `0xef56a55a`, then creates `icc_rx_thread` with entry
`0x8a18d5a8`. That worker takes pending entries, computes a shared block
address, dispatches the received message and releases the associated block.
The traced pending-entry path wraps its index with `& 0xf` and tests against
16 entries; this is one queue in the transport, **not a measurement of total
ICC capacity**. The associated enqueue path rejects indices above 11 before
accessing its per-index state. The semantic names of those indices remain
unresolved.

Diagnostics name message-ID registration, target-core validation, waiting
clients, shared-block sizes, buffer overflow and unregistered messages. Some
shared-memory receive failures enter a tight error loop in this image.
Queue capacity, message ownership and service readiness therefore matter to
correct operation. This is not an unlimited mailbox.

### Remote-device service dispatch

The RTOS contains `rpc_fs_register_dev`, `rpc_fs_register_dev_with_mask`,
`rpc_fs_wait_call`, `rpc_fs_process_call` and unregister functions. The
initialization path at `0x8a090940` allocates synchronization objects,
registers ICC IDs including `0x800` and `0x1001`, and creates request workers.
Nearby worker loops wait for messages, dispatch calls, and free request memory.
The IDs are confirmed constants; their complete wire semantics are not yet
reconstructed.

The name `rpc_fs` refers to the remote device/service layer here; it should
not be read as proof of a general network filesystem. Its full marshaling
format, cancellation rules, timeout propagation and Linux driver internals
remain incomplete.

### Baseband command ABI recovered so far

The Linux `libar_bb.so` wrapper at VA `0x2684` calls ioctl `0xc00c4110` with:

| Descriptor offset | Width | Contents written by the wrapper |
| --- | --- | --- |
| `+0` | 32 bits | Service operation code |
| `+4` | 32 bits | Maximum of request and response buffer lengths |
| `+8` | 32 bits | Linux userspace buffer pointer |

These are little-endian ARM Linux fields. The userspace pointer is **not**
shown to be directly dereferenced by the RTOS; the kernel/RPC translation
between the address spaces still needs tracing.

For ordinary calls, `ar_bb_rpc_l2r_msg` at VA `0x75c4` builds a zeroed
8-byte envelope followed by up to 512 bytes of input. Bytes `0..1` contain the
little-endian total length; bytes `4` and `5` contain the two command fields.
The outer operation code is formed as `0x06040000 + byte5`. The response is
read back from the buffer, with returned payload copied from `+8`. There are
special command branches; this describes the ordinary path, not every API.

`ar_bb_rpc_l2r_data_flow_write` at VA `0x7864` allocates a temporary buffer,
sets a 32-bit length at `+0`, writes bytes `+4=1`, `+5=0xf0`, and copies input
data to `+8` before issuing operation `0x060400f0`. It then examines returned
status/accepted-length words. This is direct evidence of a CPU copy in **this
API path**. It does not establish that every media handoff takes that path or
that all video buffers are copied between CPUs.

## 3. Task organization and hardware coordination

The following names are retained diagnostic strings; only entries with a
code address below have been followed into their worker logic in this study.

| Subsystem | Identified workers/services | Role and evidence boundary |
| --- | --- | --- |
| System | `app_start_task`, launcher, console, clock initialization | Builds SDK services and permits application start/control. FreeRTOS supplies threads, queues and synchronization; an exhaustive runtime task list and priorities were not captured. |
| Inter-core | `icc_rx_thread`, `rpc_fs` workers | Receives messages and routes requests to remote devices. Shared blocks and pending queues are visible in code. |
| Media graph | `ar_pipeline_create_task`, `ar_pipeline_message_process`, pads and elements | Serializes pipeline control/state changes and links data producers to consumers. Diagnostics name NULL/PAUSED transitions, negotiation and preroll. |
| Camera/ISP | `ser_camera_rpc_task`, `core_dev_stream_task`, port workers, AEC/AWB/AF/GTM task functions | Camera command/event queues, stream handles, queued buffers and interrupt/statistics processing. Algorithm presence does not establish which tuning modes are enabled. |
| Video codec | `ar_video_codec_task_ctrl_thread`, post worker, AVC/HEVC/JPEG IRQ-message handlers | Queued commands, hardware completion and bitstream ownership. Remote encode open/get/release services expose results to clients. |
| Radio | `ar_bb_cmd_msg_router_thread`, PHY, MAC, MLME and frequency/hop state machines | Routes commands/events and controls baseband timing, transmit ownership, link state and RF setup. |
| Common hardware services | DMA, SMMU, clock, GPIO, I2C, SPI, UART, memory pools | Coordinate peripherals and buffers. Strings show additional audio, display, JPEG and UVC code; their presence alone does not establish active Moonlight VTX features. |

### Camera and encoder

The camera RPC worker at `0x8a0dece0` performs setup, waits for incoming
requests, and forwards them to a command-processing routine. Separate stream,
interrupt and ISP algorithm worker names indicate that camera management is
not all performed synchronously inside the Linux ioctl caller.

The codec control worker at `0x8a19d714` waits on a message queue and
handles instance state. Diagnostics explicitly report a separate post queue,
HEVC/AVC/JPEG interrupt messages, instance counts and NULL/IDLE/BUSY states.
Remote-service names include `enc_open`, `enc_get_frame_cb`,
`request_bitstream`, `release_multi_bs` and `check_bs_addr_valid`.
This supports a model of queued hardware work followed by completion and
explicit buffer release. Exact codec hardware revision, embedded VPU
microcode boundaries and IRQ allocation remain unresolved.

The media framework has buffer wrapping, ring-memory wrappers, pool acquire/
release, and explicit references. ICC source/sink elements have buffer ref/
unref methods, queue clearing and firmware-buffer control. Those mechanisms
can pass ownership and metadata across a graph; their existence does not
prove a particular end-to-end zero-copy route.

### Radio

The command-router worker at `0x8a04702c` waits on a queue, tests message
fields against registered client interests, references the message for each
recipient, enqueues it, then drops its own reference. This is a concrete
fan-out mechanism between radio clients and workers.

Named radio routines distinguish PHY setup/interrupt handling, MAC stream
transmission and MLME/link state. `phy_irq_slave_stm_trx_isr`,
`phy_irq_slave_rx_br_end_isr`, `phy_mcs_cfg`,
`phy_fs_hop_ready_to_get_chn` and `mac_tx_stream_video_send` identify those
boundaries. Saved stock logs additionally show RF8003 selection, PA/LNA GPIO
setup and MCS initialization. Register writes recovered from the RTOS control
cyclic prefix, repetition and baseband roles; see the
[AR9201 register and protocol study](../protocols/ar9201-radio-protocol.md).

The external RF8003-family chip performs RF conversion. No separately loaded
executable for it was identified. The exact physical control bus remains
untraced; GPIO, RF register routines and SPI functions being present in the
same image do not establish that all RF register transactions use SPI.

## 4. Memory, DMA and completion model

The firmware distinguishes normal heap, DMA allocation and shared-message
memory. Boot arguments name memory regions; startup diagnostics describe
cacheable code, noncacheable buffers and SMMU video heap/DMA mappings.
Linux `libartosyn.so` also exports ION physical-address translation,
cache flush/invalidate and AXI DMA functions.

A defensible coordination model is:

```mermaid
sequenceDiagram
    participant L as Linux application
    participant R as RTOS service worker
    participant H as Dedicated hardware
    L->>R: Configure / start / submit through RPC
    R->>R: Validate state and acquire buffer resources
    R->>H: Program addresses and operation
    H-->>R: Completion interrupt / status
    R->>R: Process completion and update buffer ownership
    R-->>L: Reply / event / stream availability
    L->>R: Release acquired stream or buffer
```

This is a reconstruction from the separate command, IRQ, post-processing and
buffer-release interfaces, not a captured timeline of one frame. Exact cache
maintenance at each boundary, physical-to-virtual translations, fence rules,
queue depths, DMA channels and Linux-versus-RTOS buffer ownership are still
needed for a source-compatible implementation.

Linux continues to own its kernel, IPC proxies, memory allocation interfaces,
USB, storage and application services. The split moves substantial media and
radio driver/control work into FreeRTOS; it does not remove the need for
Linux drivers or make every peripheral RTOS-owned.

## 5. Evidence inputs and reproduction landmarks

| Input | Bytes | SHA-256 |
| --- | ---: | --- |
| `a7_rtos0.bin` | 10,485,760 | `966b6e3953e2c47df3fc40262d5ba4ec3580f8d7ff86cb6b85768d93c6b5e889` |
| Carved body at container `+0x40` | 4,890,364 | `3d3cf8b64e0cf2ce678c6195181369dedd2b85b96238ef189b182136c22aea28` |
| Linux `boot_assist` | 17,488 | `3930b5fe76bd4d993cb21765fe59e7c04a516e85955232efba339b16754ab4fc` |
| Linux `libar_bb.so` | 46,092 | `fc809767b1ddb05c631a53b4e3e7f9b559174c770c823fe602355320b1a83ee1` |
| Linux `libartosyn.so` | 35,152 | `dad6100ea45dca632f1ec4188e7c756098cd1a27ebadbd7d529aa84ffad889b6` |
| Linux `libmultimedia.so` | 224,944 | `8c99d15648a6ebee73eb97c4cc57bd445e2445b78ee3bb6e2e3203857b42ded9` |

Analysis used Python 3 with Capstone 5.0.7, pyelftools, `readelf`, `strings`
and raw byte inspection. ELF values above are virtual addresses within their
named binaries; RTOS code uses the carved body's mapping at `0x8a000000`.
Add `0x40` to a payload offset to locate the same byte in the OTRA partition.
Source strings are supporting landmarks, not executable entry points.

A saved device tree identifying **Polestar-9341** belongs to the separate DVR
stack and was excluded from VTX memory-map conclusions. In particular its ICC
reserved-region address must not be assigned to the AR9201 without a matching
VTX device tree or live mapping.

## 6. Remaining questions and useful next probes

- Capture the active RTOS task list, priorities, stack use and CPU load during
  live video, through a verified diagnostic transport. Static strings expose
  diagnostic commands but do not establish a safe, working invocation path.
- Reconstruct the Linux RPC driver and RTOS device operation tables to map
  command numbers, marshaling, buffer mappings and asynchronous events.
- Trace one camera frame through encoder input, bitstream acquisition and
  baseband submission, recording address/handle lifetimes and cache operations.
- Recover the actual VTX shared-memory reservation and interrupt routing;
  account for the fourth core and confirm the full parked-core boot path.
- Identify the active codec backend/microcode and the RF register bus.

Related: [Moonlight VTX architecture](../devices/avatar-moonlight-vtx.md),
[AR9201 SoC](../soc/ar9201.md), [AR9201 over-the-air controls](../protocols/ar9201-radio-protocol.md),
and [AR8030 firmware lifecycle](ar8030-boot-and-lifecycle.md).
