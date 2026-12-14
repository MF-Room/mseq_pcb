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
- Storage: 16 Mbit SPI NOR flash (W25Q16JV) and 256 kbit SPI FRAM (MB85RS256B)
- Power: 5 V from USB, AMS1117-3.3 regulator, ON/OFF switch
- Controls: MASTER/SLAVE sync switch, RESET and BOOT buttons
- Headers: 10-pin SWD/JTAG (1.27 mm), 4-pin I2C header for a display
- LEDs: power, MIDI activity
- Board: 2 layers, 114.7 × 69.6 mm, 1.6 mm FR-4, yellow solder mask with white silkscreen (choose
  yellow on the JLCPCB order), all parts on the top side, made for JLCPCB assembly
- Case: laser-cut 3 mm acrylic, generated from the board file: see [case/](case/)

## 3D models

KiCad's 3D library has no model for 5 of the board's parts. `fps/mseq_lib_3d.py` draws them,
simplified, from their makers' drawings into `fps/mseq_lib.3dshapes/`:

| Part | Footprint | Named by |
|---|---|---|
| MIDI sockets, DIN-504 | `mseq_lib:DIN-504` | the footprint |
| RESET and BOOT buttons, TE 1825027-5 | `mseq_lib:SW2_1825027-A_TEC` | the footprint |
| U4, STM32F413CHU6 | KiCad's `QFN-48-1EP_7x7mm_P0.5mm_EP5.6x5.6mm` | the board's copy |
| U5, CP2102N | KiCad's `SiliconLabs_QFN-20-1EP_3x3mm_P0.5mm_EP1.8x1.8mm` | the board's copy |
| USB1, HRO TYPE-C-31-M-12 | KiCad's `USB_C_Receptacle_HRO_TYPE-C-31-M-12` | the board's copy |

KiCad's footprints for the last 3 name models its library doesn't have, so only the board's copies
name the drawn ones. In Tools > Update Footprints from Library, untick "Update/reset 3D models",
or those 3 lose their models.

After changing a size in the script, rerun it:

```sh
python3 fps/mseq_lib_3d.py  # Python 3, no packages
```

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
