import numpy as np

from fluorcam_camera.mean import frame_stats, save_preview_png


def test_mono_mean():
    frame = np.array([[0, 10], [20, 30]], dtype=np.uint8)
    stats = frame_stats(frame)
    assert stats.shape == (2, 2)
    assert stats.mean == 15.0
    assert stats.mean_rgb == (15.0, 15.0, 15.0)
    assert abs(stats.std - float(frame.astype(np.float64).std())) < 1e-9


def test_rgb_mean_channels():
    frame = np.zeros((2, 2, 3), dtype=np.uint8)
    frame[..., 0] = 10
    frame[..., 1] = 20
    frame[..., 2] = 30
    stats = frame_stats(frame)
    assert stats.mean_rgb == (10.0, 20.0, 30.0)
    assert abs(stats.mean - 20.0) < 1e-9


def test_save_preview(tmp_path):
    frame = np.linspace(0, 255, 16, dtype=np.uint8).reshape(4, 4)
    path = tmp_path / "preview.png"
    save_preview_png(frame, str(path))
    assert path.is_file()
    assert path.stat().st_size > 0
