# Artosyn Reverse Engineering

A research library for stock Artosyn-based video systems. Each study identifies
its hardware and distinguishes firmware analysis, measured behavior, and
reported findings.

## 🧭 Choose a path

| If you want to… | Start with |
| --- | --- |
| Identify a product and its hardware | [Device studies](docs/devices/README.md) and [system video paths](docs/systems/video-paths.md) |
| Compare AR8030 and AR9201 radio signals | [AR8030 waveform](docs/protocols/ar8030-sdr-demodulation.md), [AR8030 registers](docs/soc/ar8030-baseband-registers.md), and [AR9201 radio study on Moonlight VTX](docs/protocols/ar9201-radio-protocol.md) |
| Understand boot and update behavior | [Firmware architecture](docs/firmware/architecture-and-updates.md) and [boot/recovery studies](docs/firmware/README.md) |
| Reproduce an SDR decode | [AR8030 decoder](tools/ar8030/README.md) or [AR9201 decoder using a Moonlight VTX capture](tools/moonlight/README.md) |
| See what is established and what remains open | [Research status](docs/research-status.md) |

**Example research trail:** [Moonlight VTX](docs/devices/avatar-moonlight-vtx.md)
→ [AR9201 SoC](docs/soc/ar9201.md)
→ [radio protocol](docs/protocols/ar9201-radio-protocol.md)
→ [SDR experiment](docs/experiments/moonlight-sdr-decoding.md)
→ [offline decoder](tools/moonlight/README.md).

## 📚 Browse by subject

| Section | What it covers |
| --- | --- |
| [Devices and teardowns](docs/devices/README.md) | Product identity, board wiring and installed components |
| [Systems and media paths](docs/systems/README.md) | Linux services, camera-to-display paths and application roles |
| [SoCs, registers and media engines](docs/soc/README.md) | AR9311, AR8030, AR9201, codecs and peripherals |
| [Firmware, boot and recovery](docs/firmware/README.md) | Images, storage, startup, update engines and binary internals |
| [Protocols and transports](docs/protocols/README.md) | Host, radio, management and media formats |
| [Experiments and validation](docs/experiments/README.md) | SDR captures, electrical tests and bounded hardware findings |
| [References](docs/references/README.md) | Public sources, pinned analysis inputs and their limits |

## Complete page index

Every documentation page is linked below. Expand a section to browse its studies.

<details>
<summary><strong>Devices and teardowns</strong></summary>

**Ascent**

- [Ascent VRX / Gnd485: hardware, buttons, buzzer and wiring](docs/devices/ascent-vrx.md)
- [Ascent Lite VTX / Sky482](docs/devices/ascent-lite-vtx.md)

**BETAFPV**

- [BETAFPV P1 Air](docs/devices/betafpv-p1-air.md)
- [BETAFPV P1 HD VRX Nano: HDMI, buttons, buzzer and wiring](docs/devices/betafpv-p1-vrx-nano.md)
- [BETAFPV P1 / VR04 HD goggles: LCD, buttons, buzzer and wiring](docs/devices/betafpv-vr04-hd-goggles.md)
- [BETAFPV VR04 stock platform and related air-unit notes](docs/devices/betafpv-vr04-reference.md)

**Avatar**

- [Moonlight VTX: Sirius/AR9201 host, FreeRTOS, media and RF architecture](docs/devices/avatar-moonlight-vtx.md)

**Skydroid G11**

- [Skydroid G11](docs/devices/skydroid-g11.md)
- [G11 stock Linux platform, radio and connectors](docs/devices/g11-stock-platform.md)

</details>

<details>
<summary><strong>Systems and media paths</strong></summary>

**Overview**

- [System architecture and video paths](docs/systems/video-paths.md)

**Ascent**

- [Gnd485 stock Linux service architecture](docs/systems/ascent-stock-architecture.md)
- [Ascent air/ground architecture and radio-role reuse](docs/systems/ascent-air-ground-comparison.md)
- [Ascent stock compressed-video extraction](docs/systems/ascent-groundstation.md)
- [Gnd485 stock display hardware and timing](docs/systems/ar9311-display-pipeline.md)

**BETAFPV**

- [VR04 reference stock media graph and MPP interfaces](docs/systems/vr04-stock-media.md)

**Skydroid G11**

- [G11 vendor SDK: services and implementation limits](docs/systems/g11-vendor-sdk.md)
- [G11 stock UDP and RTSP video ingestion](docs/systems/g11-stock-video-ingest.md)
- [G11 stock decoder, fallback picture and display lifecycle](docs/systems/g11-stock-display-lifecycle.md)

</details>

<details>
<summary><strong>SoCs, registers and media engines</strong></summary>

**AR9201 SoC**

