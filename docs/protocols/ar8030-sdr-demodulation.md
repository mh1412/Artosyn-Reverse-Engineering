# AR8030 over-the-air waveform and SDR demodulation

[Protocols](README.md) · [Wireless MAC](ar8030-wireless-format.md) ·
[RF decoding validation](../experiments/ar8030-sdr-decoding.md)

Scope: the measured 20 MHz downlink, NORMAL mode, public MCS8 / internal index
10. This profile has produced validated packets and decoded HEVC pictures from
SDR IQ. The supplied MCS10 / 64-QAM profile has table and synthetic validation,
but not the same real-RF qualification. Public MCS numbers, internal radio
indices and external standard MCS names must not be used interchangeably.

This is a technical synthesis of independently supplied decoder research and
its subsequent implementation and RF validation. The exact permutation, parity,
syndrome and mask tables originate in that supplied research; they were not
derived by the validation experiment. Personal, device-instance and local-lab
identifiers are deliberately omitted. This article is a method specification;
the [executable receiver and exact tables](../../tools/ar8030/README.md) are
included separately in this repository. Neither is a complete silicon specification.

## Evidence and confidence

| Finding | Evidence |
| --- | --- |
| Full-width acquisition, pilots, 16-QAM and payload decoding | Observed on recorded RF, then replayed from raw IQ |
| 2,304-bit QC-LDPC relationship to WiMAX | Exact graph comparison in the specified bit coordinates |
| 64-QAM payload path | Supplied tables, algebraic checks and synthetic IQ; real RF remains unqualified |
| 192 coded FCH bits per row | Extracted; full native FCH information and FEC interpretation remain unknown |
| Original whitening generator and universal mask transfer | Unknown; the decoder uses effective corrections |
| Continuous live decoding and all radio modes | Not established |

Sharing an LDPC graph does not make this a standard WiMAX waveform or packet
format. A conventional WiMAX decoder cannot directly consume the demodulated
bits without the carrier ordering, polarity, affine syndrome and serialization
steps below.

## Qualified receiver parameters

| Parameter | Value / interpretation |
| --- | --- |
| Recorded RF center | 5,805 MHz; an experiment setting, not a mandatory protocol frequency |
| Configured downlink width | 20 MHz |
| Qualified payload profile | Public MCS8 / internal 10, 16-QAM, rate 3/4 |
| Input recording | 32 million complex samples/s, 24 MHz analog receive bandwidth |
| Decoder working rate `F` | 22.4 million complex samples/s; resample input by 7/10 |
| FFT size `N` | 2,048 |
| Cyclic prefix `C` | 128 samples; `C/N = 1/16` |
| Symbol stride `L` | 2,176 samples |
| Useful symbol duration | 91.428571 microseconds |
| CP duration | 5.714286 microseconds |
| Complete symbol duration | 97.142857 microseconds |
| Subcarrier spacing `F/N` | 10.9375 kHz |
| Signed active carriers | `-864..-1, +1..+864`, ascending; DC excluded |
| FFT lookup | `k mod 2048`, using nonnegative modulo |
| Active / reserved / data carriers per row | 1,728 / 192 / 1,536 |
| Strong / weak reserved pilots | 96 / 96 |
| Rows processed per burst | Two FCH rows followed by 24 payload rows |
| Payload organization | Two banks of 12 rows each |

The edge-to-edge active-carrier span is approximately 18.9 MHz. The working
sample rate is an effective receiver model supported by successful decoding,
not an independent measurement of a physical converter clock. Neither this
rate nor the FFT/CP parameters may simply be scaled into other bandwidth modes.
The reported NORMAL scheduling period of 5,633.92 microseconds is a separate
quantity from the OFDM symbol duration and is not an RF-arrival timestamp.

Preserve complete complex IQ, actual sample rate, tuning, sample format and
overflow/discontinuity information. Gain is setup-dependent: a preserved
low-gain trial failed acquisition, while a stronger nonclipping recording
passed unchanged thresholds. A partial recording or a narrow spectral slice
must not be represented as a complete full-width capture.

