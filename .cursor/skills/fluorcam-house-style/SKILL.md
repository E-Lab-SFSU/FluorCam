---
name: fluorcam-house-style
description: >-
  FluorCam writing and commit house style: glossary terminology, concise
  operator docs, no secrets, no AI co-author trailers. Use when editing
  README or docs, naming gateway/gantry/camera/SPI-XI, drafting commits, or
  aligning prose with project conventions.
---

# FluorCam house style

## Instructions

1. Use glossary terms from [docs/glossary.md](../../../docs/glossary.md):
   - **Gateway** = Pi 5 (`robocam`)
   - **Gantry** = Sovol SV08 as motion stage
   - **SPI-XI** = gantry host name / OS image (`sovol`)
   - **Camera** = Player One Uranus-M PRO on USB to the gateway
   - **Link** = direct Ethernet gateway ↔ gantry
2. Prefer **gantry** over **printer** in new prose. Keep Klipper literals (`printer.cfg`, `/home/sovol/printer_data/`) unchanged.
3. Write concise operator docs: short paragraphs, tables for facts, mermaid for topology. Do not invent hardware, timelines, or stack choices.
4. Never store passwords, keys, tokens, or personal jump-host details in the repo.
5. Do not add `Co-authored-by: Cursor`, `Made-with: Cursor`, or other AI/tool branding to commit messages or PR bodies.
6. Collaboration status (bringup backlog, meeting minutes, roles) belongs on the wiki, not duplicated in `docs/`.

## Examples

- Bad: “SSH to the printer from the laptop.”  
  Good: “From the gateway, SSH to the gantry at `192.168.50.1`.”
- Bad: commit trailer `Co-authored-by: Cursor <cursoragent@cursor.com>`  
  Good: human-authored message only, focused on why.
