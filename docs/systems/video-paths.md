# System architecture and video paths

[Systems](README.md) · [Documentation index](../../README.md)

## Common roles

An Artosyn-based video system usually contains several independently programmable
components. The application host handles camera/media or display/UI work, while
a companion radio moves data over the wireless link. Controllers can add an MCU
for physical controls and board management.

```text
Camera → host capture/encoder → radio → RF → radio → host decoder → display
                  ↑                          ↑
           configuration             link control / telemetry
```

This diagram describes roles, not a universal packet format. The host CPU, radio
transport, media framing and firmware differ by product.

## Ascent air and ground

The standard Gnd485 receiver uses an AR9311/AArch64 Linux host. The matched
17.5.8 H Sky/Lite transmitter firmware uses an ARMv7/musl host with a Hi3516CV610
SDK profile. Both use separate SDIO radio firmware and a low-delay video backend,
but their existing host binaries and board support packages are incompatible.

The firmware comparison found matching names for 21 selected public `bb_*`
radio APIs and five additional helpers. These show interface lineage, not
source-code identity or binary ABI equivalence.

On the receiver, compressed video can be recovered from the existing
`daemon_sdio`/backend TCP path before decoding. Passive extraction demonstrated
host HEVC playback and provides a foundation for a USB/network ground station.
It does not require capturing the framebuffer or re-encoding decoded pixels.

See [Gnd485](../devices/ascent-vrx.md) and [Sky482](../devices/ascent-lite-vtx.md).
The [detailed air/ground comparison](ascent-air-ground-comparison.md) covers
media/ABI boundaries and radio-image differences. The
[extraction study](ascent-groundstation.md) documents the passive stock-stream
capture and host decode evidence.

## BetaFPV-related air/ground pipeline

P1 SKY/GND and VR04-related research describes a different media pipeline with
an IP tunnel over the radio's SDIO interface. Product labels should retain their
board/firmware context rather than being assumed to be exact aliases.

See the [P1 / VR04 HD goggles hardware](../devices/betafpv-vr04-hd-goggles.md) for
LCD, keypad, buzzer and board wiring; the
[reference-board study](../devices/betafpv-vr04-reference.md) retains the earlier
air-unit scope. See [SDIO/IP transport](../protocols/vr04-sdio-transport.md) for the
radio's host-facing loader, netdev and receive-resynchronization behavior.

The recorded VR04 1080p mode carries two independent HEVC bitstreams: a top
1920×560 tile and a bottom 1920×552 tile. A 32-row overlap allows the two decoded
images to be combined into the displayed picture. Other modes use different
tile patterns.

Media setup and receiver readiness matter. The observed stream sends its initial
IDR at session start; a consumer that misses that point cannot assume a periodic
IDR will soon repair its reference state. Packet arrival and link association
alone therefore do not prove a usable video session.

The [media-session study](../protocols/vr04-video-session.md) records the
104-byte parameter reply, video header and vendor user-data SEI requirements.

Air-side camera research identifies an NT99235 sensor and an Artosyn
CSI/VIF/ISP/CVISP pipeline. That camera path is specific to the studied air-unit
platform and must not be transferred to the Hi3516CV610-profile Ascent Lite host.

The [standard P1 Air study](../devices/betafpv-p1-air.md) identifies an SC231AI
sensor and P1_SKY 1.0.44 firmware. Its [camera findings](../soc/ar9311-p1-camera.md)
retain the stock MPP, sensor and ISP evidence separately from the NT99235 path.

## G11 stock controller

The G11 combines a SigmaStar Linux UI/video host, an MCU connected through
`ttyS1`, and an internally USB-connected AR8030. The stock application, radio
daemon, forwarding process and video player have distinct responsibilities.
The physical MCU-to-radio control route remains incompletely traced; UART
values and a Linux display do not establish radio delivery. See the
[G11 study](../devices/skydroid-g11.md).

## Measuring the path

Keep each measurement boundary explicit:

| Measurement | Establishes |
| --- | --- |
| Bytes delivered by radio | Transport activity over the measured interval |
| Successful host decode | Usable compressed data for that captured stream |
| Decoder output hashes | Agreement with the reference for the tested pictures |
| DRM flip events | Display-buffer presentation timing |
| Receiver input-to-flip timestamps | Receiver-side pipeline latency |
| Optical camera-to-display test | End-to-end glass-to-glass latency |

A 60 Hz display, 60 fps metadata or a 30 fps capture adapter cannot individually
establish the end-to-end latency or actual radio frame cadence.

Camera exposure, encoding, radio scheduling, receive buffering, decoding and
scan-out contribute separate delays. Metadata clocks require an established
mapping before subtraction. A host-created timestamp is not a recovered sensor
exposure timestamp.

### Stock stream evidence

The retained stock Gnd485 17.5.3 capture contained 1920×1080 HEVC Main with
nominal 60 fps metadata. It did not provide a matched optical camera-to-display
latency benchmark.

The [passive extraction study](ascent-groundstation.md) recovered 316 decoded
frames after capturing VPS/SPS/PPS and an IDR. Its earlier steady-state P-slice
capture lacked those entry-point records and could not decode independently.
Joining delay must therefore be separated from steady-state picture age.

The [codec study](../experiments/ar9311-slice-decoding.md) found correct supplied
regions after forced picture completion, but did not establish resumable
same-picture decoding or safe early scan-out. The
[stock display profile](ar9311-display-pipeline.md) is register evidence rather
than calibrated glass-to-glass timing.

A future latency result needs an identified camera, receiver, firmware, display
and operating mode, with repeated optical samples and explicit treatment of
startup, steady state and link-loss recovery.
