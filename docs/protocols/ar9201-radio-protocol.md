# AR9201 radio protocol and baseband controls

[Protocols](README.md) · [AR9201 SoC](../soc/ar9201.md) · [Documentation index](../../README.md)

## Scope and evidence

This is a reconstruction of the **stock Avatar Moonlight VTX 39.44.18** use
of the AR9201-lineage baseband, based on its A7 RTOS image, live register
readback and two-receiver SDR captures from 2026-12-06 to 2026-12-08. It is
not a specification for every AR9201 product. Register addresses below are
RTOS-visible physical MMIO addresses; RTOS function addresses refer to the
analyzed image mapped at `0x8a000000`. A setter identified in code, a live
readback and a changed over-the-air waveform are distinct levels of evidence.

Artosyn's [P301-D module brief](https://fccid.io/m/f9dad5151e31e45d475bbb21252738a864bd5e1973bb5c762f5730755d17b4a9.pdf)
lists an AR9201+AR8003S solution and 10/20/40 MHz module options. Moonlight VTX's
live startup selects an `rf8003` software path; the physical RF package
marking is unverified. The **measured** profile below is 20 MHz at 5735 MHz,
not a measurement of the brief's other modes.

## Control and air-interface layers

```mermaid
flowchart LR
    APP[Linux application] --> LIB[libar_bb.so]
    LIB -->|/dev/baseband ioctl and data flow| RPC[Linux/RTOS RPC]
    RPC --> RTOS[A7 FreeRTOS: scheduler, PHY, MAC, MLME]
    RTOS -->|0x6068 baseband MMIO| BB[AR9201 OFDM baseband]
    RTOS -->|RF setup and calibration| RF[External RF8003-family transceiver]
    BB <--> RF
    RF <--> AIR[Over-the-air bursts]
```

The Linux library sends structured commands and stream data; it does not
expose a public raw-register API. Its common path opens `/dev/baseband` and
uses ioctl `0xc00c4110` with a 12-byte descriptor. RTOS routines including
`phy_slot_tx_set_bw`, `phy_mcs_cfg`, `phy_fs_hop_ready_to_get_chn`,
`mac_tx_stream_video_send` and `rf8003_init` identify the service boundary.
The AR8003's exact register-control bus and analog sample wiring have not been
traced on Moonlight VTX.

## Measured 20 MHz video burst

| Layer | AR9201 signal observed on Moonlight VTX | AR8030 comparison in tested 20 MHz mode |
| --- | --- | --- |
| Sample grid | 22.4 MS/s analysis rate, 2048-point FFT, 10.9375 kHz subcarrier spacing | Same measured numerology |
| Cyclic prefix | 256 samples, 1/8 useful symbol; 2304-sample symbol stride | 128-sample stock reference; 256-sample mode is configurable and has a positive native replay control |
| Occupied FFT carriers | −864…−1 and +1…+864: 1728 carriers | Same allocation |
| Pilots and data | 192 reserved/pilot, 1536 data carriers per symbol | Same counts; pilot polarity can differ by a fixed sign convention |
| Training | Long-training reference fits generator **A alone** in measured coordinates | Native long training fits **A × B**; training ID moves B's phase |
| Frame-control header | Two BPSK OFDM symbols; four consecutive replicas of 384 coded bits per symbol | Two BPSK symbols; eight replicas of 192 bits in a different carrier permutation |
| Payload in sample | 48 OFDM symbols, two spatial streams with an Alamouti relation, 64-QAM; WiMAX-style 2304-bit rate-1/2 QC-LDPC | Under a translated SDR replay, AR8030 hardware decoded these source codewords; native framing remains different |
| Packet/MAC | Recovered video banks have 24 repeated-header records of 288 bytes | Native grouping, CRC and MAC envelope differ; pairing and link management are not interchangeable |

The measured wide video interval is about 5.3 ms. A separate narrow burst
appears before it: one template preceded the video header by about 1.462 ms
in a source recording and predicted 69 of 88 eligible headers in five held-out
recordings within four samples. The factory's 7.1 ms profile describes a
5 MHz, six-symbol broadcast channel with repetition 2. The template result
does not identify which physical device emitted the narrow burst or prove a
universal slot schedule.

### Long-training sequence: the actual mismatch

Both long-training signals occupy a common even-carrier grid. After removing
channel phase and allowing an independent overall sign on each half-band,
their measured BPSK reference signs can be written schematically as:

```text
negative and positive occupied half-bands, carrier k:

AR9201 (Moonlight VTX): L(k) = A(k + phase_A)
Native AR8030:         L(k) = A(k + phase_A) × B(k + phase_B(training_ID))
                                            ^ second degree-11 sequence
```

`A` and `B` are 2047-period binary-sequence components expressed as ±1 signs.
This equation describes the fitted **on-air coordinate system**, not the
internal circuit or a Moonlight VTX register encoding. On a 20 MHz P1 Air native
link, changing training ID from 246 to 0 left the fitted A phases
`(171, 1627)` unchanged and moved B from `(1409, 818)` to `(1532, 941)` on
the negative/positive halves. A frozen phase model then predicted five
previously reserved IDs over 50 bursts with **0 errors in 17,180 observed
adjacent-carrier sign transitions**. No tested ID produced the AR9201 A-only
reference. An exhaustive native-ID search and an aligned 5 MHz sub-band
comparison also found no exact match; the best narrow match disagreed on
71 of 212 transitions. Those tests do not exclude an undiscovered generator
or correlator selector.

