# Luxeon Star LED parts (GFP excitation)

## Role on FluorCam

Blue LEDs and constant-current drivers on hand for the GFP **lighting** (excitation) path. Wiring and heat-sink plan: [../lighting-excitation.md](../lighting-excitation.md).

## Official documentation

| Resource | URL |
|----------|-----|
| SW-12-B4 product page | https://www.luxeonstar.com/sw-12-b4 |
| SW-12 module datasheet (PDF) | https://www.luxeonstar.com/wp-content/uploads/documentation/sw-12.pdf |
| LUXEON Rebel Color datasheet DS68 (PDF) | https://www.luxeonstar.com/wp-content/uploads/documentation/ds68.pdf |
| 3021-D-E-700 BuckPuck product page | https://www.luxeonstar.com/3021-d-e-700 |
| BuckPuck 3021/3023 datasheet (PDF) | https://www.luxeonstar.com/wp-content/uploads/documentation/buckpuck.pdf |

## On hand (December 2026)

| Part | Qty | What it is |
|------|-----|------------|
| Luxeon Star SW-12-B4 | 3 | One LUXEON Rebel LXML-PB01-0040 blue LED on a SABER2 25 mm square aluminium base, 24 AWG IDC leads. The packing slip lists a Fraen 9° optic (FLP-N4-RE-HRF) with each. |
| LEDdynamics LuxDrive 3021-D-E-700 BuckPuck | 7 | 700 mA constant-current buck LED driver, externally dimmable, 7-pin SIP (VIN+, VIN−, REF, CTL, LED+, LED−) |

## Key facts: SW-12-B4 (LXML-PB01-0040)

| Item | Value |
|------|-------|
| Dominant wavelength | 460–485 nm (sold as 470 nm); spectral width 20 nm at half peak |
| Forward voltage at 350 mA | 2.55 / 2.95 / 3.51 V (min / typ / max); higher at 700 mA |
| Current | 350 mA test current; 1000 mA max DC |
| Light output | 41 lm at 350 mA, 66 lm at 700 mA (vendor page) |
| Beam angle | 125° bare; 9° nominal with the Fraen optic |
| Thermal resistance | 10 °C/W junction to solder pad; 0.39 °C/W through the Pillar base |
| Temperature limits | Junction 150 °C; board below 120 °C for maximum life |
| Mounting | Thermal tape or thermal adhesive onto a finned heat sink. Mechanical fasteners not recommended. |

## Key facts: 3021-D-E-700 BuckPuck

| Item | Value |
|------|-------|
| Input | 7–32 V DC. Must exceed the LED string's maximum forward voltage by at least 2.5 V (350 mA units; more at 700 mA). |
| Output | 700 mA ±10%, 95% efficiency; short-circuit tolerant for 15 s, open-circuit protected |
| REF | 5 V ±5% output, up to 20 mA (with Vin ≥ 7 V) |
| CTL | **Inverted.** 0 V is full output; dimming starts at 1.65 V; output off at 4.2 V or more. 1.5 kΩ input impedance, 10 V max. |
| Pulsing | Up to 10 kHz, minimum pulse 50 µs, rise under 10 µs, fall under 350 µs |
| Grounding | Control signal ground must be common to **LED−**, not VIN− |
| Wiring | LEDs as close to the output as possible (6 in max for strobing). 220 µF / 50 V across VIN if the input leads exceed 18 in. |
| Heat | No heat sink needed; case −40 to +80 °C |
