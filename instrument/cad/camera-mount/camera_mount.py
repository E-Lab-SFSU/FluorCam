"""Camera mount for the gantry: a right-angle "L" bracket.

MOCK-UP: not printed or test-fitted. Dimensions still to verify: measurements.md.

    python camera_mount.py            # check, then write STEP and STL files here
    python camera_mount.py --check    # check only

Needs CadQuery. Units are mm. Axes match the gantry: +X right, +Y towards the back,
+Z up. The origin is on the front face of the carriage plate, at the centre of the
four rail-block screws. The upright bolts to the carriage. The foot is just below the
carriage plate; the camera's flat face rests on top of it, looking down through the hole.
"""

import argparse
import math
from pathlib import Path

import cadquery as cq

# --- Carriage: Sovol drawing JXHSV08-06001-b. The lower left Z value is derived.
CARRIAGE_HOLES = [(25.7, 18.0), (-25.0, -24.5)]    # the diagonal pair; M3, tapped, 2 mm sheet
CLAMP_X = (15.5, 33.0)     # ESTIMATE from ruler photos: belt clamps and their screws
CLAMP_Z = 14.0             # half height: M3 heads 11 mm from centre, from the same drawing
CLAMP_DEPTH = 15.0         # ESTIMATE, including belt tails
BELT_Z = 13.5              # belts run level with the carriage plate, behind its front face (photos)

# --- Camera face: Uranus-M PRO manual page 17, and the rear tilt plate (ruler photo)
BOLT_R = 27.0              # 6 holes, 60 degrees apart, one on the +X axis
BOLT_HOLE = 3.0            # hole in the foot; the drawing gives an M2.5 thread in the camera
PLATE_R = 44.0             # ESTIMATE: tilt plate is 88 mm across
CAM_R = 39.0
CAM_LEN = 85.0             # ESTIMATE, scaled from the drawing
CAM_G = 420.0

# --- Filter wheel: Player One drawing. Offsets are scaled from it.
WHEEL_R, WHEEL_T, WHEEL_G = 84.0, 21.0, 543.0
WHEEL_AXIS, WHEEL_TIP = 51.0, 146.0
LENS_R, LENS_LEN, LENS_G = 30.0, 75.0, 200.0       # ESTIMATE

# --- Design choices
CARRIAGE_BOTTOM = -31.0    # lowest edge of the carriage plate (derived from the drawing)
FACE_Z = CARRIAGE_BOTTOM - 2.0     # top of the foot, where the camera face rests
CARRIAGE_T = 14.0          # upright thickness
CAMERA_T = 10.0            # foot thickness
AXIS = CARRIAGE_T + CAM_R + 3.0
BORE_R = 24.0              # clears an M42 adapter or extender up to 48 mm across
WEB = 8.0                  # triangular web on each side
HALF_W = CAM_R + 4.0 + WEB
TOP = 27.0
FILLET = 2.5               # inside corner; must stay smaller than the 3 mm camera gap
WINDOW_GAP = 1.0
WINDOW_Z = (-16.0, 14.5)   # tight at the top, to leave a wall under the upper screw
PLASTIC_G_MM3 = 1.27e-3 * 0.6      # PETG at roughly 60% fill


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl(r, z0, z1, x=0.0, y=-AXIS):
    return cq.Workplane("XY").circle(r).extrude(z1 - z0).translate((x, y, z0))


def ycyl(r, x, z, y0, y1):
    return cq.Workplane("XZ").center(x, z).circle(r).extrude(-(y1 - y0)).translate((0, y0, 0))


def circle_points(r, n, start_deg=0.0):
    for i in range(n):
        a = math.radians(start_deg + 360.0 * i / n)
        yield r * math.cos(a), -AXIS + r * math.sin(a)


def mount():
    under = FACE_Z - CAMERA_T
    m = box(-HALF_W, HALF_W, -CARRIAGE_T, 0, under, TOP)
    m = m.union(cyl(PLATE_R, under, FACE_Z))
    # The foot narrows from the webs to the round front along lines tangent to it.
    a = math.acos(PLATE_R / HALF_W)
    tx, ty = PLATE_R * math.cos(a), -AXIS - PLATE_R * math.sin(a)
    m = m.union(cq.Workplane("XY").polyline([(-HALF_W, -CARRIAGE_T), (-HALF_W, -AXIS), (-tx, ty), (tx, ty),
                                             (HALF_W, -AXIS), (HALF_W, -CARRIAGE_T)]).close()
                .extrude(CAMERA_T).translate((0, 0, under)))
    corner = box(-HALF_W, HALF_W, -CARRIAGE_T - FILLET, -CARRIAGE_T, FACE_Z, FACE_Z + FILLET)
    m = m.union(corner.cut(cq.Workplane("YZ").center(-CARRIAGE_T - FILLET, FACE_Z + FILLET)
                           .circle(FILLET).extrude(2 * HALF_W + 2).translate((-HALF_W - 1, 0, 0))))
    for s in (-1, 1):
        x0, x1 = sorted((s * (CLAMP_X[0] - WINDOW_GAP), s * (CLAMP_X[1] + WINDOW_GAP)))
        m = m.cut(box(x0, x1, -CARRIAGE_T - 1, 1, *WINDOW_Z))                 # window
        web = (cq.Workplane("YZ").polyline([(-CARRIAGE_T, FACE_Z), (-AXIS, FACE_Z), (-CARRIAGE_T, TOP)])
               .close().extrude(WEB))
        m = m.union(web.translate((HALF_W - WEB if s > 0 else -HALF_W, 0, 0)))
    m = m.cut(cyl(BORE_R, under - 1, FACE_Z + 1))
    for x, y in circle_points(BOLT_R, 6):
        m = m.cut(cyl(BOLT_HOLE / 2, under - 1, FACE_Z + 1, x, y))
        m = m.cut(cyl(2.6, under - 1, FACE_Z - 4.0, x, y))                    # screw head
    for x, z in CARRIAGE_HOLES:
        m = m.cut(ycyl(1.7, x, z, -CARRIAGE_T - 1, 1))
        m = m.cut(ycyl(3.4, x, z, -CARRIAGE_T - 1, -6.0))                     # M3 x 8
    return m


