# Lunabotics Dashboard System

This repository contains the **two cooperating dashboards** used to operate the Lunabotics rover:

1. **Laptop Driver Station**
   - Browser-based UI
   - Relays commands and telemetry
   - Proxies rover video to the browser

2. **Rover Pi Dashboard**
   - Runs on the rover
   - Owns all hardware and sensors
   - Generates telemetry and video
   - Connects outward to the laptop

The dashboards are intentionally separated to keep **hardware logic on the rover**
and **UI logic on the laptop**.

---

## System Architecture
    Browser (UI)
        ⇅ WebSocket
    Laptop Server
        ⇅ WebSocket
    Rover Pi (services + telemetry)

- Browser sends control intent (teleop, buttons)
- Pi sends telemetry and video
- Laptop acts as a relay and video proxy only

## Repository Layout

dashboards/
├─ laptop-dashboard/
│ └─ README.md
├─ pi-dashboard/
│ └─ README.md
└─ README.md

Each dashboard has its own README with startup instructions and responsibilities.

