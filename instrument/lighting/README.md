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

Check it from the command line:

```bash
cd instrument/lighting/schematic
kicad-cli sch erc --severity-all led-excitation.kicad_sch
kicad-cli sch export pdf -o led-excitation.pdf led-excitation.kicad_sch
```

The BuckPuck pin numbers follow the order printed on its case (VIN−, VIN+, REF, CTL, LED−, LED+). Check them against the part before wiring. No footprints are assigned; it is a wiring diagram, not a board.
