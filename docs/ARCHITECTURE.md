# Current architecture (0.99.1)

OpenWebRX+'s existing per-client DSP selects a fixed RF channel. Modes are
registered through installer transformations of modes.py, dsp.py and
feature.py; no native decoder is replaced.

- DMR, P25 P1, NXDN, YSF, D-STAR, dPMR: FM discriminator, DC block,
  sample limiting, signed 16-bit PCM at 48 kHz into child DSD-NEO process.
- P25 P2: 48 kHz complex float IQ through local loopback IQ TCP.
- TETRA: 72 kHz IQ through loopback; one selected mono audio path.
- AUTO DETECT: 72 kHz IQ, alternating bounded probes, silent output and
  confidence metadata and schema 1 validated control signaling; remains in the stage while control evidence is fresh. Does not switch modes or tune automatically.
- Output: 8 kHz PCM mono or stereo (DMR and P25 P2), using existing
  OpenWebRX client audio pipeline. DMR slots route to separate sides.
- Telemetry: per-process authenticated local TCP JSON API; normalized
  events to the native MetaProvider/WebSocket mechanism and separate
  frontend panels. No external network service is introduced by plugin.
- Lifetime: global bounded semaphore (default four), per-session workers,
  termination/reaping and bounded joins, token cleanup. Doctor reads only
  manifest-matched direct child processes.
- GPS: per-session freshness and identity/frequency validation; explicit
  DMR/P25 registry maintained locally by SSH. Diagnostic-only other modes.
- Install transaction: validate supported version, CLI, proof hashes and
  patch anchors; stage backups and manifest, verify installed hashes,
  restore on failure and refuse conflicting admin modifications.
- Source builds: four independent prefixes for strict stereo, P25 P2,
  TETRA telemetry and AUTO DETECT control monitoring, plus base upstream/dependency prefix. See SOURCE-PINS.

Earlier ARQUITETURA.md and V0.* documents are historical design records;
the current code and installation guide supersede them.
