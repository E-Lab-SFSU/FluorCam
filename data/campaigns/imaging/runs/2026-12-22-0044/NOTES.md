# Focus-score noise test: dimming series at fixed focus, 21 December 2026

A dimming series of the Siemens star with the camera held still, captured at 16:44–16:45 PST (00:44 UTC on 22 December) between sweeps c and d of the focus run [2026-12-22-0049](../2026-12-22-0049/). Shorter exposures stand in for fading light. The series tested whether the focus score stays flat as light falls, and it is the evidence for the corrected score that sweep d used.

## Result

The **old score rose 51–73% as the light fell about 7×** (8.3× in exposure), with nothing out of focus. In a sweep that reads as "sharper", which is why fading light biased sweeps b and c. The **corrected score rose 1–3% down to 1 s and 6–7% at 0.6 s**, and it still drops clearly with blur.

| Exposure | Mean (RAW8) | Old score, RAW8 / RAW16 | Corrected score, RAW8 / RAW16 |
|----------|-------------|-------------------------|-------------------------------|
| 5 s | 47.3 | 1.000 / 1.000 | 1.000 / 1.000 |
| 3 s | 29.0 | 1.076 / 1.072 | 1.000 / 1.010 |
| 1.8 s | 17.6 | 1.221 / 1.178 | 1.008 / 1.014 |
| 1 s | 10.3 | 1.437 / 1.334 | 1.030 / 1.032 |
| 0.6 s | 6.7 | 1.725 / 1.506 | 1.063 / 1.068 |

Scores are relative to the 5 s frame. Blur applied to the 5 s frame (Gaussian, sigma in px) shows that both still respond to focus:

| Blur | Old score | Corrected score |
|------|-----------|-----------------|
| 1 px | 0.79 | 0.96 |
| 2 px | 0.63 | 0.87 |
| 3 px | 0.51 | 0.77 |

The same results hold in RAW8 and RAW16 (blur rows agree within 0.005). Full numbers are in [results.csv](results.csv).

| Score | Binning | Normalized by | In `focus.py` |
|-------|---------|---------------|---------------|
| Old | 2 × 2 | mean² | `e5119d4` (sweeps a–c) |
| Corrected | 4 × 4 | contrast² (98th − 2nd percentile) | from `e946239` (sweep d onward) |

Both use the gradient energy of a centred 1400 × 1400 crop. The coarser binning cuts noise variance 16×, so noise adds little to the gradient energy as light falls. Contrast scales with the light and cancels the black-level offset, which mean² does not.

| Preview | What it shows |
|---------|---------------|
| [preview.png](preview.png) | The ten crops, each row stretched to its 5 s frame |

The crops themselves (`.npy`, 1600 × 1600) stay on the gateway (see `bulk` in [manifest.json](manifest.json)).

## Conditions

| Item | Value |
|------|-------|
| Target | Siemens star on the calibration card, near best focus (sweep c had just finished; sweep d started at +124.0 mm) |
| Light | Ambient room light, 10 minutes before sunset. The series took 22 s, so drift during it is small. |
| Camera | Uranus-M PRO, gain 389, offset 6. RAW8 at 5, 3, 1.8, 1, 0.6 s, then RAW16 at the same exposures. Centre crop 1600 × 1600 saved as `.npy`. |
| Gantry | Not moved during the series |
| Software | [capture.py](capture.py) on the gateway; [analyze.py](analyze.py) (numpy only) wrote `results.csv` |

To reproduce `results.csv` from the crops: `python analyze.py <dir with the .npy files> results.csv`.

## What we learned

- **Normalizing by mean² does not cancel fading light.** Noise adds gradient energy that does not scale with the image, and the black-level offset keeps the mean from scaling either.
- **Subtracting a noise estimate did not work** (tried offline, not kept). In RAW8 the dimmest frames clip and quantize, and the estimate also removed real edge detail, so 1 px of blur barely changed the score.
- **RAW16 does not fix the old score.** It drifts the same way, so the cause is the score, not 8-bit quantization.
