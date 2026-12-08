# AR9201 SDR video decode from Moonlight VTX

[Experiments](README.md) · [Documentation index](../../README.md)

**Question:** can a computer recover real encoded video from a stock Moonlight VTX
over-the-air transmission? **Date:** 2026-12-06, with portable reproduction
checked on 2026-12-08.

## Setup and artifacts

The transmitting device was a paired Avatar Moonlight VTX running stock
39.44.18, selected to channel 1 (5725–5745 MHz). A B210 captured both receive
channels with antennas at 5735 MHz, 22.4 MS/s, 20 MHz analog bandwidth and
40 dB gain. The 40 ms capture contains 896,000 complex64 samples per channel.
Metadata recorded complete capture and continuity with no discarded samples;
the [sanitized sidecar](../../tools/moonlight/sample/moonlight-5735-dual-rx.json)
omits serial and host timing details.

| Artifact | Size | SHA-256 |
| --- | ---: | --- |
| [Dual-RX IQ sample](../../tools/moonlight/sample/moonlight-5735-dual-rx.npy) | 14,336,128 bytes | `89e2cdd9d57f6ba051f3cf1a0749069ea0c05e4b3e0476f06242bb16304245d2` |
| Recovered HEVC fragment | 76,501 bytes | `7216e54309328711804c0f3abeccfd07aaf28e29ab21d6ed8137d4c6c767e11a` |

The HEVC output is generated locally rather than checked in. The sample IQ is
an original short RF observation, not a vendor firmware image. It may retain
radio/session identifiers and scene content. The decoded fragment includes
six user-data SEI messages whose meanings are not known.

## Procedure and result

Run the [decoder instructions](../../tools/moonlight/README.md). The script
checks the sample hash, detects five complete slots, uses both receive paths
to separate the spatial streams, and corrects all **960/960** 2304-bit LDPC
codewords. It verifies 20 records with uninterrupted sequence numbers
156–175, checks their repeated headers and zero padding, and emits 76,501
HEVC bytes with the hash above. The independent saved analysis gave the same
bytes and hash. Reproduction on 2026-12-08 reported LDPC iteration counts
140/804/16 for zero/one/two iterations.

This is positive evidence of host recovery of the Moonlight VTX **payload and
video bitstream**. It is not a full live receiver: native FCH information
coding, general acquisition over changing settings, link management, pairing,
and frequency hopping are unresolved. The sample starts midstream and omits
HEVC VPS/SPS/PPS, so a generic player cannot render this fragment alone.

### Diagnostic image without a keyframe

![Diagnostic HEVC frame: mostly gray with scattered residual image patches](../../assets/experiments/moonlight/missing-reference-diagnostic.png)

This 1920 × 1080 snapshot was rendered from the sample's recovered HEVC
fragment using **candidate parameter sets from a separate P1 Air recording**
and FFmpeg's `+showall` option. FFmpeg reported a missing reference picture
(`POC 102`). Gray fill, block artifacts and residual patches are expected
when an inter-predicted frame is decoded without its earlier keyframe and
reference pictures. Different decoders may conceal the loss differently or
refuse to show a frame. The snapshot demonstrates that the recovered bytes
contain HEVC picture slices; it does **not** reconstruct the original scene or
validate the candidate parameter sets as Moonlight VTX's actual settings.

The separate AR8030 SDR replay experiment used a host-translated waveform
and recovered the same 76,501 bytes on P1 hardware. It did not acquire the
native AR9201 training/header captured from Moonlight VTX directly. See the
[radio protocol study](../protocols/moonlight-radio.md) for that boundary.

No device firmware was changed for this offline reproduction; it only reads
the checked-in capture and writes an output fragment on the host.