## Acquisition: cyclic prefix and frequency offset

Let `a0,b0` bound a candidate burst in resampled samples. Start CP searching
350 microseconds after `a0`. For each complete candidate window:

```text
R(t) = sum(y[t+i] * conj(y[t+i+N]), i=0..127)
score(t) = abs(R(t)) / sqrt(E_CP(t) * E_suffix(t))
```

Fold the normalized scores by `(t-a0) mod L`. Choose the slot `o` with the
highest mean and require it to exceed 0.86. With this correlation convention:

```text
f_frac = -arg(sum(R(t) at slot o)) * F / (2*pi*N)
h0 = a0 + o + ceil((2.9*N-o)/L)*L
```

Try first-FCH CP starts `h = h0 + q*L`, with `q` in `[0,-1,+1]`, and frequency
offsets `f = f_frac + b*F/N`, with `b` in `[0,+1,-1,...,+5,-5]`. These are bounded
search choices, not measured limits on hardware frequency-offset tolerance.
Every trial needs both training symbols and all 26 following rows. Rank trials
by minimum plus median pilot coherence. The reference procedure may stop early
when the minimum exceeds 0.94; final acceptance requires minimum coherence
greater than 0.90 and constellation EVM less than 0.19.

The short training pattern repeats four times within its useful symbol, with
occupied carriers satisfying `k mod 4 = 0`. Exact short-training coefficients
are not needed by this CP-based acquisition. The repeated long training field
occupies even signed active carriers.

## Long-training channel estimate

For each trial, derotate samples by `exp(-i*2*pi*f*(t-h)/F)`. Average the FFTs of
the `N` samples beginning at `h-2*N` and `h-N`. On each even active carrier, let
the average be `w`:

```text
amplitude = abs(w) / sqrt(2)
phase = unwrap(arg(w*w)) / 2
```

Smooth amplitude and phase separately with a quadratic Savitzky–Golay filter,
window 51. At boundaries, use a shifted full window and evaluate its fitted
polynomial at the required point. Interpolate to all active carriers, clamping
the ends. Apply inverse channel `exp(-i*phase)/max(amplitude,1e-9)`.
Squaring the phase deliberately leaves a polarity ambiguity; later sign
calibration addresses it. A visually clean constellation alone does not resolve
the byte ordering or that ambiguity.

## Pilot placement and per-row equalization

Generate a 2,047-bit periodic sequence:

```text
P[0:11] = 01011011110
P[n] = P[n-2] XOR P[n-3] XOR P[n-10] XOR P[n-11]
p = floor(j/2)
reserved(k) iff k mod 9 = (8+3*p) mod 9

even j: phi = 1903 + floor(1364*p/3)
        parity = 1 if p mod 3 != 2 else 0
odd j:  phi = 1903 + floor(1364*(p-1)/3) - int(p mod 3 == 1)
        parity = 1 if p mod 3 == 2 else 0

strong pilot iff reserved(k) and k mod 2 = parity
sign = 2*P[(phi+m) mod 2047] - 1
```

`j=0,1` are FCH; `j=2..25` are payload. `m` is the ordinal among **all 192
reserved positions** in ascending signed frequency, not among only the strong
pilots. Use floor division and nonnegative modulo, including for negative
values. Changing the global pilot-sign convention changes downstream masks.

FFT the `N` samples beginning at `h+C+j*L` and apply the inverse channel. Multiply
strong pilots by their signs, unwrap phase in frequency order, and fit
`phase = a+b*k` by ordinary least squares. Derotate every bin by
`exp(-i*(a+b*k))`. For the resulting 96 sign-corrected pilots `v`:

```text
coherence = abs(sum(v)) / max(sum(abs(v)), 1e-15)
scale = max(real(sum(v))/96, 0.08*sum(abs(v))/96, 1e-15)
```

Divide the row by `scale`. Remove all 192 reserved positions, including the
96 weak pilots. Number the remaining data carriers `d=0..1535` in ascending
signed frequency. Keeping weak pilot positions as data corrupts every later map.

