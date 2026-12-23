# Camera mount (mock-up)

**Mock-up: not printed or test-fitted.** Dimensions still to check are in [measurements.md](measurements.md). A right-angle "L" bracket in one part. The upright bolts to the gantry carriage. The foot sits just below the carriage plate, and the camera (Uranus-M PRO) stands on it, touching only with its flat front face, looking down through the hole. The camera face is 33 mm below the centre of the X rail.

| File | Role |
|------|------|
| `camera_mount.py` | CadQuery model. Needs Python 3.12 with `cadquery`. Edit the dimensions at the top; it checks the part, then writes the files below |
| `camera-mount.step` / `.stl` | The part |

## Dimensions

| Feature | Value | From |
|---------|-------|------|
| Carriage screws | 2 × M3×8, on the diagonal: X +25.7, Z +18 and X −25, Z −24.5 | Sovol drawing |
| Upright | 102 mm wide, one 14 mm thickness; flat back, like the first mount | Belts run level with the carriage plate (photos) |
| Belt clamps | 2 windows, 19.5 × 30.5 mm | Drawing and ruler photos |
| Webs | 1 triangle each side, 8 mm thick, 4 mm clear of the camera | Design choice |
| Camera screws | 6 × 3.0 mm holes on a 54 mm circle, for M2.5 screws, heads recessed from below | Camera manual, page 17 |
| Foot | Round front 88 mm across, 10 mm thick | Rear tilt plate, by ruler |
| Centre hole | 48 mm. The tilt plate's is about 41 mm and threaded M42; this one is wider so an adapter up to 48 mm can reach the camera's own thread | Design choice |

The tilt plate also has a second ring of holes, on a circle of about 62 mm. The camera drawing doesn't show it, so it isn't in this part.

## Lens

This mount needs a shorter lens than the current 75 mm, which would run out of Z height: [lens options](../../../docs/lens-options.md).

## Filter wheel

Not provided for yet. The wheel can't share the camera's six screws, because it covers their heads once fitted, so it needs its own fixing under the foot.

## Before printing

- Print a 2 mm slice of the upright and one of the foot, and check the holes, windows and belts.
- Check how deep the camera's M2.5 holes are. An M2.5×8 screw goes 4 mm into the camera. Don't let a screw bottom out.
- Measure the outside diameter of the lens adapter (must be under 48 mm).

## Print and fit

- PETG or ASA, 5 or more walls, printed lying on one side so the layers follow the "L" and the corner doesn't split. Needs supports.
- Bolt the mount to the carriage first, then fit the camera from above.
- With the motors off, move it by hand through the full X/Y travel, including the home corner, before any powered motion.
- The lens now hangs lower than the mount and will be the first thing to touch the bed. Z is never homed, so check the height by eye.

Sources: [Uranus-M PRO manual](https://player-one-astronomy.com/download/Product%20specification%20manual/Uranus-M%20Pro%20camera%20Munual.pdf), [Phoenix wheel drawing](https://player-one-astronomy.com/product/phoenix-wheel-8x1-25/), [Sovol SV08 drawings](https://github.com/Sovol3d/SV08).
