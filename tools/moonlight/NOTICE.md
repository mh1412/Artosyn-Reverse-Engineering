# Attribution and scope

The offline decoder is adapted from the Moonlight dual-receiver analysis of
December 2026. It uses the AR8030 research decoder and table set already in
this repository; see [its notice](../ar8030/NOTICE.md). The WiMAX rate-1/2
alist graph is from `wimax_ldpc_lib` by William Myers, copyright 2018,
distributed under the [MIT license](LICENSE-wimax-ldpc-lib).

The IQ recording is an original over-the-air observation of stock Moonlight
39.44.18. It contains a short transmitted video fragment; the clip has no
parameter sets and is not a standalone playable video. No vendor RTOS image,
factory configuration or credentials are included. The sidecar omits the SDR
serial and host timestamps. The raw RF recording may still contain radio or
session identifiers and scene content. Six HEVC user-data SEI messages were
observed in its decoded fragment; their semantics have not been established.
