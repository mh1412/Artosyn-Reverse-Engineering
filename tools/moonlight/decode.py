#!/usr/bin/env python3
"""Offline Moonlight dual-RX IQ to HEVC fragment; tested on the bundled sample.

This is an experimentally recovered receiver, not a native FCH/MAC stack.
The checked-in sample is qualified by the expected hash in its sidecar.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import binary_closing, uniform_filter1d
from scipy.sparse import csr_matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ar8030"))
import research_decoder as d

d.C, d.L = 256, 2304


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def tones(row):
    pair = row // 2
    positions = np.flatnonzero(d.K % 9 == (8 + 3 * pair) % 9)
    phase = (1903 + (1364 * pair) // 3 if row % 2 == 0
             else 1903 + (1364 * (pair - 1)) // 3 - int(pair % 3 == 1))
    if row >= 32:
        phase += 231
    sign = 2 * d.P[(phase + np.arange(len(positions))) % 2047].astype(int) - 1
    return positions, sign


def observe(row_data, row):
    positions, sign = tones(row)
    data = np.ones(1728, bool)
    data[positions] = False
    channels = []
    for parity in (0, 1):
        keep = d.K[positions] % 2 == parity
        pilot = uniform_filter1d(row_data[:, positions[keep]] * sign[keep], 3,
                                 axis=-1, mode="nearest")
        channels.append([np.interp(d.K[data], d.K[positions[keep]], p) for p in pilot])
    matrix = np.array(channels).transpose(2, 1, 0)
    symbols = row_data[:, data].T * (1 - 2 * d.A[(1758 + (row % 32) - d.K[data]) % 2047].astype(int))[:, None]
    return matrix, symbols


def separate_pair(rows, row):
    h, u = observe(rows[row], row)
    g, v = observe(rows[row + 1], row + 1)
    first = (np.linalg.pinv(h) @ u[..., None])[:, :, 0]
    second = (np.linalg.pinv(g) @ v[..., None])[:, :, 0]
    signs = np.sign((first * second).real.sum(axis=0))
    matrix = np.concatenate([h, g.conj() * signs], axis=1)
    values = np.concatenate([u, v.conj()], axis=1)
    separated = (np.linalg.pinv(matrix) @ values[..., None])[:, :, 0]
    return separated.T


def recover_symbols(iq, sample_rate):
    step = 256
    samples = iq.shape[1] // step * step
    power = np.mean(abs(iq[0, :samples].reshape(-1, step)) ** 2, axis=1)
    active = binary_closing(power > 3 * np.quantile(power, .1), structure=np.ones(9))
    edges = np.diff(np.r_[False, active, False].astype(int))
    bursts = []
    for start, stop in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)):
        if (stop - start) * step / sample_rate < .005:
            continue
        left = max(0, int(start * step - .0001 * sample_rate))
        right = min(iq.shape[1], int(stop * step + .0002 * sample_rate))
        window = iq[:, left:right]
        front = d.frontend(window[0], sample_rate)
        timing, cfo = front["h"], front["cfo_hz"]
        rows = []
        for row in range(50):
            indices = timing + d.C + row * d.L + np.arange(d.N)
            if indices[-1] >= window.shape[1]:
                break
            mixed = window[:, indices] * np.exp(-2j * np.pi * cfo * (indices - timing) / sample_rate)
            rows.append(np.fft.fft(mixed)[:, d.K % d.N])
        if len(rows) == 50:
            bursts.append(np.asarray([separate_pair(rows, row) for row in range(0, 50, 2)], np.complex64))
    if not bursts:
        raise ValueError("no complete 50-symbol Moonlight bursts")
    return np.asarray(bursts)


def load_graph():
    lines = (HERE / "wimax_2304_0_5.alist").read_text().splitlines()
    adjacency = [[int(value) - 1 for value in line.split() if int(value)]
                 for line in lines[2308:]]
    if len(adjacency) != 1152:
        raise ValueError("invalid WiMAX graph")
    row_index, column_index = zip(*[(row, col) for row, cols in enumerate(adjacency) for col in cols])
    graph = csr_matrix((np.ones(len(column_index), np.uint8), (row_index, column_index)), shape=(1152, 2304))
    edges = np.asarray(column_index)
    starts = np.r_[0, np.cumsum([len(cols) for cols in adjacency])[:-1]]
    check_slot = np.repeat(np.arange(1152), [len(cols) for cols in adjacency])
    target = (np.arange(1152) // 96 == 5).astype(np.uint8)
    return graph, edges, starts, check_slot, target


def correct(llr, graph_data):
    graph, edges, starts, check_slot, target = graph_data
    hard = np.asarray(llr < 0, np.uint8)
    messages = np.zeros(len(edges))
    total = llr.copy()
    for iteration in range(16):
        if not np.any(((graph @ hard) % 2) ^ target):
            return hard, iteration
        extrinsic = total[edges] - messages
        negative = extrinsic < 0
        parity = (np.bitwise_xor.reduceat(negative, starts)[check_slot] ^ target[check_slot]) ^ negative
        magnitude = abs(extrinsic)
        first = np.minimum.reduceat(magnitude, starts)
        second = np.minimum.reduceat(np.where(magnitude == first[check_slot], np.inf, magnitude), starts)
        unique = np.add.reduceat((magnitude == first[check_slot]).astype(int), starts) == 1
        minimum = np.where((magnitude == first[check_slot]) & unique[check_slot],
                           second[check_slot], first[check_slot])
        messages = .8 * np.where(parity, -minimum, minimum)
        total = llr + np.bincount(edges, weights=messages, minlength=2304)
        hard = (total < 0).astype(np.uint8)
    raise ValueError("LDPC parity check failed after 16 iterations")


def recover_words(symbols, gather):
    words = symbols[:, 1:]
    pairs = np.arange(24)
    words = words[:, pairs[:, None], ((5 >> (pairs % 3)) & 1)[:, None] ^ np.arange(2)]
    words = words.reshape(len(words), 4, 12, 1536)
    llr = d.gray_demap(words, 64)["llr"] * np.array([1, -1, -1, -1, -1, -1])
    llr = llr.reshape(-1, 110592)[:, gather].reshape(-1, 2304)
    graph = load_graph()
    output = np.empty((len(llr), 1152), np.uint8)
    counts = Counter()
    for index, codeword in enumerate(llr):
        corrected, iterations = correct(codeword, graph)
        output[index] = corrected[:1152]
        counts[iterations] += 1
    packed = np.packbits(output, axis=1).reshape(len(symbols), 4, 48, 144)
    return packed, counts


def sequence():
    bits = [1] * 15
    for index in range(15, 32767):
        bits.append(bits[index - 14] ^ bits[index - 15])
    return np.asarray(bits, np.uint8)


def extract_video(words):
    serial = np.roll(np.unpackbits(words, axis=-1).reshape(*words.shape[:-1], 12, 96), -1, axis=-1)
    bits = np.roll(serial.reshape(*words.shape[:-1], 1152), -28, axis=-2).reshape(-1, 48 * 1152)
    bits ^= sequence()[(5097 + np.arange(48 * 1152)) % 32767]
    banks = np.packbits(bits, axis=-1).reshape(-1, 24, 288)
    payload = bytearray()
    sequence_numbers = []
    for bank in banks:
        header = bank[0, :8]
        if not np.all(bank[:, :8] == header) or header[7] != 90:
            raise ValueError("Moonlight record header invalid")
        number = int(header[0])
        if sequence_numbers and number != (sequence_numbers[-1] + 1) % 256:
            raise ValueError("Moonlight record sequence gap")
        sequence_numbers.append(number)
        length = int.from_bytes(header[1:3].tobytes(), "big")
        offset = int.from_bytes(header[3:7].tobytes(), "big") // 32
        data = bank[:, 8:].tobytes()[offset:]
        if length > len(data) or any(data[length:]):
            raise ValueError("Moonlight record length/padding invalid")
        payload.extend(data[:length])
    return bytes(payload), sequence_numbers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="two-channel complex64 NumPy IQ file")
    parser.add_argument("--output", type=Path, required=True, help="HEVC fragment output path")
    args = parser.parse_args()
    meta = json.loads(args.capture.with_suffix(".json").read_text())
    if meta.get("sha256") and sha256(args.capture) != meta["sha256"]:
        raise ValueError("capture hash mismatch")
    iq = np.load(args.capture, allow_pickle=False, mmap_mode="r")
    if iq.dtype != np.complex64 or iq.shape != tuple(meta["shape"]) or iq.shape[0] != 2:
        raise ValueError("capture type/shape mismatch")
    with gzip.open(HERE.parent / "ar8030/tables/decoder_tables.json.gz", "rt") as stream:
        table = json.load(stream)
    gather = np.asarray(table["mcs10"]["map"])
    if gather.shape != (110592,):
        raise ValueError("MCS10 gather map invalid")
    symbols = recover_symbols(iq, float(meta["sample_rate"]))
    words, iterations = recover_words(symbols, gather)
    video, sequence_numbers = extract_video(words)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(video)
    report = {"bursts": len(symbols), "ldpc_words": int(sum(iterations.values())),
              "ldpc_iterations": dict(sorted(iterations.items())),
              "record_sequences": sequence_numbers, "hevc_bytes": len(video),
              "hevc_sha256": hashlib.sha256(video).hexdigest()}
    args.output.with_suffix(args.output.suffix + ".json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
