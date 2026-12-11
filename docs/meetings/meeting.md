# Robocam Team Meeting & Setup Plan

**Location:** Science Building, Room 108  
**Time:** 1:00 PM  
**Attendees:**  

* Kevin Son Le  
* Nehemiah Nishi Setiawan  
* Brent Thorne  

---

## Primary Objective
Establish a reliable, remotely accessible instrument setup for the **Sovol SV08** 3D printer, stabilize its hardware/power state to prevent long-uptime crashes, and determine the optimal network architecture within the Chemistry department.

---

## Pre-Meeting Tool & Parts Kit (Brent)
**Already Packed:**

* Basic electronics toolset
* Ethernet cables & router
* USB Wi-Fi adapter
* Flat-black paint (for reducing optical glare/reflections on the camera feed)
* Hot glue gun & glue sticks
* Limit switch

**Recommended Additions for the SV08 & Pi Setup:**

* **Power & Stability:** High-amperage USB-C power supply (5V 3A/5A) for the Raspberry Pi (undervoltage often triggers crashes during long uptimes) and a surge-protected power strip or smart plug (for remote hard-power cycling if the printer freezes).
* **Mounting & Fasteners:** Zip ties, Velcro straps, electrical tape, and M3/M4 metric screw assortment (for mounting the camera, limit switch, or cable management on the SV08 frame).
* **Connectivity & Debugging:** MicroSD card reader + spare high-endurance MicroSD card (in case Klipper/OS logs are corrupted from prior crashes), short USB-A to USB-C/Micro-USB data cables, and a multimeter (if electrical work is cleared).

---

## Meeting Agenda

### 1. Site & Hardware Assessment (1:00 PM – 1:20 PM)
* **Physical & Electrical Check:** Inspect the Science Building 108 workspace, power outlets, and proximity to network drops. Determine if any minor electrical or wiring modifications (e.g., wiring the limit switch or camera power) are permissible and feasible during this session.
* **SV08 Crash Triage:** Review why the Sovol SV08 is crashing during extended idle/on periods. Check:
  * Mainboard/MCU cooling and fan operation.
  * Klipper/Moonraker log files (`klippy.log` / `moonraker.log`) for thermal shutdowns, timer-too-close errors, or memory leaks.
  * Power management settings (USB sleep/suspend states).

### 2. Remote Access & Network Architecture (1:20 PM – 1:50 PM)
* **Departmental Infrastructure Check:** Confirm with the team if the Chemistry department already has an existing server, VM, or standard protocol for remote lab equipment.
* **Architecture Decision (Choose Best Fit):**
  * **Option A: Raspberry Pi Connect (Cloud Relay)**  
    * *Pros:* Fast to deploy, bypasses campus firewall/NAT without needing port forwarding, works out-of-the-box as long as the Pi stays powered and online.
    * *Cons:* Relies on Raspberry Pi OS (Bookworm or newer) and external relay availability.
  * **Option B: Chemistry VM Gateway / Port-Forwarding (Astronomy Model)**  
    * *Pros:* Mirrors Brent's proven Astronomy department simulation gateway; keeps traffic internal behind the campus VPN; allows SSH tunneling and direct Mainsail/Fluidd web UI access.
    * *Cons:* Requires spinning up or configuring a Chemistry VM and coordinating static IP/MAC registration with campus IT.
* **Fail-Safe Planning:** Discuss adding a network-controlled smart outlet or watchdog script so a frozen SV08 mainboard doesn't take down the entire remote session.

### 3. Hands-On Assembly & Testing (1:50 PM – 2:30 PM)
* **Optics & Mounting:** Position the camera for an unobstructed view of the build plate. Apply flat-black paint or shielding if stray reflections interfere with monitoring.
* **Hardware Integration:** Mount and wire the limit switch (if applicable and cleared for electrical work) and secure all cabling cleanly away from the SV08's flying gantry.
* **End-to-End Connectivity Test:** Verify local network stability over Ethernet/Wi-Fi, test remote login/video stream over VPN or Pi Connect, and confirm command responsiveness.

---

## Outcomes

8 December 2026. Remote access is Option A, done. Raspberry Pi Connect reaches a Raspberry Pi 5 whose campus uplink is a USB Wi-Fi adapter. That Pi reaches the camera and the Sovol SV08 gantry. The printer’s confirmed default address is `192.168.50.1/24`. The full report is [meeting-status.md](meeting-status.md).

Still open: the replacement Z stop, the flat-face camera mount change, and the 24-hour burn-in.

---

## Action Items & Next Steps
* [ ] Confirm Chemistry IT/VM availability vs. committing to Raspberry Pi Connect.
* [ ] Document the IP address, hostname, and login credentials in a shared team reference.
* [ ] Run a 24-hour stability burn-in test (printer powered on, camera streaming) to verify the crash issue is resolved.

