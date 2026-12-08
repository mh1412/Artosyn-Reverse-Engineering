# AR9201 radio waveform and host decode from Moonlight VTX

[Protocols](README.md) · [Documentation index](../../README.md)

**Scope:** stock Avatar Moonlight VTX firmware 39.44.18, channel 1, and
the two-channel 5735 MHz IQ recording of 2026-12-06. Values below describe
that observed mode, not every Avatar bandwidth or MCS setting. “WiMAX” here
describes reused OFDM and QC-LDPC structures, not compliance with a complete
WiMAX network protocol.

The [AR9201 radio study](ar9201-radio-protocol.md) gives the detailed
training-sequence comparison, register addresses and control-path evidence.
This page concentrates on the measured Moonlight VTX capture and host decode.

## Measured physical parameters

| Parameter | Recovered value | Basis |
| --- | --- | --- |
| RF channel | 5725–5745 MHz, centered at 5735 MHz | Stock channel 1 selection and SDR observation |
| Working complex sample rate | 22.4 MS/s | SDR capture metadata; this is the digital waveform rate, not an RF-chip clock measurement |
| FFT / useful symbol | 2048 samples, 91.43 µs | Cyclic-prefix correlation and carrier grid |
| Subcarrier spacing | 10.9375 kHz | 22.4 MHz / 2048 |
| Cyclic prefix | 256 samples, 1/8 useful symbol | Capture timing; full symbol 2304 samples or 102.86 µs |
| Occupied carriers | 1728, indexed −864…−1 and +1…+864 | FFT measurement |
| Data / reserved pilot carriers | 1536 / 192 per symbol | Recovered carrier allocation |
| Spatial mode | Two transmitted streams in measured payload | Dual-receiver spatial separation; single RX does not independently recover all payload decisions |
| Sample payload | 64-QAM; 48 payload symbols after two header symbols | Verified constellation and 960 parity-valid codewords |
| Sample FEC | WiMAX-style 2304-bit QC-LDPC rate 1/2, 1152 information bits | All 960 words satisfy recovered affine parity target after ≤2 iterations |

The stock factory configuration for the studied mode includes
`sys_mode=0`, `slot_cp_len=1` and `slot_tx_rx_mode=6` (`TX2_RX4_0`). Those are
firmware settings, not proof that all possible spatial modes were exercised.

The observed frame starts with training and two BPSK header OFDM symbols.
After spatial separation and carrier-polarity correction, each header row
has 1536 data carriers carrying **four adjacent replicas of 384 coded bits**:

```text
carrier block:           0..383 | 384..767 | 768..1151 | 1152..1535
AR9201 (Moonlight VTX):  b[0:384]  b[0:384]  b[0:384]    b[0:384]
```

Eight tested header symbols showed zero replica disagreement. The coding and
semantic interpretation of those 384 distinct bits are not yet fully
recovered. The AR8030 uses eight 192-bit replicas with a different carrier
permutation, so its existing header decoder cannot simply parse the AR9201
header measured on Moonlight VTX.

The long-training reference also differs: in measured coordinates the AR9201
signal from Moonlight VTX uses the **A** sequence while stock AR8030 uses
**A×B**. The two share a sequence primitive and much OFDM numerology, but
their native acquisition waveforms are not interchangeable. Live AR8030 tests
did not acquire the unmodified AR9201 waveform captured from Moonlight VTX.
Changing individual shared register bits at
AR9201 `0x60680240`, `0x6068024c` and `0x6068027c` did not switch the
Moonlight VTX transmitted training family; these are bounded negative tests, not
a proof that the hardware lacks a training selector.

## Payload to video

The [offline decoder](../../tools/moonlight/README.md) detects slots, removes
the 256-sample prefix and carrier offset, estimates two spatial channels from
pilots, separates paired OFDM rows, demaps 64-QAM, applies the recovered
carrier/bit gather, and corrects 2304-bit LDPC words. It then reverses a
96-bit chunk rotation and 28-position systematic-word rotation, XORs a
15-stage sequence, checks 24 repeated-header records per bank, and extracts
HEVC bytes. For the bundled capture this yields 20 consecutive banks and
76,501 exact video bytes. The record header is eight bytes per 288-byte row;
its observed fields include sequence byte, big-endian payload length, a
big-endian offset divided by 32, and terminal byte `0x5a`. Other header
semantics and native FCH coding remain under study.

An adapted SDR replay delivered those same source codewords through a P1
AR8030 receiver and recovered the same 76,501-byte HEVC hash. That test used
**native AR8030 training, header, pilot grid and transport envelope** supplied
by the host. It proves a compatible hardware payload-decoding path under
translation; it does **not** prove that stock AR8030 or current Open8030 can
receive Moonlight VTX directly, pair, follow hopping, or sustain live video.

Related: [AR8030 SDR waveform](ar8030-sdr-demodulation.md),
[Moonlight VTX capture experiment](../experiments/moonlight-sdr-decoding.md), and
[Moonlight VTX processor architecture](../devices/avatar-moonlight-vtx.md).
