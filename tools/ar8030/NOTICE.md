# Provenance and licensing

The decoder implements independently supplied AR8030 research. Exact carrier
maps, parity rows, syndromes, transforms and masks are attributed to that
research, not claimed as original discoveries of this implementation.

`tables/decoder_tables.json.gz` losslessly compresses the supplied JSON; its
decompressed SHA-256 is
`b363c5c3f76f3b60793132421bae006065a3415a6c6090b2205c7bc5db15ef4b`.
No independent redistribution license accompanied those tables. Inclusion here
is at the contributor's request and does not invent a license or grant broader
redistribution rights. The original reconstructed example parameter sets remain
inside the exact table document for provenance; the tools never emit or use
them as received video.

`video/video.js` is the existing Kestrel Web native video parser, copied unchanged.
Its upstream framing reference is Kestrel Ground's `radio/ar8030_link_video.cpp`,
revision `d1851d570a9eb8948a81423cc604143270b4dddb`. It is GPL-3.0-only; the complete
license is in [video/LICENSE](video/LICENSE). `extract_video.mjs` is its extraction
adapter, with a relative import and no application UI or network service.
These names identify public software provenance, not individual lab devices.

Python receiver/calibration code and tests are retained from the research
implementation with portability, input checking and CLI changes. No blanket
relicensing of independently supplied material is asserted. NumPy, SciPy,
Node.js and FFmpeg are separately installed dependencies, not bundled binaries.

No raw lab captures, account information, addresses, device serial numbers,
session identifiers or private filesystem paths are distributed here.