# --- Stand-ins for the bought parts, for clearance checks only

def camera():
    return cyl(CAM_R, FACE_Z, FACE_Z + CAM_LEN)


def carriage():
    c = box(-31, 31, 0, 2, CARRIAGE_BOTTOM, 21.5)
    for s in (-1, 1):
        x0, x1 = sorted((s * CLAMP_X[0], s * CLAMP_X[1]))
        c = c.union(box(x0, x1, -CLAMP_DEPTH, 0, -CLAMP_Z, CLAMP_Z))
        x0, x1 = sorted((s * CLAMP_X[1], s * 120))
        c = c.union(box(x0, x1, 0, 2, -BELT_Z, BELT_Z))
    return c


def wheel(bulk_deg, gap=0.0):
    """Filter wheel under the camera plate. ``bulk_deg`` -90 points it to the front."""
    d = cq.Workplane("XY").center(WHEEL_AXIS, 0).circle(WHEEL_R).extrude(WHEEL_T)
    t, h = WHEEL_AXIS + WHEEL_R * 0.5, WHEEL_R * math.sqrt(0.75)
    d = d.union(cq.Workplane("XY").polyline([(t, -h), (WHEEL_TIP, 0), (t, h)]).close().extrude(WHEEL_T))
    d = d.rotate((0, 0, 0), (0, 0, 1), bulk_deg)
    return d.translate((0, -AXIS, FACE_Z - CAMERA_T - gap - WHEEL_T))


def overlap(a, b):
    v = a.intersect(b).vals()
    return sum(s.Volume() for s in v) if v else 0.0


def balance(m, bulk_deg=None):
    """Centre of mass (x, y, z) and total grams, with or without the wheel."""
    c = m.val().Center()
    drop = CAMERA_T + (WHEEL_T if bulk_deg is not None else 0.0)
    items = [(m.val().Volume() * PLASTIC_G_MM3, (c.x, c.y, c.z)),
             (CAM_G, (0, -AXIS, FACE_Z + CAM_LEN / 2)),
             (LENS_G, (0, -AXIS, FACE_Z - drop - LENS_LEN / 2))]
    if bulk_deg is not None:
        c = wheel(bulk_deg).val().Center()
        items.append((WHEEL_G, (c.x, c.y, c.z)))
    total = sum(g for g, _ in items)
    return [sum(g * p[i] for g, p in items) / total for i in range(3)], total


def check(m):
    problems = []
    if len(m.solids().vals()) != 1 or not m.val().isValid():
        problems.append("mount is not one valid solid")
    for x, z in CARRIAGE_HOLES:            # a full ring of plastic must sit under each screw head
        ring = ycyl(3.2, x, z, -6.0, 0).cut(ycyl(1.7, x, z, -7.0, 1))
        if ring.val().Volume() - overlap(m, ring) > 0.5:
            problems.append(f"screw hole at {x}, {z} breaks out of the plate")
    others = [("camera", camera()), ("carriage and belts", carriage())]
    others += [(f"wheel at {a}", wheel(a)) for a in (-90, -30, -150)]
    for name, o in others:
        if overlap(m, o) > 0.01:
            problems.append(f"mount overlaps {name}")
    if overlap(camera(), carriage()) > 0.01:
        problems.append("camera overlaps the belt clamps")
    for label, a in (("no wheel", None), ("wheel to front", -90), ("wheel front-right", -30)):
        c, g = balance(m, a)
        reach = ""
        if a is not None:
            bb = wheel(a).val().BoundingBox()
            reach = f"; wheel X {bb.xmin:+.0f} to {bb.xmax:+.0f}, Y {bb.ymin:+.0f} to {bb.ymax:+.0f}"
        print(f"{label}: centre of mass {c[0]:+.0f}, {c[1]:+.0f}, {c[2]:+.0f}; {g:.0f} g{reach}")
    bb = m.val().BoundingBox()
    print(f"mount: {bb.xlen:.0f} x {bb.ylen:.0f} x {bb.zlen:.0f} mm, "
          f"about {m.val().Volume() * PLASTIC_G_MM3:.0f} g")
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="check only; write no files")
    args = ap.parse_args()
    m = mount()
    problems = check(m)
    for p in problems:
        print("PROBLEM:", p)
    if problems:
        return 1
    print("no overlaps")
    if not args.check:
        here = Path(__file__).resolve().parent
        cq.exporters.export(m, str(here / "camera-mount.step"))
        cq.exporters.export(m, str(here / "camera-mount.stl"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
