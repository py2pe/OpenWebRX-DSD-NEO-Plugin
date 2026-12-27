# v0.99.1 RC — AUTO DETECT Control Channel Monitor

Public release candidate derived from tag v0.99.0, not a stable or generally field-approved release. The pinned DSD-NEO commit is unchanged. It builds an additional
isolated control-monitor binary; the three manual-mode binaries are unchanged.

The existing silent detector presents current network identity & checked
control signaling from system/owrx_control schema 1. Tier III C_ALOHA plus
current-carrier attribution, P25 FDMA checked TSBK, P25 TDMA checked LCCH, and
TETRA TMO main-carrier SYSINFO are the implemented evidence paths. Generic
DMR control signaling does not imply a dedicated control or rest channel.
Capacity Plus, Connect Plus and XPT identity/announcements are optional and
are not confirmation of their dedicated channel. FACCH/SACCH counters alone
do not prove a TDMA control channel. The panel displays optional received
network information; no user IDs, GPS, keys or audio are exposed.

Two new checked messages after the initial baseline are required, with
seven-second evidence expiration. Snapshots are not frames. The current
probe remains active while control is confirmed, otherwise alternation
resumes. These timing values need RF calibration. Retuning and stopping
clear the probe. No trunk-following or new network service is introduced.

For a clean Debian 13 test with supported OpenWebRX+ already running:
```sh
bash bootstrap.sh --dry-run
sudo bash bootstrap.sh --apply --jobs 2
sudo bash check.sh
sudo bash doctor.sh
```
Run apply only after checking the dry run, on a disposable test server.
For existing lab installations, build-control-monitor.sh builds the extra
runtime while the old version remains installed. Follow the reversible
upgrade steps in INSTALL.en.md. Preserve original package, options, registry
and backup; never run bootstrap against an existing installation.

Offline tests were followed by a successful full isolated runtime build and authenticated silence probes on an existing lab host. The operator confirmed the upgrade from v0.13.0 on OpenWebRX+ 1.2.134 and a real P25 FDMA control channel with Protocol Lock. Other control protocols, clean-host bootstrap and four real users remain pending acceptance. P25 P2 at 72 kHz particularly requires RF tests. See the
Portuguese document for details.
