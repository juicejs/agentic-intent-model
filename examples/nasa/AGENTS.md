---
aim_version: 8.1
aim_root: ./aim/
spec: https://intentmodel.org/specification.md
packages:
  aerospace: https://intentmodel.org/packages/aerospace.aim
  software: https://intentmodel.org/packages/software.aim
origins:
  Mission: Subject
  Directive: Knowledge
  Telemetry: Record
  FlightProcedure: Process
---

# Agents

This public example context uses **AIM v8.1** with two packages declared above:
- [`aerospace`](../../packages/aerospace.aim) (domain catalog package, domain names only: `Mission`, `Directive`, `Telemetry`, `FlightProcedure`)
- [`software`](../../packages/software.aim) (official package of extensions, automatically including [`systems`](../../packages/systems.aim): `Software`, `View`, `Style`, `Service`, `Capability`, `kind: mapping`)

The tree is under `aim/nasa/`. Its root is `nasa` (`nature: organisation`); `README.md` beside this file explains each part. Treat the `.aim` files as behavioral authority and `README.md` as the guide.
