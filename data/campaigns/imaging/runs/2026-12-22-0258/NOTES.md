# Calibration card mosaic and edge seek, 21 December 2026

Three runs on the calibration card, from about 18:16 to 19:08 PST (02:16–03:08 UTC on 22 December). Run on the gateway (`robocam`), unattended. This run is named after the start of the last part (the 80 × 80 mm mosaic).

## Result

The card is **63.29 × 63.27 mm** from four straight-edge fits in the 80 × 80 mm mosaic. The homed edge seek gives 63.26 × 63.22 mm by a different method (gantry position plus one frame per edge). The two agree within 0.05 mm. The nominal size is not known. The QR code on the back of the card holds only a link (`https://www.commonlands.com/get-started`), and neither the card nor that page gives its dimensions. The measured size is used for now. If the card is 2.5 in (63.5 mm), both methods read about 0.22 mm small.

| Item | Value |
|------|-------|
| Card edges (absolute gantry XY) | X 188.97 to 252.23, Y 289.06 to 352.28 mm |
| Card centre / star centre | (220.60, 320.67) / (220.98, 319.86) mm |
| Image scale | 87.07 px/mm in X, 87.30 px/mm in Y (11.5 µm/px) |
| Camera rotation from gantry axes | 1.70° |
| Gantry X/Y axis skew | −0.20° (corner angles 89.83° to 90.20°, diagonals differ by 0.27 mm) |
| Homing repeat | Star found within 0.06 mm of its stored position after `G28 X Y` |

| Preview | What it shows |
|---------|---------------|
| [preview.png](preview.png) | 80 × 80 mm mosaic with the fitted card outline (red) |
| [seek/preview.png](seek/preview.png) | 80 × 60 mm mosaic with the edge-seek outline, beside the frames taken at the four computed corners |
| [mosaic-80x60/preview.png](mosaic-80x60/preview.png) | First mosaic; the card's top and bottom run off it |

Full-resolution tiles and frames stay on the gateway (see `bulk` in [manifest.json](manifest.json)). The stitched composites can be rebuilt from the tiles with `python -m fluorcam_camera stitch`.

## Conditions

| Item | Value |
|------|-------|
| Target | Commonlands "36 FocusCard" (printed Siemens star), face up on the build plate |
| Light | Ambient room light after sunset. Fixed exposure, because auto-exposure tops out. |
| Camera | Uranus-M PRO, RAW16, full frame 3856 × 2180; 15 s, gain 500, offset 120 |
| Motion | X/Y only, never Z. Acceleration capped at 500 mm/s² for every run. 5 s settle before each frame (the camera sits loosely in its mount). Each tile or step approached from −X/−Y by 0.5 mm to take up backlash. Motors released with `M84` after each run. Nozzle heater target 0 throughout. |
| Gantry config | `max_accel` 40000 during the first two runs; 1000 (`printer.cfg` change, Klipper restarted) for the 80 × 80 mosaic |

## Parts

| Part | Start (PST) | Homed | What it did | Commit (capture / stitch) |
|------|-------------|-------|-------------|---------------------------|
| [mosaic-80x60](mosaic-80x60/) | 18:16 | No | 3 × 3 tiles. All 20 overlaps matched after the stitch fix. Measured the image scale over long baselines. The card's top and bottom run off, so no card size. | `50a5a68` / `ca83dfd` |
| [seek](seek/) | 18:34 | Yes (`G28 X Y`) | Centred on the star, stepped out along ±X and ±Y until each card edge was in a frame, then visited the four computed corners. | `c898584` |
| [mosaic-80x80](mosaic-80x80/) | 18:58 | Yes (`G28 X Y`) | 3 × 5 tiles centred on the card centre. All 38 overlaps matched; all four edges fitted. | `1c94b85` / `5ba8273` |

## What we learned

- **The 2 mm centring calibration was about 5% short** (it said ~82 px/mm). Backlash distorted it. The long-baseline scale from the mosaics is 87.1 / 87.3 px/mm. Stitching now re-measures the scale from the images and re-matches the overlaps it first rejected.
- **Homing at 40000 mm/s² slipped X by 7 mm.** At 500 mm/s² it repeats within 0.06 mm. The gantry's `max_accel` is now 1000, and every camera command caps it at 500 for its run.
- **The build plate's bright speckles broke the first card fit.** The step that fills the gaps between the card's stripes joined the specks into one region. They are now removed first (`5ba8273`).
- **The edge fits are noisy (25–42 px rms per side)** because the black stripes reach the card edge and don't stand out against the dark plate. The four sides still agree within 0.04 mm.
- **The card's slight parallelogram matches the gantry's measured axis skew,** so it is most likely the gantry, not the card.

## Open items

- A nominal card size (calipers, or a Commonlands datasheet), then validate with `stitch --expect-mm`
- The two Y steps in the 80 × 60 mosaic differ by about 0.2 mm (unexplained)
- Repeat in steady light once the instrument has its own illumination
