# v0.99.2 RC — Voice Channel Monitor

Public release candidate derived from v0.99.1; the published tag is
unchanged. New isolated runtime /opt/dsd-neo-control-runtime-v0.99.2.
AUTO DETECT remains silent, diagnostic-only and does not retune or follow
calls. No subscriber identifiers, GPS, keys or call content are exported
by this new telemetry.

P25: selected CRC-checked FDMA TSBK and TDMA LCCH voice grants/updates.
The logical channel is recorded; frequency and slot are shown only when
one unambiguous, populated, site-confirmed IDEN table exists. Later IDEN
updates can resolve an earlier grant without refreshing its age. Other
vendor or multi-fragment messages are not exhaustively implemented.

DMR: checked BS Tier III/Capacity Max voice grants, Connect Plus LCN/slot,
and single-block complete Cap+ group-busy LSN status. Only Tier III
explicit/user-configured frequencies are exported; other mappings remain
unresolved. Multi-block Cap+ and XPT are pending.

TETRA: current-cell clear MAC allocations via the checked signaling path.
Carrier frequency and raw slot mask are shown, not an assertion of voice.
Encrypted or other-cell allocations and DMO are not exported.

A maximum of 24 records per decoder. Announcements are recent for 10 s
and retained up to 120 s while control is recognized. No claim of actual
channel occupancy or exhaustive site inventory. Context/epoch/tuning
changes reset rows. The existing control schema adds channels_schema=1
and channels, restricted to kind, channel, slot, slots, hz, seq; unknown
frequency is zero. An unchanged sequence cannot renew age.

Build the isolated runtime first using build-control-monitor.sh on the
existing lab. Do not run bootstrap on that server. Follow INSTALL.en.md
to upgrade and preserve existing parameters. Full isolated native compilation, authenticated silence probes and the
upgrade passed in the existing OpenWebRX+ 1.2.134 lab. The operator
accepted the result; protocol-specific RF evidence and real audio/GPS/
concurrency regressions remain pending. Offline C harnesses test extracted
logic and patch anchors. Clean Debian 13 installation with OpenWebRX+ 1.2.133 subsequently passed and the operator approved stable publication. The v1.0.0 plugin retains this tested runtime unchanged.
