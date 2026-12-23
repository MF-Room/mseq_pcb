# MSeq PCB

[![KiCad ERC / DRC](https://github.com/MF-Room/mseq_pcb/actions/workflows/kicad-checks.yml/badge.svg)](https://github.com/MF-Room/mseq_pcb/actions/workflows/kicad-checks.yml)
[![License: CERN-OHL-S-2.0](https://img.shields.io/badge/License-CERN--OHL--S--2.0-blue.svg)](LICENSE)

KiCad 10 hardware design for the MSeq board, which runs
[mseq_rt](https://github.com/MF-Room/mseq_rt) apps: the microcontroller side of the
[MSeq](https://github.com/MF-Room/mseq) MIDI sequencer.

## Main specs

- MCU: STM32F413CHU6 (Arm Cortex-M4F, up to 100 MHz; mseq_rt runs it at 96 MHz), 25 MHz HSE and
  32.768 kHz LSE crystals
- MIDI: 2 × IN (H11L1M opto-isolated), 1 × OUT and 1 × THRU (74HCT125 buffered), 5-pin DIN sockets
- USB-C: USB-to-UART bridge (CP2102N) with ESD protection, also powers the board
- USB-C host: for a USB MIDI keyboard or controller, with switched, current-limited 5 V (TPS25821)
  and ESD protection (USBLC6-2)
- Storage: 16 Mbit SPI NOR flash (W25Q16JV) and 256 kbit SPI FRAM (MB85RS256B)
- Power: 5 V from USB through a TPS25200 current limiter, AMS1117-3.3 regulator, ON/OFF switch
- Controls: MASTER/SLAVE sync switch, RESET and BOOT buttons
- Headers: 10-pin SWD/JTAG (1.27 mm), 4-pin I2C header for a display
- LEDs: power, MIDI activity, USB MIDI activity
- Board: 2 layers, 122.7 × 69.6 mm, 1.6 mm FR-4
- Case: laser-cut 3 mm acrylic, generated from the board file: see [case/](case/)

## 3D models

KiCad has no 3D model for 6 of the board's parts (the MIDI sockets, the RESET and BOOT buttons,
the STM32, the CP2102N, the TPS25821 and the USB-C sockets), so `fps/mseq_lib_3d.py` draws them.

If you use Tools > Update Footprints from Library, untick "Update/reset 3D models", or the STM32,
the CP2102N, the TPS25821 and the USB-C sockets lose their 3D models.

## Related repositories

- [mseq_pcb_tb](https://github.com/MF-Room/mseq_pcb_tb): the test bench for this board
- [mseq_rt](https://github.com/MF-Room/mseq_rt): runs an MSeq app on this board, or on the desktop
- [mseq_link](https://github.com/MF-Room/mseq_link): writes an app and its data to this board
  through its USB-C port, with no debug probe
- [mseq_drivers](https://github.com/MF-Room/mseq_drivers): drivers for this board's OLED and NOR
  flash
- [mseq](https://github.com/MF-Room/mseq): a lightweight MIDI sequencer framework, written in Rust

## License

Licensed under the CERN Open Hardware Licence Version 2 - Strongly Reciprocal (`CERN-OHL-S-2.0`).
See [LICENSE](LICENSE).

Unless you explicitly state otherwise, any contribution intentionally submitted for inclusion in
mseq_pcb by you shall be licensed as CERN-OHL-S-2.0, without any additional terms or conditions.

Source location: https://github.com/MF-Room/mseq_pcb
