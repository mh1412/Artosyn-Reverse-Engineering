// SPDX-License-Identifier: GPL-3.0-only
import { Buffer } from 'buffer';
// AR8030 packet layout follows kestrel-gnd radio/ar8030_link_video.cpp,
// d1851d570a9eb8948a81423cc604143270b4dddb. See THIRD_PARTY.md.
const MARKER = Buffer.from([0, 0, 1, 0x80]);
const TRAILER = Buffer.from([0xee, 0x29, 0x55, 0x9f]);
const START = Buffer.from([0, 0, 0, 1]);
const MAX = 2 * 1024 * 1024;

export class RadioVideo {
  constructor(onPacket, onFault = () => {}, allowStrips = false) { this.allowStrips = allowStrips; this.onPacket = onPacket; this.onFault = onFault; this.reset(); }
  reset() { this.buffer = Buffer.alloc(0); }
  push(data) {
    this.buffer = Buffer.concat([this.buffer, data]);
    if (this.buffer.length > MAX + 128) { this.reset(); this.onFault('Video parser overflow'); return; }
    while (true) {
      const index = this.buffer.indexOf(MARKER);
      if (index < 0) { this.buffer = this.buffer.subarray(Math.max(0, this.buffer.length - 3)); return; }
      if (index) this.buffer = this.buffer.subarray(index);
      if (this.buffer.length < 45) return;
      const h = this.buffer.subarray(3, 45);
      const size = h.readUInt32LE(4), extra = h[31];
      const sum = h.subarray(2).reduce((a, b) => (a + b) & 255, 0);
      if (sum !== h[1] || extra > 64 || size < 3 || size > MAX) {
        this.buffer = this.buffer.subarray(4); this.onFault('Invalid radio video header'); continue;
      }
      const end = 45 + extra + size + 4;
      if (this.buffer.length < end) return;
      if (!this.buffer.subarray(end - 4, end).equals(TRAILER)) {
        this.buffer = this.buffer.subarray(4); this.onFault('Invalid radio video trailer'); continue;
      }
      const payload = this.buffer.subarray(45 + extra, end - 4);
      let valid = true;
      const extensions = this.buffer.subarray(45, 45 + extra);
      for (let at = 0; at + 2 <= extra;) {
        const n = extensions[at];
        if (n < 2 || at + n > extra) break;
        if (n === 6 && extensions[at + 1] === 2) {
          let xor = 0, i = 0;
          for (; i + 4 <= payload.length; i += 4) xor ^= payload.readUInt32LE(i);
          for (; i < payload.length; i++) xor ^= payload[i];
          valid = (xor >>> 0) === extensions.readUInt32LE(at + 2);
        }
        at += n;
      }
      const metadata = { fps: h[9], picture: h.readUInt16LE(12), width: h.readUInt16LE(14),
        height: h.readUInt16LE(16), numbered: !!(h[32] & 0x60), last: !!(h[32] & 0x40),
        stripIndex: h[32] & 31, overlap: h[8],
        strip: !!(h[32] & 0x60) && !!(h[32] & 0x80) && h[33] === 0x4b };
      this.buffer = this.buffer.subarray(end);
      if (!valid) { this.onFault('Video slice checksum mismatch'); continue; }
      if (metadata.strip && !this.allowStrips) { this.onFault('Strip video is unsupported. Select whole-picture video.'); continue; }
      if (metadata.strip && (metadata.stripIndex > 3 || metadata.overlap > 32)) { this.onFault('Invalid strip header'); continue; }
      if (metadata.width < 160 || metadata.width > 4096 || metadata.height < 120 || metadata.height > 2160 ||
          metadata.fps < 1 || metadata.fps > 240) { this.onFault('Invalid video dimensions'); continue; }
      this.onPacket(payload, metadata);
    }
  }
}

export function splitAnnexB(data) {
  const starts = [];
  for (let i = 0; i + 3 <= data.length; i++) {
    if (data[i] === 0 && data[i + 1] === 0 && data[i + 2] === 1) {
      starts.push({ prefix: i > 0 && data[i - 1] === 0 ? i - 1 : i, payload: i + 3 }); i += 2;
    }
  }
  return starts.map((start, i) => data.subarray(start.payload, starts[i + 1]?.prefix ?? data.length))
    .filter(nal => nal.length >= 2 && !(nal[0] & 0x80));
}

export function hevcCodec(sps) {
  const rbsp = [];
  for (let i = 2; i < sps.length; i++) {
    if (i >= 4 && sps[i] === 3 && sps[i - 1] === 0 && sps[i - 2] === 0) continue;
    rbsp.push(sps[i]);
  }
  if (rbsp.length < 13) return 'hvc1.1.6.L153.B0';
  const b = Buffer.from(rbsp), general = b[1];
  let compat = b.readUInt32BE(2), reverse = 0;
  for (let i = 0; i < 32; i++) { reverse = (reverse * 2 + (compat & 1)) >>> 0; compat >>>= 1; }
  const constraints = [...b.subarray(6, 12)];
  while (constraints.length && constraints.at(-1) === 0) constraints.pop();
  return `hvc1.${['', 'A', 'B', 'C'][general >> 6]}${general & 31}.${reverse.toString(16).toUpperCase()}.${general & 32 ? 'H' : 'L'}${b[12]}` +
    constraints.map(v => '.' + v.toString(16).toUpperCase()).join('');
}

export class AccessUnits {
  constructor(onFrame, onFormat = () => {}) {
    this.onFrame = onFrame; this.onFormat = onFormat; this.parameters = new Map(); this.clock = 0; this.reset();
  }
  reset() { this.parts = []; this.bytes = 0; this.hasVcl = false; this.key = false; this.waitKey = true; this.picture = null; }
  packet(payload, metadata) {
    if (this.picture !== null && metadata.picture !== this.picture) this.flush();
    this.picture = metadata.picture; this.metadata = metadata;
    for (const nal of splitAnnexB(payload)) {
      const type = (nal[0] >> 1) & 63;
      if ([32, 33, 34].includes(type)) {
        if (nal.length > 65536) continue;
        const previous = this.parameters.get(type);
        if (previous && !previous.equals(nal)) this.reset();
        this.parameters.set(type, Buffer.from(nal));
        if (type === 33) this.onFormat({ codec: hevcCodec(nal), ...metadata });
        continue;
      }
      if (type === 35) { this.flush(); continue; }
      const vcl = type <= 31;
      if (vcl && nal.length < 3) continue;
      if (vcl && (nal[2] & 0x80) && this.hasVcl) this.flush();
      if (vcl) { this.hasVcl = true; this.key ||= type >= 16 && type <= 21; }
      this.parts.push(START, nal); this.bytes += nal.length + 4;
      if (this.bytes > MAX) this.reset();
    }
    if (metadata.numbered && metadata.last) this.flush();
  }
  flush() {
    if (this.hasVcl && (!this.waitKey || this.key) && [32, 33, 34].every(k => this.parameters.has(k))) {
      const prefix = this.key ? [32, 33, 34].flatMap(k => [START, this.parameters.get(k)]) : [];
      this.waitKey = false;
      this.clock += Math.round(1000000 / (this.metadata?.fps || 60));
      this.onFrame({ data: Buffer.concat([...prefix, ...this.parts]), key: this.key, timestamp: this.clock, metadata: this.metadata });
    }
    this.parts = []; this.bytes = 0; this.hasVcl = false; this.key = false;
  }
}
