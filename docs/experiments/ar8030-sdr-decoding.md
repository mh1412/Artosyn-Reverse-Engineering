# AR8030 SDR packet and video decoding: validation summary

[Experiments](README.md) · [Demodulation method](../protocols/ar8030-sdr-demodulation.md)

Scope: offline decoding of full-width SDR recordings of an AR8030 20 MHz
downlink in NORMAL mode, public MCS8 / internal 10, carrying 16-QAM rate-3/4
payloads. This summary incorporates recorded results and reproduction checks;
the documentation update itself did not run a new RF experiment.

## What changed

Earlier work recovered software-extracted header bytes through a restricted
empirical mapping, but did not decode general payloads. A separate prospective
comparison reported 178/178 exact header matches with its frozen model. This
does not establish complete native FCH information, error correction or MAC
payload recovery. Firmware-extracted seven-byte control candidates and the
192 coded bits of each physical FCH row are different representations.

Externally supplied research then provided exact carrier gather maps, parity
graphs, target affine syndromes, sign-calibration transforms, byte masks,
serialization and packet checks. Implementing that chain made real payload
decoding possible. Its relationship to WiMAX is precise but limited: the LDPC
graphs match specific standard variants in specified coordinates; surrounding
carrier ordering, polarity, framing and MAC are not interchangeable with a
standard WiMAX receiver.

The supplied discovery account describes near-identical-packet comparisons,
GF(2) rank/partition analysis, sparse parity equations and graph matching,
followed by transport CRC checks to resolve ordering ambiguities. This is a
reported discovery method, not an independently rerun derivation of every table.

## Recorded setup and observations

Each successful recording held 16 million complex samples: 0.5 seconds at
32 MS/s with 24 MHz analog bandwidth, centered at 5,805 MHz. Acquisition metadata
reported completeness, continuous sample timing and no overflows. The decoder
resampled to 22.4 MS/s and used FFT 2,048 / CP 128. The source camera's video
mode was 1920 by 1080 at 60 frames/s; this does not imply the complete half-second
of pictures was recovered.

| Stage | Recorded result |
| --- | --- |
| Calibration recording | 87 accepted bursts, 174 validated banks, 695,523 video-port bytes |
| Calibration selection | 48 observations; 36 training and 12 held-out bursts |
| Held-out calibration check | 24/24 banks passed complete checks |
| Separate recording, frozen calibration | 176 validated banks, 707,580 video-port bytes |
| Codewords in separate recording | 5,632 total; 5,596 passed without iteration, 36 after one min-sum iteration |
| Native video reconstruction | 119 complete records, 699,610 payload bytes, zero reported parser faults |
| Codec result | Two distinct 1920 by 1080 HEVC Main pictures decoded using received codec state |

All accepted banks passed affine LDPC checks, group CRC residuals, length and
padding rules, MAC header CRC and compact AP checksum. Received NAL types
included 1, 19, 32, 33, 34 and 40. The actual VPS/SPS/PPS and usable IDR slices
were extracted from the recording; no reference/example codec headers were
substituted. Strict FFmpeg decoding with errors treated as failures completed
without reported errors. There was no simultaneous independent camera-image
comparison, so decoded picture validity is not a source-pixel equality result.

A later control recording produced another 118 validated banks and 469,238
video-port bytes, without an additional codec-picture qualification.

## Reproduction and independent checks

The preserved offline replay reran acquisition on both original raw recordings,
regenerated calibration exactly, and decoded the separate recording without
refitting. Video bytes, gap records and decoded picture hashes matched the
original saved results. Tested software versions included Python 3.12,
Node.js 22.22.0 and FFmpeg 6.1.1; numerical and codec-version changes require
comparison rather than assuming byte/pixel equivalence.

Table checks verified gather bijections, pilot/FCH formulas, all 80 per-word
sign transforms, their ranks/null vectors and CRC null effects. Independent
graph comparison matched MCS8 to WiMAX 2,304-bit rate 3/4B and MCS10 to rate 2/3A.
The final 14-test suite included both-profile synthetic IQ and weak-error
correction. Synthetic MCS10 success does not count as real-RF MCS10 reception.

The [portable decoder](../../tools/ar8030/README.md) now includes the exact tables,
implementation and synthetic tests directly in this repository. Its
[validation record](../../tools/ar8030/VALIDATION.json) distinguishes current
replay checks from historical RF observations. Users supply their own IQ and
qualify their own sign calibration; no lab paths or saved device identities are
required. See the method's
[required-table boundary](../protocols/ar8030-sdr-demodulation.md#required-tables-and-reproducibility-boundary).

## Corrections and failures retained

- A low-gain capture failed fixed acquisition thresholds. A stronger recording
  passed without relaxing them; gain values are not portable across receivers.
- Initial classification minimized raw constellation EVM, incorrectly preferring
  256-QAM. The supplied `EVM*sqrt(order)` criterion corrected it on unchanged
  equalized symbols, with a regression test. The development process was not
  wholly blind; the subsequent separate-recording decode used frozen calibration.
- The calibration recording had two gap events at one video offset. The
  separate test had a trailing acquisition-rejection event after its accepted
  video bytes. Gap locations were preserved and no missing bytes invented.
- Leading video slices preceded usable codec state. Two recovered pictures do
  not establish continuous playback of all recorded frames.
- Earlier partial known-payload correlations and post-selected bit maps were
  useful research leads, not complete CRC-validated payload decoders. Failed
  prospective recordings did not supply successful validation.

## Interpretation and remaining work

This establishes raw-IQ-to-packet-to-video decoding for the qualified profile.
It does not establish every AR8030 mode, a universal whitening generator,
cross-connection mask transfer, sustained real-time operation, measured channel
BER, range performance or glass-to-glass latency. Source software timing and
complete diagnostic histories do not independently assign each header to an
exact RF emission.

Future work should test new captures with frozen calibration, reconnection and
hardware transfer, actual RF at other rates, full FCH semantics and longer
gap-aware playback. Preserve intermediate observations and reject failures at
their actual layer instead of accepting plausible-looking video or constellations.

This summary deliberately excludes device-instance identifiers, personal
information, access details and original filesystem paths. It records no current
device state and performs no hardware or network operation.
