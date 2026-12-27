# Changelog

## 1.0.0 — First stable release
- Promote the operator-approved 0.99.2 baseline following successful full clean bootstrap on Debian 13 / OpenWebRX+ 1.2.133 and existing-lab upgrade on 1.2.134.
- Update release metadata, browser asset cache version and bilingual documentation; retain the tested decoder runtime paths, source pins, audio, GPS, session isolation and diagnostic behavior.
- Detailed protocol-specific RF, four real concurrent sessions, rollback and long-duration soak remain formal validation items.

## 0.99.2 RC — Voice Channel Monitor
- Bounded channel announcement telemetry in the isolated AUTO DETECT runtime; no automatic retuning.
- P25 checked grants and IDEN-based frequency/slot resolution; DMR checked Tier III, Connect Plus and single-block Cap+ group status; clear TETRA allocations (not necessarily voice).
- Unknown mappings remain unresolved; age of an announcement does not prove channel occupancy.
- Full isolated runtime build and authenticated synthetic silence probes passed on the existing OpenWebRX+ 1.2.134 lab. Upgrade from v0.99.1, integrity/registry checks and service startup passed; operator accepted the result. Protocol-specific RF evidence, real concurrent sessions and clean Debian 13 installation remain pending.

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