- [Artosyn AR9201 / Sirius SoC: CPU, media, baseband and inter-core boundaries](docs/soc/ar9201.md)

**AR8030 radio**

- [Artosyn AR8030 radio firmware](docs/soc/ar8030.md)
- [AR8030 recovered baseband register map](docs/soc/ar8030-baseband-registers.md)
- [AR8030 DEV receive startup and search](docs/soc/ar8030-receive-startup.md)

**AR9311 platform and display**

- [Artosyn Proxima-9311 / AR9311](docs/soc/ar9311.md)
- [AR9311 platform registers and ownership](docs/soc/ar9311-platform.md)
- [AR9311 stock ADC, temperature and PWM findings](docs/soc/ar9311-analog-and-pwm.md)
- [AR9311 stock GE2D: bitmap ABI, alpha and DMA ownership](docs/soc/ar9311-ge2d.md)

**AR9311 video decoder**

- [AR9311 stock decoder initialization and framebuffer setup](docs/soc/ar9311-decoder-initialization.md)
- [AR9311 stock decoder command dispatch](docs/soc/ar9311-decoder-commands.md)

**AR9311 camera and ISP**

- [P1 SC231AI camera and stock ISP findings](docs/soc/ar9311-p1-camera.md)
- [AR9311 reference NT99235 camera path](docs/soc/ar9311-nt99235-camera.md)
- [NT99235 ISP reconstruction, statistics and adaptive state](docs/soc/ar9311-nt99235-isp.md)
- [AR9311 ISP coefficient formats and fixed curves](docs/soc/ar9311-isp-coefficient-formats.md)

**G11 companion MCU**

- [G11 GD32 identification and memory evidence](docs/soc/g11-gd32-memory.md)
- [G11 battery measurement and service-input reconstruction](docs/soc/g11-battery-and-service-inputs.md)

</details>

<details>
<summary><strong>Firmware, boot and recovery</strong></summary>

**Overview and image formats**

- [Firmware components, formats and update paths](docs/firmware/architecture-and-updates.md)
- [OTRA containers and extraction-tool boundaries](docs/firmware/otra-extraction.md)
- [AR9201 FreeRTOS architecture on Moonlight VTX: tasks, Linux RPC and hardware coordination](docs/firmware/ar9201-rtos-architecture.md)

**AR8030 radio**

- [AR8030 loading, transports and driver lifecycle](docs/firmware/ar8030-loading-and-driver.md)
- [AR8030 boot, worker reconstruction and host lifecycle](docs/firmware/ar8030-boot-and-lifecycle.md)
- [AR8030 stock configuration and board boundaries](docs/firmware/ar8030-configuration.md)
- [AR8030 stock factory records and flash access](docs/firmware/ar8030-factory-storage.md)
- [AR8030 internal service construction](docs/firmware/ar8030-internal-services.md)
- [AR8030 command construction and physical frame duration](docs/firmware/ar8030-command-engine.md)
- [AR8030 transmit scheduling and stream ownership](docs/firmware/ar8030-tx-and-stream-ownership.md)
- [AR8030 power-control reconstruction](docs/firmware/ar8030-power-control.md)

**Ascent access and updates**

- [Ascent stock root access and account overlays](docs/firmware/ascent-root-access.md)
- [Ascent stock startup and one-shot maintenance hooks](docs/firmware/ascent-startup-hooks.md)
- [Ascent stock update engine and authentication](docs/firmware/ascent-stock-updater.md)
- [Ascent Lite ASW update engine and bank selection](docs/firmware/ascent-air-unit-updater.md)
- [Ascent PC-tool dispatch and cross-model update boundaries](docs/firmware/ascent-update-compatibility.md)

**Ascent storage and recovery**

- [Gnd485 NAND layout, GPT and environment](docs/firmware/gnd485-nand-and-gpt.md)
- [Gnd485 U-Boot access and USB RAM loading](docs/firmware/gnd485-ram-boot.md)
- [Sky482 NAND capture and controller page layout](docs/firmware/sky482-nand-layout.md)
- [Ascent Lite recovery references and unresolved boot stages](docs/firmware/ascent-lite-recovery-references.md)

**BETAFPV**

- [P1 stock boot and NAND findings](docs/firmware/p1-boot-and-recovery.md)
- [P1 stock calibration and persistent storage](docs/firmware/p1-calibration-and-settings.md)
- [Reference P1_SKY stock access and package boundaries](docs/firmware/vr04-stock-access.md)

**G11 companion MCU**

- [G11 stock MCU images, trainer timing and feedback commands](docs/firmware/g11-stock-mcu-reconstruction.md)
- [G11 stock MCU update protocol](docs/firmware/g11-stock-mcu-update.md)
- [G11 stock power signals and reset behavior](docs/firmware/g11-power-and-shutdown.md)

