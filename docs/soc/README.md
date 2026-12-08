# SoC and chip studies

[Documentation index](../../README.md)

Silicon, registers, memory and media/peripheral behavior. Keep board wiring and measurement conditions explicit.

## AR9201 SoC

- [Artosyn AR9201 / Sirius SoC: CPU, media, baseband and inter-core boundaries](ar9201.md)
- [AR9201 radio protocol, training and baseband controls](../protocols/ar9201-radio-protocol.md)
- [Moonlight VTX device implementation](../devices/avatar-moonlight-vtx.md)

## AR8030 radio

- [Artosyn AR8030 radio firmware](ar8030.md)
- [AR8030 recovered baseband register map](ar8030-baseband-registers.md)
- [AR8030 DEV receive startup and search](ar8030-receive-startup.md)

## AR9311 platform and display

- [Artosyn Proxima-9311 / AR9311](ar9311.md)
- [AR9311 platform registers and ownership](ar9311-platform.md)
- [AR9311 stock ADC, temperature and PWM findings](ar9311-analog-and-pwm.md)
- [AR9311 stock GE2D: bitmap ABI, alpha and DMA ownership](ar9311-ge2d.md)

## AR9311 video decoder

- [AR9311 stock decoder initialization and framebuffer setup](ar9311-decoder-initialization.md)
- [AR9311 stock decoder command dispatch](ar9311-decoder-commands.md)

## AR9311 camera and ISP

- [P1 SC231AI camera and stock ISP findings](ar9311-p1-camera.md)
- [AR9311 reference NT99235 camera path](ar9311-nt99235-camera.md)
- [NT99235 ISP reconstruction, statistics and adaptive state](ar9311-nt99235-isp.md)
- [AR9311 ISP coefficient formats and fixed curves](ar9311-isp-coefficient-formats.md)

## G11 companion MCU

- [G11 GD32 identification and memory evidence](g11-gd32-memory.md)
- [G11 battery measurement and service-input reconstruction](g11-battery-and-service-inputs.md)
