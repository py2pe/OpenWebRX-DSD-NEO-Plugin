# Changelog

## 0.99.0 — Release candidate
- Freeze v0.13 runtime behavior, mode names, panels and GPS policy.
- Add bilingual install and operating documentation, credits and source pins.
- Add GitHub Actions workflow and strict local regression runner.
- Remove operator-specific host references from historical documents.
- Keep reversible installer and fresh-host bootstrap.
- DMR/P25 P1/TETRA RF operation and teardown reported working in v0.13.
  Four concurrent real sessions, long-run RF soak and fresh Debian 13 install
  remain acceptance gates. The CI workflow has not yet run on GitHub.

## Earlier milestones
- 0.13.0 — Session cleanup, doctor, bootstrap and synthetic concurrency test.
- 0.12.0 — GPS protocol and freshness validation, diagnostics and registry.
- 0.11.0 — AUTO DETECT auxiliary mode.
- 0.10.0 — dPMR.
- 0.9.0–0.9.3 — TETRA and four physical timeslots, network announces.
- 0.8.0 — D-STAR.
- 0.7.0 — YSF.
- 0.6.0–0.6.1 — NXDN48/96 and 3 dB default gain.
- 0.5.0–0.5.3 — P25 Phase 1/2, GPS and SSH provisioning.
- 0.4.0 — DMR slot controls and strict L/R stereo.
- 0.1.0–0.3.2 — DMR, reversible installation, telemetry and position diagnostics.

Historical design and validation notes under docs/ document the development
sequence; they are not current installation instructions.
