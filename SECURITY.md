# Security Policy

## Supported versions

Only the latest release on `main` is supported. GreenCompute-PK is pre-1.0
(v0.1.x); please update before reporting an issue.

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use GitHub's
private vulnerability reporting on this repository
(Security tab -> Report a vulnerability), or contact the maintainer,
Ali Muhammad (SZABIST University), through GitHub:
https://github.com/alimuhammadhere

Include what you found, how to reproduce it, and the output of `gcpk info`.
We will acknowledge reports and fix confirmed issues in the open where possible.

## Scope notes

The library makes no network calls and collects no telemetry. It reads local
hardware counters (Linux RAPL sysfs, NVIDIA NVML when installed) and local
files you point it at (for example a load-shedding CSV). Reports about those
surfaces are in scope; the accuracy limits of the estimates themselves are
documented in METHODOLOGY.md and are not security issues.
