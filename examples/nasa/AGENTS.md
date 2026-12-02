---
aim_version: 8.0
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

This public example workspace uses **AIM v8.0** with two packages declared above:
- [`aerospace`](../../packages/aerospace.aim) (Tier 1 domain package: `Mission`, `Directive`, `Telemetry`, `FlightProcedure`)
- [`software`](../../packages/software.aim) (Tier 2 official extension package, automatically including [`systems`](../../packages/systems.aim): `Software`, `View`, `Style`, `Service`, `Capability`, `kind: mapping`)

The tree is under `aim/nasa/`. Its root is `nasa` (`nature: organisation`); `README.md` beside this file explains each part. Treat the `.aim` files as behavioral authority and `README.md` as the guide.
