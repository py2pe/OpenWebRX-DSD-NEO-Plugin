# Changelog

## 0.99.1 — Control Channel Monitor (release candidate)
- Add isolated control monitor runtime, schema 1 checked evidence and network identity.
- Detect DMR Tier III TSCC, P25 FDMA TSBK, P25 TDMA LCCH and TETRA main carrier.
- Report generic validated DMR signaling without guessing a dedicated channel.
- Lock the active analysis stage while fresh control evidence persists.
- Retain original manual-mode audio/GPS and session constraints.
- Full isolated runtime build and authenticated silence probes passed on the existing lab host; upgrade from v0.13.0 on OpenWebRX+ 1.2.134 and P25 FDMA control/Protocol Lock confirmed by the operator. Clean-host installation and remaining RF tests pending.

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