## Physical FCH extraction

The two FCH rows carry repeated BPSK-coded bits. Generate:

```text
A[0:11] = 11101101110
A[n] = A[n-9] XOR A[n-11]
whiten(j,k) = A[(894+j+864-k) mod 2047]
```

Multiply each real equalized FCH data tone by `1-2*whiten`. For each coded bit
`b=0..191`, gather its eight repetitions using the exact `fch_replica_map`, sum
the values, and decide 1 when negative. Count individual replica disagreements
with that decision. Pack each 192-bit row MSB-first, producing 24 bytes per row.
**These are coded FCH bytes, not decoded native FCH information.**

Before dewhitening, the real signs at row-0 data indices
`[782,805,816,993,1107]` give `00110` for the supplied 16-QAM profile and `11001`
for the supplied 64-QAM profile. Trust this marker only when all five magnitudes
are at least 0.35 and replica disagreements are at most 32. Independently
classify payload modulation by minimizing `EVM*sqrt(QAM_order)` across BPSK,
QPSK, 16-, 64- and 256-QAM; reject disagreement with a recognized marker.
EVM here is RMS Euclidean distance to the nearest normalized constellation
point. Raw EVM alone incorrectly favored a denser constellation in an early
real-capture test. Coding rate still requires parity and CRC validation.

## Payload bit ordering

For square QAM with `m=sqrt(order)` and `bps=2*log2(m)`:

```text
level(l) = (2*l+1-m) / sqrt(2*(m*m-1)/3)
Gray(l) = l XOR (l >> 1), l=0..m-1
```

Demap **I then Q, MSB-first within each axis**. Ascending axis labels are
`00,01,11,10` for 16-QAM and `000,001,011,010,110,111,101,100` for 64-QAM.
The sign lanes are 0 and `bps/2`.

For bank `h=0,1`, row `r=0..11`, carrier `d=0..1535` and lane `l`:

```text
j = 2 + 12*h + r
physical[(r*1536+d)*bps+l] = Gray lane l of tone (j,d)
native[w,k] = physical[map[2304*w+k]], k=0..2303
```

Use the exact profile gather map for both banks. It is a bijection, not a generic
WiMAX interleaver. Do not add a second tile permutation. MCS8 combines three
192-tone tiles; MCS10 combines two, already accounted for by the direct map.
The map lengths are 73,728 and 110,592 bits per bank respectively.

For 16-QAM, mark both bits of an axis weak if the axis value is within 0.16 of
any boundary `0, +/-0.632455532`. For 64-QAM, use the max-log score
`min(distance_squared for bit 1) - min(distance_squared for bit 0)`; negative
means bit 1 and magnitude below 0.035 means weak. Gather reliability flags with
the same permutation as the hard bits.

## Carrier polarity and affine LDPC

| Property | MCS8 | MCS10 |
| --- | ---: | ---: |
| Payload modulation | 16-QAM | 64-QAM |
| Native codeword bits | 2,304 | 2,304 |
| Information bits | 1,728 | 1,536 |
| Parity rows | 576 | 768 |
| Effective rate / matching graph family | 3/4B | 2/3A |
| Native words per bank | 32 | 48 |
| Carrier-sign solve dimensions | 576 by 576 | 768 by 384 |
| Carrier-sign solve rank | 575 | 384 |

The graph comparison found an exact WiMAX 3/4B match for MCS8 after the specified
within-96-bit coordinate transform; MCS10 matches the 2/3A row set. The alternate
3/4A and 2/3B variants did not match. Always keep graph columns, bit maps,
syndromes and masks in the same coordinate system.

Let `B` be a raw gathered word, `H` the supplied parity matrix, and `S` its
stored target syndrome. Build `D` with one column per physical tone: each column
toggles that tone's I and Q sign lanes, but not its amplitude lanes. Solve over
GF(2):

```text
G = H*D
G*x = (H*B) XOR S
B_corrected = B XOR D*x
```

