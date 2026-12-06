# Offline AR8030 SDR decoder

This directory contains the necessary decoder tables and executable tools for
the [documented receiver method](../../docs/protocols/ar8030-sdr-demodulation.md).
No external lab directory or radio-control service is required. Supply your own
complete SDR IQ recordings; these tools do not transmit or access hardware.

**Qualified RF profile:** 20 MHz downlink, NORMAL mode, public MCS8 / internal
10, 16-QAM rate 3/4. MCS10 / 64-QAM rate 2/3 has synthetic validation only.
Other rates, widths and connection-specific mask transfer are not established.
This is an offline receiver, not a real-time decoder or universal AR8030 driver.

## Size and contents

The exact decoder table JSON is 14,209,568 bytes uncompressed and 3,169,529 bytes
as distributed gzip. Scripts read it directly; no manual extraction is needed.
Code, tests and notices add much less than one megabyte. Raw IQ is the large
part: a half-second at 32 MS/s in complex64 occupies approximately 128 MB.
Recordings, pretrained sign states and decoded scene images are not bundled.

| File | Purpose |
| --- | --- |
| `tables/decoder_tables.json.gz` | Exact FCH replicas, carrier maps, LDPC graphs, syndromes, transforms and masks |
| `research_decoder.py` | Acquisition, equalization, Gray demapping, affine LDPC and packet checks |
| `supplied_receiver.py` | Sign calibration and supplied-table adapter |
| `scan_capture.py` | Bounded raw-IQ burst acquisition and equalized-symbol export |
| `decode_scan.py` | Training calibration, local holdout checks and packet recovery |
| `freeze_calibration.py` | Portable table/calibration/implementation identity snapshot |
| `decode_frozen.py` | Separate-recording decode without refitting |
| `extract_video.mjs`, `video/` | Gap-aware native video extraction and HEVC assembly |
| `test_*.py` | Synthetic and malformed-input tests; no RF equipment needed |
| `SHA256.json`, `verify.py` | Distributed-file integrity and decompressed table identity |
| `VALIDATION.json` | Results of testing this portable implementation |

Read [NOTICE.md](NOTICE.md) for attribution and component licensing limitations.

## Install and verify

Commands below run from this directory. Tested with Python 3.12, Node.js 22.22.0
and FFmpeg 6.1.1. Install Node.js and FFmpeg separately if video decoding is
needed. Dependencies are version-pinned; installation requires a package source
or a prepopulated local cache, while decoding is offline.

```sh
python3 verify.py
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B -m unittest discover -p 'test_*.py' -v
```

The synthetic tests create their own IQ and known MAC payloads, validate both
profiles, inject errors and check calibration/integrity rejection. They do not
substitute for validation on new RF recordings. Allow several GB of working
memory for raw-IQ scanning; this implementation resamples the recording in memory.

## Prepare two recordings

Capture one training recording and a separate test recording under the same
link/profile conditions. A useful starting length is 0.5 seconds each; this is
not a guarantee that enough suitable bursts or video recovery state will occur.

The scanner accepts NumPy `.npy` arrays of complex samples shaped `(N,)` or
`(1,N)`, normally complex64. If importing signed interleaved I/Q, convert both
components to floating point before scaling and constructing `I + 1j*Q`.
Do not silently swap I/Q, conjugate or relabel the sample rate. This scanner
expects 32,000,000 complex samples/s and resamples by 7/10 internally.

Each `.npy` needs a same-stem `.json`, for example `training.npy` and
`training.json`. For a correctly acquired complete 24 MHz-wide recording:

```json
{
  "sample_rate": 32000000,
  "complete": true,
  "overflows": 0,
  "discontinuities": 0,
  "settings": [{"bandwidth": 24000000}]
}
```

These declarations must reflect acquisition evidence. Retain tuning, gain,
sample count and timestamps in your own capture metadata. Tune to the actual
AR8030 carrier; 5,805 MHz is the validated example, not a mandatory channel.
Avoid clipping and confirm full occupied-band coverage and sample continuity.
Missing optional overflow fields do not prove an overflow-free capture.

## Train, freeze, then test

Every output directory must be new. `work/` is ignored by Git. Place your two
recordings under `work/` for the example commands, or substitute their paths.

```sh
.venv/bin/python scan_capture.py work/training.npy --out work/training-scan
.venv/bin/python decode_scan.py work/training-scan --out work/training-decoded
.venv/bin/python freeze_calibration.py --calibration work/training-decoded --out work/frozen

.venv/bin/python scan_capture.py work/test.npy --out work/test-scan
.venv/bin/python decode_frozen.py --freeze work/frozen/freeze.json --scan work/test-scan --out work/test-decoded
```

The table path defaults to the included gzip. Freeze copies the tables, training
report and sign state into a self-contained directory and binds decoder hashes.
The copied table adds about 3.17 MB of working storage. Move that directory as a
unit; paths inside are relative. Changes to the decoder invalidate an existing
freeze and require explicitly requalifying the implementation.

Do not recalibrate on the test recording to improve its reported result. The
training script's own held-out bursts are a useful local gate; its overall
training-output bank count is not independent test performance. A failed
calibration, zero validated banks or integrity failure must not be called success.
Failed stages preserve their available reports and normally return nonzero.
Scanning can finish with zero accepted bursts: inspect `accepted_frontend`.

For MCS10 synthetic/experimental work, the training script detects the profile;
select `--profile MCS10` when freezing. Do not label that as established RF support.

## Extract actual video

```sh
node extract_video.mjs work/test-decoded work/video
ffmpeg -v error -xerror -err_detect explode -i work/video/codec-ready.hevc -f framemd5 work/video/frames.md5
```

`port4-video.bin` is a native framed byte stream, not directly a codec file.
The extractor validates native framing, resets incomplete assembly at gap
offsets and emits codec-ready access units only when actual received parameter
sets and recovery state are available. No `codec-ready.hevc` means no usable
access units were assembled. Do not insert example headers or fabricated bytes.
Inspect the video `RESULTS.json` for parser faults and access-unit counts;
extraction process completion alone is not a video-validity gate.

The decoder also writes a `GAP-LEDGER.json`. It tracks invalid observed banks and
MAC sequence discontinuities. It cannot prove that an envelope detector found
every emission, nor distinguish arbitrary losses across a full sequence wrap.

The validated chain produced 176 banks, 707,580 video-port bytes, 119 native
video records and two decoded 1080p pictures in a preserved separate recording.
Those are reference observations, not expected counts for your own input. See
[validation scope](../../docs/experiments/ar8030-sdr-decoding.md).
