# Camera mount: measurements to verify

The mock-up uses maker's drawings and ruler photos from 22 December 2026. No caliper was available. Fill in **Measured** (mm), the date and your initials, then update the matching name in `camera_mount.py` and run it again.

Priority: **A** = check before printing the full part, **B** = check before the final version.

## Carriage

| Pri | What to measure | Model value | Source | Name in model | Measured | Date, initials |
|---|---|---|---|---|---|---|
| A | Upper right screw hole to lower left, across | 50.7 | Sovol drawing | `CARRIAGE_HOLES` | | |
| A | Upper right screw hole to lower left, up and down | 42.5 | Worked out from the drawing | `CARRIAGE_HOLES` | | |
| A | Carriage screw size | M3 | Sovol drawing | – | 3 mm (team) | 22 Dec 2026 |
| A | Belt clamps, inner edge to inner edge | 31 | Ruler photo | `CLAMP_X` | | |
| A | Belt clamps, outer edge to outer edge | 66 | Ruler photo | `CLAMP_X` | | |
| A | Belt clamp height, including screw heads | 28 | Sovol drawing | `CLAMP_Z` | | |
| A | How far the clamps and belt ends stick out in front of the carriage plate | 15 | Ruler photo | `CLAMP_DEPTH` | | |
| A | Belts: how far in front of the carriage plate they run | 0 (level or behind) | Photos | `BELT_Z` | | |
| B | Lowest edge of the carriage plate, below the centre of the four rail screws | 31 | Worked out from the drawing | `CARRIAGE_BOTTOM` | | |

## Camera and lens adapter

| Pri | What to measure | Model value | Source | Name in model | Measured | Date, initials |
|---|---|---|---|---|---|---|
| A | Camera bolt hole size | M2.5 (3.0 clearance hole in the foot) | Camera manual | `BOLT_HOLE` | 2.5 mm (team) | 22 Dec 2026 |
| A | Depth of the threaded holes in the camera | More than 4 | Not known | – | | |
| A | Bolt circle, centre to centre of opposite holes | 54 | Camera manual | `BOLT_R` (half) | | |
| A | Largest camera diameter (red ring) | 78 | Camera manual | `CAM_R` (half) | | |
| A | Lens adapter outside diameter | Under 48 | Not known | `BORE_R` (half) | | |
| B | Camera length, without cables | 85 | Scaled from the drawing | `CAM_LEN` | | |
| B | Black ring outside diameter | 88 | Ruler photo | `PLATE_R` (half) | | |
| B | Black ring centre hole | 41 | Ruler photo | – | | |
| B | Black ring outer hole circle | 62 | Ruler photo | – | | |
| B | 75 mm lens with adapter: length and largest diameter | 75 and 60 | Guess | `LENS_LEN`, `LENS_R` | | |

## Weights (g)

| Pri | Part | Model value | Source | Name in model | Measured | Date, initials |
|---|---|---|---|---|---|---|
| B | Camera | 420 | Camera manual | `CAM_G` | | |
| B | 75 mm lens with adapter | 200 | Guess | `LENS_G` | | |
| B | Filter wheel | 543 | Maker's page | `WHEEL_G` | | |

## Fit checks on the gantry (motors off, moved by hand)

| Check | Result | Date, initials |
|---|---|---|
| Back plate sits flat, with both screws in | | |
| Belts and clamps don't rub at either end of X | | |
| Camera clears the clamps and webs, and its vents aren't blocked | | |
| Full X/Y travel is clear, including the back right home corner | | |
| Front frame bar is clear with Z near the top | | |
| Lens height above the bed at the lowest safe Z | | |
