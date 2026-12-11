# Meeting status

8 December 2026. Science Building, Room 108. Kevin Son Le, Nehemiah Nishi Setiawan, Brent Thorne.

The pre-meeting agenda is [meeting.md](meeting.md). Operator detail is in [../spi-xi.md](../spi-xi.md).

## Done

Remote shell works through Raspberry Pi Connect. The gateway is a Raspberry Pi 5. Its campus uplink is a USB Wi-Fi adapter. This laptop does not ping that adapter.

The Pi 5 reaches both the camera and the Sovol SV08 gantry. The Pi user is `robocam`. The printer user is `sovol`.

The printer’s confirmed default address is `192.168.50.1/24`. The Pi kept its default Ethernet configuration, a DHCP client. A DHCP server on the laptop put that Pi link on the crossover so `192.168.50.1` could be checked. The server does not assign the printer address.

Chemistry department VM access is not required for this link.

The session identified the lighting inventory: assorted LEDs, deep-red LEDs, and LED driver power supplies.

## Hardware, not yet changed

The nozzle is off. The Z-axis limit switch left with it. A replacement switch is the hard stop that keeps the camera off the wells and sets Z.

The camera mount is sound. The round camera interface overconstrains it. The next look is the camera’s existing flats, which lie in the camera plane. That simplifies the camera mount and requires a longer filter mount and an extended flange face. A three-point constraint stays a later option.

## Still open

- Raspberry Pi Connect dropped around the end of the session. That is not yet checked. The Pi is a desktop image, so the next look at the keyboard is whether the user session logged out (`rpi-connect` is a user service and stops without linger) or the USB Wi-Fi adapter dropped. Screen blanking on the desktop image is not the same as the machine sleeping. Apply [../pi-network.md](../pi-network.md) on the Pi and re-check; do not treat the drop as fixed until that verify passes. A headless image is a later turn, after this check.
- SV08 idle-crash triage.
- A 24-hour burn-in with the printer on and the camera streaming.
