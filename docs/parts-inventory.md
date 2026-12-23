# Parts inventory (22 December 2026)

Optics, lighting and mounting parts on hand, read from the photos taken on 22 December 2026 (`IMG_8436`–`IMG_8541`, kept outside git). Quantities come from bag labels and packing slips, not a hand count. Terms: [glossary.md](glossary.md). LED and driver facts: [vendors/luxeon-star-led-parts.md](vendors/luxeon-star-led-parts.md).

## Filters

| Part | What it is | Use | Photo |
|------|------------|-----|-------|
| Edmund 65-689 | 470 nm bandpass, 10 nm FWHM, 25 mm | **Excitation**: in front of the 470 nm LED | 8456 |
| Edmund 64-626 | 525 nm longpass, 25 mm, 3 mm thick, **OD 2** | **Emission**: in the filter wheel. Passes about 1% of blue light. | 8466 |
| Thorlabs FBH630-10 | 630 nm bandpass, 10 nm FWHM | Not for GFP | 8483 |
| Player One Phoenix Wheel 8 × 1.25″ | Motorised filter wheel, USB-C, M42×0.75; 168 mm across, 21 mm thick, 543 g | Holds the emission filters, between camera and lens. The slots take 1.25″ filter cells (M28.5×0.6 thread, body up to 8.5 mm thick), so an unmounted 25 mm filter needs a cell. | 8440–8442 |

The FluorCam v1 525/15 nm bandpass is not in the photos.

## Lenses

| Lens | Mount | Format | Photo |
|------|-------|--------|-------|
| 75 mm f/2.8 (**fitted**) | C | 1/1.8″, smaller than the 1/1.2″ sensor | 8443, 8444 |
| Commonlands CIL555, 35 mm f/2.6, "FA 35mm" | C | 1.2″; focus scale marked to 0.2 | 8526–8530 |
| Commonlands CIL554, 25 mm f/2.6 (wrapped) | C | 1.2″ | 8531–8533 |
| 25 mm f/2.8 | C | 1.1″ | 8521, 8522 |
| "FA 12mm" (did not focus, run `2026-12-22-2230`) | C | 1.2″ | 8445, 8446, 8518 |
| Arducam 16 mm f/1.4 | C | Not read | 8523–8525 |
| 8–50 mm f/1.4 zoom, "3 Mega Pixel" | C | Not marked | 8519, 8520 |
| Arducam 2.8–12 mm f/1.6 zoom | C | Not marked | 8516, 8517 |
| Commonlands CIL075, 75 mm f/3.5 (wrapped) | M12 | Not marked | 8534 |
| Unmarked zoom tube | Not known | Not marked | 8513–8515 |

## LEDs

| Part | Colour | Qty | Photo |
|------|--------|-----|-------|
| SW-12-B4 | Blue 470 nm | 3 | 8475 |
| SW-12-C2 | Cyan 505 nm | 3 | 8457 |
| SW-12-G3 | Green 530 nm | 3 | 8464 |
| SW-12-L1 | Lime 567 nm | 3 | 8476 |
| SP-01-A8 | Amber 590 nm | 4 | 8472 |
| SW-01-E4 | Red-orange 617 nm | 4 | 8473 |
| SP-01-D2 | Deep red 655 nm | 4 | 8474 |
| Chanzon 3 W bare chip | Royal blue 440 nm | 10 | 8454 |
| Chanzon 3 W bare chip | Green 520–525 nm | 10 | 8465 |

## Drivers, cooling and light shaping

| Part | What it is | Qty | Photo |
|------|------------|-----|-------|
| 3021-D-E-700 BuckPuck | 700 mA LED driver | 7 (3 + 4) | 8467, 8480 |
| N25-15B | 25 mm square × 15 mm heat sink, 15.5 °C/W | 3 | 8481 |
| LXT-O-9 | 25 mm thermal tape, 9 pieces a sheet | 3 sheets | 8479 |
| OPC1-1-COL | Dialight 7° optic, 11 mm | 4 | 8452, 8453 |
| 141-180 | Polymer Optics 6° optic, 15 mm | 4 (packing slip only) | 8450 |
| Carclo 10193 / 10431 | 8.7° optic, 20 mm / holder | 10 / 25 | 8458, 8462 |
| Thorlabs DG10-1500 | 1″ ground-glass diffuser | 1 | 8469 |
| Thorlabs AC254-030-A | 1″ achromat, f = 30 mm | 1 | 8468 |
| Plate beam splitter | 50 × 50 mm, 50:50 | 1 | 8477 |

## Gantry carriage plate

From Sovol's drawing `JXHSV08-06001-b` in the [SV08 repository](https://github.com/Sovol3d/SV08) (`PDF/04钣金 sheet metal/`). The shape matches the photographed plate (8486–8499). The camera mount bolts to its three M3 holes:

| Hole | X (mm) | Z (mm) |
|------|--------|--------|
| Upper right | +25.7 | +18.0 |
| Lower right | +20.7 | −18.0 |
| Lower left | −25.0 | −24.5 |

Seen from the front, measured from the centre of the four rail-block screws. The two lower heights are worked out from the drawing's edge dimensions, so check the pattern with a test print. The belt-clamp flanges stand 8.5 mm out from the plate face, so the mount needs clearance there.

## To identify

- Clear cube or block in an unlabelled bag (8460, 8461); the team thinks a mirror block; possibly a beam-splitter cube
- Black ring with adjustment screws, about 88 mm across (8535–8541): Player One's tilt plate, used on a telescope to set the sensor square to the beam. The new camera mount copies its bolt circle and outside diameter
