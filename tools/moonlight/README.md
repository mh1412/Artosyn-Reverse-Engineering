# Offline AR9201 SDR video recovery from Moonlight VTX

This example decodes a **stock Avatar Moonlight VTX 39.44.18** recording made
on 2026-12-06. It uses two simultaneous receive channels. It does not need
the VTX, an Avatar receiver, or an SDR at playback time. The sample is 40 ms
of complex IQ at 22.4 MS/s, centered on 5735 MHz.

From the repository root, with Python 3.12 and the pinned NumPy/SciPy versions:

```sh
python3 -m venv /tmp/artosyn-re-moonlight-venv
/tmp/artosyn-re-moonlight-venv/bin/python -m pip install -r tools/ar8030/requirements.txt
/tmp/artosyn-re-moonlight-venv/bin/python tools/moonlight/decode.py \
  tools/moonlight/sample/moonlight-5735-dual-rx.npy \
  --output /tmp/moonlight-5735.hevc
sha256sum /tmp/moonlight-5735.hevc
```

Expected SHA-256:

```text
7216e54309328711804c0f3abeccfd07aaf28e29ab21d6ed8137d4c6c767e11a
```

The decoder also writes `/tmp/moonlight-5735.hevc.json`: five complete bursts,
960/960 valid 2304-bit LDPC words (140 requiring no correction, 804 one
iteration, 16 two iterations), 20 records with sequence numbers 156–175, and
76,501 HEVC bytes. It rejects a changed sample hash, incomplete bursts,
failed parity, invalid record headers, sequence gaps, and nonzero padding.

The HEVC fragment starts midstream and has **no VPS/SPS/PPS**. It verifies
radio-to-video byte recovery but cannot be played independently as a picture.
For visible video, capture a longer interval containing parameter sets and
decode it with the same method; this example only qualifies the bundled
capture. See [the experiment](../../docs/experiments/moonlight-sdr-decoding.md)
and [radio format](../../docs/protocols/moonlight-radio.md).
The experiment includes a [diagnostic snapshot](../../docs/experiments/moonlight-sdr-decoding.md#diagnostic-image-without-a-keyframe)
made with candidate headers and decoder concealment; it is not produced by
the byte-recovery command above.

## Contents and provenance

| File | Purpose |
| --- | --- |
| `sample/moonlight-5735-dual-rx.npy` | Two synchronized complex64 receive streams, shape `(2, 896000)`, 14,336,128 bytes, SHA-256 `89e2cdd9d57f6ba051f3cf1a0749069ea0c05e4b3e0476f06242bb16304245d2` |
| `sample/moonlight-5735-dual-rx.json` | Sanitized capture settings and integrity check; hardware serial and timestamps omitted |
| `decode.py` | Burst acquisition, two-channel separation, 64-QAM demapping, LDPC correction, descrambling and HEVC extraction |
| `wimax_2304_0_5.alist` | WiMAX rate-1/2 parity graph; see [license](LICENSE-wimax-ldpc-lib) |

The sample is **not guaranteed anonymous**: the original RF waveform may
carry radio/session identifiers and scene content, even though its sidecar
omits the SDR serial and host timestamps. The HEVC fragment includes six
user-data SEI messages of unknown meaning.

`decode.py` also reads the existing
[AR8030 decoder tables](../ar8030/README.md) for the 64-QAM gather map and
reuses its acquisition and Gray demapping functions. Read [NOTICE](NOTICE.md)
for attribution and scope. The IQ sample is an original measurement of an
over-the-air transmission; no vendor firmware binary is bundled.
