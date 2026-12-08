# AR8030 baseband register map: recovered radio controls

[SoC studies](README.md) · [AR8030 firmware](ar8030.md) · [Documentation index](../../README.md)

## Scope and notation

`BB` means the AR8030 baseband MMIO base `0x0a110000`. Offsets and bit
positions below come from stock AR8030 RISC-V firmware and checked P1/Ascent
profiles, with bounded P1 Air and P1 goggle RF tests through 2026-12-08.
`user` is a radio context index; **user 8** is the video/broadcast context
in the studied profile. Byte addresses are distinguished from 32-bit word
fields. This is a partial map, not a complete silicon register manual.
AR9201 uses a different MMIO base and register organization; see its
[radio protocol and controls](../protocols/ar9201-radio-protocol.md).

## Transmit controls

| AR8030 address/field | Recovered function | Evidence and limit |
| --- | --- | --- |
| `BB+0xb00 + 4 × user [7:6]` | TX cyclic-prefix selector | Firmware-derived 0/1/2 correspond to 1/16, 1/8, 1/4 of a 2048-sample useful symbol: 128/256/512 samples. Native AR8030 RF captures establish the 128-sample stock mode; a 256-sample receiver replay control succeeded. A native AR8030 transmission at 256 or 512 samples was not validated here. This field corresponds by function and bit position to the AR9201 TX CP setter observed on Moonlight VTX at `0x60680004 + 4 × user [7:6]`, but the addresses are not interchangeable. |
| `BB+0xb00 + 4 × user [23:22]` | TX spatial-mode selection | Recovered setter field. A native link and AR9201 observations on Moonlight VTX show spatial modes matter, but setting this TX field alone has not demonstrated a two-chain header equivalent to the AR9201 one measured there. |
| User-8 control word `BB+0xb38[7]` | Long versus short TX training | Stock profile byte 11 calls the one-bit setter near `0x21db3c`. Native long-training detections disappeared in short-mode RF captures; their headers and payload remained native. |
| User-8 control word `BB+0xb38[15:14]` | TX FCH information-length preset | Stock profile byte 10 maps selectors to nominal 48, 96 or 192 information bits. All three sampled 20 MHz headers still used native eight-copy physical repetition; this control did not produce the AR9201 signal's four adjacent 384-bit blocks observed on Moonlight VTX. |
| `BB+0xb7e`, `BB+0xb86`, shared `BB+0xb62` (bytes) | TX network/training ID for users 0 and 8 | Stock setter near `0x222c64`; on-air ID changes shifted generator B's phase while A stayed fixed. The ID alone did not generate the AR9201 signal's A-only long training observed on Moonlight VTX. The shared byte must be considered with both user bytes. |
| User-8 `BB+0xb20[11,24:29,31]` | **Unassigned in the traced startup path** | Each bit was changed separately with readback and an active native link. All 62 qualified bursts kept the native A×B training fit. These bits are not established as unused silicon fields. |
| User-8 `BB+0xb38[5:4,6]` | Adjacent TX profile fields; exact PHY effects unresolved | Changing all four values of `[5:4]` and clearing bit 6 did not change the long-training phase in the tested live-write mode. This is not proof that they are inert or unrelated to other PHY functions. |

For a TX ID positive control, changing the baseline ID 246 to 0 moved the
measured B phases `(1409, 818)` to `(1532, 941)` on the two occupied half
bands while A remained `(171, 1627)`. A frozen model then predicted five
held-out IDs with no errors in 17,180 tested adjacent-carrier transitions.
These numbers describe analysis coordinates, not register reset values.

## Receive controls and observation points