**AR9311 codec**

- [Wave521C codec firmware reconstruction](docs/firmware/wave521c-reconstruction.md)

</details>

<details>
<summary><strong>Protocols and transports</strong></summary>

**Overview**

- [Protocol layers and recovered formats](docs/protocols/layers-and-formats.md)

**AR8030 host and radio**

- [AR8030 host-link framing, sockets and telemetry](docs/protocols/ar8030-host-link.md)
- [AR8030 internal data framing, events and routing](docs/protocols/ar8030-internal-data.md)
- [AR8030 wireless MAC and control formats](docs/protocols/ar8030-wireless-format.md)
- [AR8030 over-the-air waveform, bit ordering and SDR demodulation](docs/protocols/ar8030-sdr-demodulation.md)
- [AR8030 acquisition, timing and resource management](docs/protocols/ar8030-link-management.md)
- [AR8030 channel measurement and selection](docs/protocols/ar8030-channel-policy.md)
- [AR8030 automatic channel scanning and service lifecycle](docs/protocols/ar8030-automatic-channel-scan.md)
- [AR8030 channel and remote-synchronization reconstruction](docs/protocols/ar8030-channel-integration.md)

**AR9201 radio, measured on Moonlight VTX**

- [AR9201 over-the-air protocol, training and baseband controls](docs/protocols/ar9201-radio-protocol.md)
- [AR9201 waveform and dual-RX decode from Moonlight VTX](docs/protocols/moonlight-radio.md)

**Ascent management and media**

- [Ascent USB management and file-transfer protocol](docs/protocols/ascent-usb-management.md)
- [Ascent stock backend control and derived telemetry](docs/protocols/ascent-backend-control.md)
- [Ascent stock application messages](docs/protocols/ascent-application-streams.md)
- [Ascent GUI status and forwarded MSP, 18.21.10](docs/protocols/ascent-stock-msp.md)

**BETAFPV transport and media**

- [VR04 reference AR8030 SDIO and IP transport](docs/protocols/vr04-sdio-transport.md)
- [VR04 reference media sessions and tiled HEVC records](docs/protocols/vr04-video-session.md)
- [P1 stock UDP video records](docs/protocols/p1-video-adapter.md)
- [VR04 stock UI, channel numbering and air-directed controls](docs/protocols/vr04-stock-ui.md)

**Skydroid G11**

- [G11 stock MCU inputs and dual wire formats](docs/protocols/g11-stock-inputs.md)
- [G11 stock video-control socket](docs/protocols/g11-stock-video-control.md)

</details>

<details>
<summary><strong>Experiments and validation</strong></summary>

**AR8030 over-the-air reception**

- [SDR packet and video decoding: measured results and reproduction limits](docs/experiments/ar8030-sdr-decoding.md)

**AR9201 over-the-air reception**

- [Dual-receiver IQ capture and verified HEVC recovery](docs/experiments/moonlight-sdr-decoding.md)

**Ascent access and recovery**

- [Ascent file uploads: acknowledgement, persistence and session state](docs/experiments/ascent-file-upload.md)
- [Ascent Lite script-upload incident and verified flash repair](docs/experiments/ascent-lite-flash-repair.md)
- [Gnd485 UART0: baud limitation and scope measurements](docs/experiments/ascent-uart0.md)

**AR9311 media**

- [AR9311 slice and incomplete-picture decoding](docs/experiments/ar9311-slice-decoding.md)
- [NT99235 capture validation and corrected interpretations](docs/experiments/nt99235-camera-validation.md)

**Skydroid G11**

- [G11 stock PPM contact and electrical observation](docs/experiments/g11-stock-ppm.md)
- [G11 stock player decoded-pixel validation](docs/experiments/g11-stock-video-validation.md)

</details>

<details>
<summary><strong>Research tools and references</strong></summary>

**Offline decoders**

- [AR8030 SDR decoder and sample](tools/ar8030/README.md)
- [AR9201 dual-RX IQ decoder and Moonlight VTX sample](tools/moonlight/README.md)

**Reference studies**

- [Public references and their research scope](docs/references/README.md)
- [AR8030 analysis inputs and method](docs/references/ar8030-analysis-method.md)
- [AR93xx SDK history](docs/references/ar93xx-sdk-history.md)

</details>

## Scope and evidence

This library documents stock hardware and firmware. Controlled probes and
diagnostic tools are included when they establish a stock finding; modified
behavior is identified separately. A shared chip or product-family name does
not establish interchangeable firmware, pinouts or protocols.

- [Research coverage and open questions](docs/research-status.md)
- [Project structure](docs/structure.md)
- [Documentation conventions and evidence labels](CONTRIBUTING.md)
