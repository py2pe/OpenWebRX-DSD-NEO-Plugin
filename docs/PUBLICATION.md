# Publication checklist — v0.99.1 RC

- Preserve v0.99.0 and existing Git history. Publish v0.99.1 as a candidate, not stable.
- Review sources, licenses and exclude operator-specific data, radio captures, credentials and GPS registry.
- Run the CI matrix on pinned 1.2.133 / 1.2.134 source trees and record results.
- Use the published commit/tag on a clean Debian 13 host; verify install, boot/reboot, native/NEO audio, metadata, GPS authorization, rollback and four real sessions.
- Existing lab acceptance: full isolated control runtime build and silence API probes, upgrade from v0.13.0 on OpenWebRX+ 1.2.134, P25 FDMA control display and Protocol Lock confirmed by the operator (27 Dec 2026).
- Remaining control protocols and actual clean-host installation are still pending.
- Publish v1.0.0 stable only after acceptance and maintainer approval.
