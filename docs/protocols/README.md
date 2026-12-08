# Protocols

[Documentation index](../../README.md)

Recovered formats at the host, radio, media and MCU boundaries. Hardware framing and application messages remain separate.

## Overview

- [Protocol layers and recovered formats](layers-and-formats.md)

## AR8030 host and radio

- [AR8030 host-link framing, sockets and telemetry](ar8030-host-link.md)
- [AR8030 internal data framing, events and routing](ar8030-internal-data.md)
- [AR8030 wireless MAC and control formats](ar8030-wireless-format.md)
- [AR8030 recovered baseband register map](../soc/ar8030-baseband-registers.md)
- [AR8030 over-the-air waveform, bit ordering and SDR demodulation](ar8030-sdr-demodulation.md)
- [Executable SDR decoder and exact tables](../../tools/ar8030/README.md)
- [AR8030 acquisition, timing and resource management](ar8030-link-management.md)
- [AR8030 channel measurement and selection](ar8030-channel-policy.md)
- [AR8030 automatic channel scanning and service lifecycle](ar8030-automatic-channel-scan.md)
- [AR8030 channel and remote-synchronization reconstruction](ar8030-channel-integration.md)

## AR9201 radio (Moonlight VTX observations)

- [AR9201 over-the-air protocol, training and baseband controls](ar9201-radio-protocol.md)
- [AR9201 waveform and dual-RX decode from Moonlight VTX](moonlight-radio.md)
- [Offline AR9201 IQ decoder and Moonlight VTX sample](../../tools/moonlight/README.md)

## Ascent management and media

- [Ascent USB management and file-transfer protocol](ascent-usb-management.md)
- [Ascent stock backend control and derived telemetry](ascent-backend-control.md)
- [Ascent stock application messages](ascent-application-streams.md)
- [Ascent GUI status and forwarded MSP, 18.21.10](ascent-stock-msp.md)

## BETAFPV transport and media

- [VR04 reference AR8030 SDIO and IP transport](vr04-sdio-transport.md)
- [VR04 reference media sessions and tiled HEVC records](vr04-video-session.md)
- [P1 stock UDP video records](p1-video-adapter.md)
- [VR04 stock UI, channel numbering and air-directed controls](vr04-stock-ui.md)

## Skydroid G11

- [G11 stock MCU inputs and dual wire formats](g11-stock-inputs.md)
- [G11 stock video-control socket](g11-stock-video-control.md)