Use repeated observations to estimate a stable right-hand side instead of
fitting every noisy word independently. The reference method considers up to
48 MCS8 or 24 MCS10 calibration bursts from the first 192 candidate windows,
chooses the largest syndrome neighborhood within 5.5% Hamming distance, and
requires at least six members. Hold out every fourth member starting with member
zero. Strict-majority training syndromes estimate each half/word independently;
ties fail calibration. Cluster selection uses observation geometry, so this is
not equivalent to a fully blind prospective trial.

MCS10 uses a full-rank left inverse. MCS8 has one null direction per word;
the provisional solution alone is insufficient. Decode training words,
majority-vote group CRC residuals, then test the 256 subsets of eight word null
vectors against the supplied CRC effects. Require an unambiguous match and
support of at least `max(2,ceil(training_count/2))`. Stored transform bits are
LSB-first within bytes; that differs from the MSB-first information-byte packing.

Require at least `max(4,ceil(0.75*heldout_bank_count))` complete held-out bank
passes through the MAC parser. Freeze the resulting calibration before decoding
a separate recording. Recalibrate when sign state changes; transfer across new
connections or hardware is not established. For MCS10, reject an aggregate
corrected-bank syndrome-error fraction above 0.12 before iterative decoding.

A native word satisfies **`H*c = S`**, not necessarily zero. If hard bits already
pass, retain them. Otherwise use normalized flooding min-sum, factor 0.8,
25 iterations maximum, initial signed magnitudes 10 for strong bits and 1 for
weak bits. Retry weak magnitudes 2.5 and 4 if necessary. Include `(-1)^S` in
check-node signs; clip extrinsic variable messages to `[-40,40]`. Test every
parity check after each iteration. A parity pass is necessary but not sufficient:
group CRC and MAC validation must also succeed.

## Serialization, transport groups and absolute masks

Serialize the first `K` information coordinates with:

```text
MCS8:  J(n) = 96*floor(n/96) + ((55-(n mod 96)) mod 96)
MCS10: J(n) = 96*floor(n/96) + ((1+(n mod 96)) mod 96)
byte[i] = sum(c[J(8*i+b)] * 2^(7-b), b=0..7)
```

MCS8 groups eight 216-byte words; MCS10 groups four 192-byte words. Before
absolute-mask XOR, require each group's affine CRC residual:

```text
residual = CRC16(group excluding final 2 bytes) XOR BE16(final 2 bytes)
CRC16: polynomial 0x1021, initial 0, nonreflected, no final XOR

MCS8, both halves: CC17 B48C 2364 75C5
MCS10, half 0: A097 5CA5 24D4 8D7A 1AC1 3C5F A0DB AF2A C04A A8D2 350E CFD8
MCS10, half 1: 6D77 8D99 2284 4A3C 1575 6ACC EC20 7832 A5B6 222F 6477 3C4B
```

Then XOR the serialized bank with its supplied absolute byte mask: 6,912 bytes
for MCS8 (shared across halves), or 9,216 bytes per half for MCS10 (different
masks). Do this **before** group reordering. These are recovered effective
corrections, not the original hardware whitening generator. Some unused mask
positions are representative rather than uniquely identified.

After XOR, each group begins with the same big-endian 16-bit total MAC length.
Remove bytes 0 through 4 and the final two bytes from each group, then concatenate:

| Profile | Group order, zero-based | Maximum reconstructed MAC bytes |
| --- | --- | ---: |
| MCS8 | `[2,3,0,1]` | 6,884 |
| MCS10 | `[7,8,9,10,11,0,1,2,3,4,5,6]` | 9,132 |

Require length from 16 through capacity, agreement across all groups, and zero
padding after the declared length. Group lengths/CRC tails are big-endian;
the reconstructed MAC fields below use different conventions.

## MAC and video acceptance

Use the [wireless MAC format](ar8030-wireless-format.md). The RF-qualified subset
is magic `58 00`, six outband/AP bytes, and zero or one descriptor. Header length
is `H=8+4*N`; CRC16 over that header zeroes bytes 2 and 3 and stores the result
little-endian. Descriptor LE32 fields are port bits 0–7, flags 8–11 and length
12–31. Preserve opaque fields rather than inventing meanings.

