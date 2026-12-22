# Instrument

Hardware and gateway software for the FluorCam instrument. Each subsystem has its own tree:

| Path | Role |
|------|------|
| [`gateway/`](gateway/) | Raspberry Pi 5 orchestrator (`robocam`) — health logging, session code |
| [`camera/`](camera/) | Player One Uranus-M PRO control (USB on the gateway); `grab-mean` smoke test, `auto-expose`, `focus-sweep` Z focus, `center-target` X/Y centring |
| [`gantry/`](gantry/) | Sovol SV08 / SPI-XI configs and macros (mirrored from the gantry host) |
| [`cad/`](cad/) | Mechanical models (mounts, optics, lighting fixtures) |
| [`lighting/`](lighting/) | Excitation lighting: KiCad schematic for the GFP LED channel (plan, not built) |

Operator scripts stay at repo-root [`scripts/`](../scripts/). Deep docs: [`docs/`](../docs/). Published campaign data: [`data/`](../data/).

Terms: [docs/glossary.md](../docs/glossary.md).
