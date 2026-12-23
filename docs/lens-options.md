# Lens options with the filter wheel (23 December 2026)

**Planning estimates, not measurements.** Terms: [glossary.md](glossary.md). Lenses on hand: [parts-inventory.md](parts-inventory.md).

The current 75 mm lens is not viable: it focuses on the bed only near maximum Z, and a card on the well plate ran out of headroom ([22 December notes](https://github.com/E-Lab-SFSU/FluorCam/wiki/Meeting-Notes-2026-12-22)). The new [camera mount](../instrument/cad/camera-mount/README.md) holds the camera about 10 cm lower, so the gantry would have to sit 10 cm higher for the same focus. The mount and a shorter lens go together.

The filter wheel puts 21 mm between the camera and the lens. That makes a lens focus closer, with a narrower view. Values below are for the lens set to infinity, its furthest focus and widest view:

| Lens | Distance to sample | View | 96-well plate (wells about 6.5 mm) | 24-well plate (wells about 15.6 mm) | 0.5 mm egg |
|------|------|------|------|------|------|
| 25 mm (on hand) | 55 mm, too tight for lights | 13 × 8 mm | 1 well | Part of a well | About 150 pixels |
| 35 mm (on hand) | 93 mm | 19 × 11 mm | 2 wells | Part of a well | About 100 pixels |
| 50 mm (not on hand) | 170 mm | 27 × 15 mm | 2–3 wells | Almost a whole well | About 70 pixels |

Method: thin lens, magnification = 21 mm / focal length, distance = f × (1 + 1/magnification), sensor 11.2 × 6.3 mm with 2.9 µm pixels. Distance is from about the middle of the lens, so the gap to the plate is smaller. Any extra adapter thickness brings focus closer still.

## To decide

1. **Which plate first?** 96-well points to the 35 mm lens. 24-well points to the 50 mm, unless several images per well can be stitched.
2. Then, in order: light positions around that lens, a second version of the mount (filter wheel, lights and Pico), the Z limit switch position, and the circuit for one LED bank ([lighting-controller.md](lighting-controller.md)).

No lens other than the 75 mm has been brought into focus on this camera yet.