| AR8030 address/field | Recovered function | Evidence and limit |
| --- | --- | --- |
| `BB+0xc04[15:14]` | RX cyclic-prefix selector | Stock-derived field and hardware readback. Setting selector 1 to match the AR9201 signal's 256-sample prefix measured on Moonlight VTX changed the readback, but replay of that signal still yielded no validated FCH or packets. The receiver-window setting is separate from this PHY CP field. |
| `BB+0x9a0 + 8 × user [3]` | RX long/short training selection | Stock profile byte 35 selects it. User 8 is `BB+0x9e0`. The tested selector could accept native long-training controls but did not select the AR9201 signal's A-only reference observed on Moonlight VTX. |
| `BB+0x9a0 + 8 × user [7:6]` | RX spatial mode | User-8/9 fields at `BB+0x9e0`/`BB+0x9e8` were read back across four modes. Native STBC controls delivered known bytes in selected modes; no tested mode accepted an untouched AR9201 header captured from Moonlight VTX. |
| `BB+0x9a0 + 8 × user [4]`, with another control bit `[10]` | RX FCH preset path | Assigned by the recovered startup path. Exact hardware encoding of the effective combiner remains unresolved; the AR9201 four-copy header captured from Moonlight VTX was not accepted by any tested preset. |
| `BB+0x9a0 + 8 × user [8:10,13:15]` | Bandwidth code and interleave/control selection | Assigned by the recovered startup path. Changing receiver settings alone cannot establish corresponding TX waveform support. |
| `BB+0xda0 + 8 × user [7:0]`, shared `BB+0xdf0` | RX training/network ID | Stock setter near `0x222cac`; user-8 location is `BB+0xde0`. The ordinary ID sweep did not turn A×B correlation into acquisition of the AR9201 A-only signal observed on Moonlight VTX. |
| User-8 `BB+0x9e0[11:12,16:19,21:22]` | **Unassigned in the traced startup path** | Single-bit, before-start RAM trials preserved native header reception but yielded zero headers with the AR9201 training observed on Moonlight VTX. They do not exclude a multi-bit or differently latched selector. |
| `BB+0xe35`, `BB+0x4ec`, `BB+0xf4c` | Receiver level, gain status and frequency-offset observation | RAM diagnostics measured arrival timing correlated with the Moonlight VTX and carrier-offset transitions. Such indications can occur before FCH acceptance; they are not decoded packets or a raw IQ stream. |
| `BB+0xf04/f08/f0c/f10/f34/f38/f3c` | Sampled control-bank words near header processing | Native valid headers changed these words and delivered exact bytes. Transplanted AR9201 headers and full original Moonlight VTX replays left them zero in the tested IRQ snapshots. Their full field semantics are not reconstructed. |

The user-8 RX control word is multi-purpose. In the traced startup path its
other assigned fields include context/type `[2:0]`, active/search `[5]`,
startup bits `[20,23]` of unknown exact hardware meaning and an upper-byte
tuning hint `[31:24]`. Calling the remaining bits “reserved” would overstate
the evidence: full-word initialization and other firmware writers exist.

## Shared initialization block and protocol boundary

AR8030 `BB+0xc10`–`BB+0xccf` is a 48-word initialization block whose numeric
counterpart on the AR9201 in the Moonlight VTX is `0x60680240`–`0x606802fc`;
the AR8030 offsets are `0x9d0` higher within their respective baseband maps.
Live Moonlight VTX values matched **30/48** AR8030 profile defaults. This is
evidence of a related hardware block, not a field-by-field specification.
Three individually tested
Moonlight VTX differences at offsets `+0x240`, `+0x24c` and `+0x27c` did not
switch its A-only training waveform to A×B. Corresponding AR8030 register
values must not be copied to AR9201 without validating their writers and on-air
effects.

Native AR8030 20 MHz headers repeated 192 coded bits eight times under all
three tested TX FCH presets. The AR9201 signal on Moonlight VTX repeated
384 bits four times in adjacent blocks. Normal long/short training, ID, CP,
spatial and FCH settings have not bridged those two differences. The AR8030
can respond to arrival
and frequency offset before a valid header; only a validated FCH and payload
prove reception. The [AR9201 study](../protocols/ar9201-radio-protocol.md)
and [Moonlight VTX SDR experiment](../experiments/moonlight-sdr-decoding.md)
give the measured comparison and the translated-payload positive control.