The six-byte compact AP record follows the header. Its sequence must match MAC
byte 4; two zero alignment bytes follow it. Its checksum iterates bytes 1–5,
starting at zero. Set `x=state XOR byte`; if `x>=248`, the new state is zero;
otherwise XOR the basis `[4,8,16,32,35,37,41,49]` for set bits of `x`, LSB-first.
Compare with AP byte 0. No descriptor means MAC length exactly 16. One descriptor
means length exactly `H+8+payload_length`.

Only port 4 contributes video bytes in the qualified capture. Track the modulo
256 MAC sequence across **all** valid banks, not just video banks. Invalid banks
and discontinuities create a gap ledger; never invent replacement bytes. MAC
header CRC does not cover the entire payload and does not replace the transport
checks above. Other MAC forms in firmware remain outside this RF qualification.

Video-port data is a framed byte stream, not directly an HEVC elementary stream.
The examined receiver parser recognizes:

| Position in a native video record | Interpretation |
| --- | --- |
| 0–3 | Marker `00 00 01 80` |
| 3–44 | 42-byte header `h`, starting with marker byte `80` |
| `h[1]` | Sum of `h[2..41]` modulo 256 |
| `h[4..7]` | Little-endian payload length |
| `h[31]` | Extension-byte count |
| 45 onward | Extensions, then payload |
| Final four bytes | Trailer `ee 29 55 9f` |

Total record size is `45+extension_length+payload_length+4`. The examined parser
also reads frame rate at `h[9]`, LE16 picture number at `h[12..13]`, width at
`h[14..15]` and height at `h[16..17]`. An extension of length 6/type 2 supplies
a payload XOR check over LE32 words, with remaining bytes XORed individually.
These fields describe the tested parser, not every possible video extension.

Assemble received HEVC NAL units into access units, retaining actual VPS/SPS/PPS.
Reset incomplete packet/picture assembly at gaps and wait for usable codec
recovery state. Example parameter sets from a reference file are not evidence
that those bytes were transmitted. A native video record need not be a complete
picture; numbered slices/strips and intra refresh must not be mistaken for
ordinary periodic whole-picture I-frames. The successful recording did contain
received parameter sets and IDR slices; a universal refresh cadence is unknown.

## Required tables and reproducibility boundary

The small formulas above do not replace the large supplied tables. A complete
implementation still needs the exact `fch_replica_map`, profile `map`, sparse
`graph.rows`, target `syndrome`, per-word `pn` transforms/tone lists/pivots/null
vectors, `crc_null_effect`, `systematic_order`, `group_order` and `mask_hex`.
Treat that table bundle and calibrated sign state as versioned decoder inputs.
Do not regenerate missing entries from a generic standard and call them exact.

The exact tables are included as
[decoder_tables.json.gz](../../tools/ar8030/tables/decoder_tables.json.gz), about
3.17 MB compressed / 14.21 MB uncompressed. The
[receiver instructions](../../tools/ar8030/README.md) cover installation, input
format, training, frozen separate-recording validation and video extraction.
Code reads the compressed tables directly; no external lab files are needed.
Raw recordings and pretrained connection-specific sign states are not included.
Follow the [component notices](../../tools/ar8030/NOTICE.md); no new authorship
or redistribution license for the externally supplied tables is asserted.
The [validation summary](../experiments/ar8030-sdr-decoding.md) records observed
results, corrections and remaining work without exposing lab identities.

## Next experiments

1. Freeze all tables and training calibration; test new recordings without refit.
2. Repeat across reconnects to establish which effective masks remain invariant.
3. Qualify MCS10 on RF, then additional bandwidths and rates separately.
4. Recover native FCH information/FEC semantics and profile signaling.
5. Test long uninterrupted video, gap recovery and sustained decoding throughput.
6. Measure RF timing and codec/display latency independently of software readbacks.
