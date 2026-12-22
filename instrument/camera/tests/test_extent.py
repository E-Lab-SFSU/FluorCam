import numpy as np
import pytest

from fluorcam_camera.extent import (DIRECTIONS, bright_threshold, corners_from_edges, edge_offset_px,
                                    field_along_mm, in_reach, seek_edge)
from test_mosaic import CARD_ANGLE, CARD_CENTRE, CARD_MM, FRAME_HW, J_TRUE, render


def true_edge(direction):
    """Where the synthetic card ends along a line from the start (0, 0), in mm."""
    u = np.array(DIRECTIONS[direction])
    c, s = np.cos(CARD_ANGLE), np.sin(CARD_ANGLE)
    lo, hi = 0.0, 100.0
    for _ in range(60):
        m = (lo + hi) / 2
        q = m * u - CARD_CENTRE
        a, b = c * q[0] + s * q[1], -s * q[0] + c * q[1]
        inside = abs(a) <= CARD_MM[0] / 2 and abs(b) <= CARD_MM[1] / 2
        lo, hi = (m, hi) if inside else (lo, m)
    return lo


class FakeStage:
    def __init__(self):
        self.pos = (0.0, 0.0)
        self.moves = []

    def move(self, dx, dy):
        self.moves.append((dx, dy))
        self.pos = (dx, dy)

    def grab(self, _tag):
        return render(self.pos)


@pytest.mark.parametrize("direction", ["+X", "-X", "+Y", "-Y"])
def test_seek_finds_each_edge(direction):
    st = FakeStage()
    thr = bright_threshold(render((0.0, 0.0)))
    step = 0.4 * field_along_mm(J_TRUE, FRAME_HW, DIRECTIONS[direction])
    r = seek_edge(direction, st.move, st.grab, J_TRUE, thr, step, limit_mm=80.0)
    assert r.status == "edge"
    assert r.distance_mm == pytest.approx(true_edge(direction), abs=0.3)


def test_limit_before_edge_is_beyond_reach():
    st = FakeStage()
    thr = bright_threshold(render((0.0, 0.0)))
    r = seek_edge("+X", st.move, st.grab, J_TRUE, thr, step_mm=8.0, limit_mm=12.0)
    assert r.status == "beyond_reach" and r.distance_mm is None
    assert max(abs(m[0]) for m in st.moves) <= 12.0            # never past the limit


def test_every_move_approaches_from_minus_side():
    st = FakeStage()
    thr = bright_threshold(render((0.0, 0.0)))
    seek_edge("-Y", st.move, st.grab, J_TRUE, thr, step_mm=10.0, limit_mm=80.0, backlash_mm=0.5)
    for pre, at in zip(st.moves[0::2], st.moves[1::2]):
        assert pre == (at[0] - 0.5, at[1] - 0.5)


def test_frame_statuses():
    thr = bright_threshold(render((0.0, 0.0)))
    assert edge_offset_px(render((0.0, 0.0)), J_TRUE, DIRECTIONS["+X"], thr)[0] == "card"
    assert edge_offset_px(render((90.0, 0.0)), J_TRUE, DIRECTIONS["+X"], thr)[0] == "background"
    status, t = edge_offset_px(render((true_edge("+X"), 0.0)), J_TRUE, DIRECTIONS["+X"], thr)
    assert status == "edge" and abs(t) < 4                       # edge through the frame centre


def test_corners_and_reach():
    st = FakeStage()
    thr = bright_threshold(render((0.0, 0.0)))
    edges = {k: seek_edge(k, st.move, st.grab, J_TRUE, thr,
                          0.4 * field_along_mm(J_TRUE, FRAME_HW, DIRECTIONS[k]), 80.0) for k in DIRECTIONS}
    corners = corners_from_edges(edges)
    assert corners["+X+Y"] == pytest.approx((true_edge("+X"), true_edge("+Y")), abs=0.3)
    limits = {"+X": 50.0, "-X": 50.0, "+Y": 20.0, "-Y": 50.0}
    assert not in_reach(corners["+X+Y"], limits) and in_reach(corners["+X-Y"], limits)
