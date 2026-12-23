# Lighting

Excitation lighting for fluorescence imaging. **Plan only: nothing here is built or tested yet.**

Wiring and heat-sink plan: [docs/lighting-excitation.md](../../docs/lighting-excitation.md). Parts on hand: [docs/vendors/luxeon-star-led-parts.md](../../docs/vendors/luxeon-star-led-parts.md). Control options: [docs/lighting-control-options.md](../../docs/lighting-control-options.md).

## Schematic

[`schematic/`](schematic/) is a KiCad 10 project for one GFP excitation channel: three blue LEDs on one BuckPuck driver, switched by a gateway GPIO through an optocoupler. The LEDs stay off unless the GPIO is driven high.

| File | What it is |
|------|------------|
| [led-excitation.pdf](schematic/led-excitation.pdf) | Rendered schematic for review |
| `led-excitation.kicad_sch` / `.kicad_pro` | KiCad project. Open with `kicad schematic/led-excitation.kicad_pro`. |
| `fluorcam.kicad_sym` + `sym-lib-table` | Project-local library with the BuckPuck symbol (KiCad has none) |

A second project, `toolhead-adapter.kicad_sch`, is the planned board that replaces the toolhead board: the printer's 24 V and USB plugs, a 5 V converter, a Raspberry Pi Pico, four BuckPuck LED drivers, LED headers and expansion headers ([toolhead-adapter.pdf](schematic/toolhead-adapter.pdf)). See [docs/lighting-controller.md](../../docs/lighting-controller.md).

Protoboard placement mock-up: [protoboard-layout.png](protoboard/protoboard-layout.png), drawn by `protoboard/layout.py`. Solder-side wiring view: [protoboard-wiring.png](protoboard/protoboard-wiring.png), with a checklist in [wiring-list.md](protoboard/wiring-list.md), generated from the schematic by `protoboard/wiring.py`.

Check them from the command line (same commands for `toolhead-adapter`):

```bash
cd instrument/lighting/schematic
kicad-cli sch erc --severity-all led-excitation.kicad_sch
kicad-cli sch export pdf -o led-excitation.pdf led-excitation.kicad_sch
```

The BuckPuck pin numbers follow the order printed on its case (VIN−, VIN+, REF, CTL, LED−, LED+). Check them against the part before wiring. No footprints are assigned; it is a wiring diagram, not a board.