An AR8030 can show an RF-level or carrier-offset response to the AR9201
preamble without accepting the frame. Controlled replays with unmodified
AR9201 training/header captured from Moonlight VTX produced **no validated FCH
or payload bytes**.
Conversely, a valid native training/header plus translated Moonlight VTX payload
produced the same 76,501 HEVC bytes as the [host decoder](../../tools/moonlight/README.md).
That establishes payload hardware compatibility under translation, not a
direct radio link.

### Header mapping is a second independent obstacle

After two-channel spatial separation and carrier-polarity correction, each
An AR9201 header symbol captured from Moonlight VTX repeats 384 distinct coded
decisions in four adjacent blocks across 1536 data carriers:

```text
AR9201 (Moonlight VTX): [bits 0..383][bits 0..383][bits 0..383][bits 0..383]
AR8030:                192 groups × 8 replicas, interleaved by another permutation
```

Eight measured Moonlight VTX header symbols had zero disagreement among their
four replicas. Three available AR8030 transmit FCH-length presets (nominal
48, 96 and 192 information bits) all retained the native eight-copy physical
mapping in their sampled 20 MHz headers. Reordering carriers and applying a
fixed sign mask cannot by itself make the measured AR9201 headers obey the
native eight-copy groups. Their FCH coding and control-field interpretation
remain unresolved. Matching long training alone would therefore not make a
native AR8030 receiver accept an AR9201 frame from Moonlight VTX.

## AR9201 register controls recovered from the Moonlight VTX RTOS

| RTOS-visible register/field | Traced control and evidence | What is established |
| --- | --- | --- |
| `0x60680004 + 4 × user [7:6]` | TX cyclic-prefix setter near `0x8a070f2c`; live `0x60680004=0x4000c05c`, field 1 | Selector 1 gives the measured 256-sample (1/8) prefix. A one-boot RTOS change to selector 0 changed register readback and on-air stride to 2176 samples (1/16). Selector 2 is a firmware-supported 1/4 mode, not measured here. |
| `0x60680234[15:14]` | RX cyclic-prefix setter near `0x8a070f4c`; live `0x9551460c`, field 1 | The stock RX selector agrees with 1/8. Its reception effect was not isolated by a Moonlight VTX RX test. |
| `0x60680004[20:18]`, `0x60680020[31:30]` | `phy_slot_tx_force_rep2` at `0x8a070f68`; both relevant stock fields zero | A one-boot nonzero trial changed both readbacks and concentrated 99.5% of RF power within the center 10 MHz. It did not produce a qualified alternative 20 MHz training/header mode. These fields alone do not explain Moonlight VTX's four-copy FCH. |
| `0x60680014[22:20]`, `0x60680188[10:8]` | Factory `br_rep` broadcast TX/RX setters, including `0x8a06ee94` | Repetition setting for the narrow broadcast profile; no demonstrated control over the wide video header mapping. |
| `0x60680004[24]`, `0x6068036c[18:16,28]`, `0x60680024[15]`, `0x60680350[27:28]` | `phy_repeat_mode_config` at `0x8a05e378` | Firmware-derived repetition-mode writes; individual on-air effects and link to training are unknown. |
| `0x60680040/44/48/60/64/70/74` | `MODE_MASTER`, `MODE_SLAVE`, `MODE_BROADCAST` apply a role-dependent register group through `0x8a05cc14` | Role-specific initialization is proven in code and stock values were read live. Exact bit functions and a training-family selector are **not** identified. |
| `0x60680000` and other PHY words | `goden_config.enable`, normally 0, enters `ar_bb_goden_mode_open` | Setting it to 1 in a one-boot RAM profile changed multiple readbacks and replaced normal wide high-duty traffic with short center-narrow bursts. This is an alternate operating path, not evidence of AR8030-compatible training. |
| `0x60680240`–`0x606802fc` | 48-word initialization block; live readback compared with AR8030 `BB+0xc10`–`BB+0xccf` | 30 of 48 words matched numerically. That correspondence does not assign function to individual bits or prove a shared training selector. |

The 48-word block's three individually tested differences at `0x60680240`
bit 4, `0x6068024c` bit 20 and `0x6068027c` bit 3 were changed in temporary
RAM-loaded RTOS images and confirmed by live readback. Each still transmitted
the AR9201 A-only long-training signs observed on Moonlight VTX, while the
AR8030 A×B reference agreed on only about half the signs. These are
**negative tests of those single bits in that startup mode**, not a full
register search. The RTOS
contains other direct and indirect writers; most field meanings remain open.

See the [AR8030 baseband register map](../soc/ar8030-baseband-registers.md)
for the corresponding confirmed controls and the difference between a
matching numeric field and matching on-air behavior. The
[Moonlight VTX device study](../devices/avatar-moonlight-vtx.md) covers Linux,
FreeRTOS and the external RF chip, while the [Moonlight VTX waveform page](moonlight-radio.md)
and [SDR experiment](../experiments/moonlight-sdr-decoding.md) record the
specific capture and reproduction method.
