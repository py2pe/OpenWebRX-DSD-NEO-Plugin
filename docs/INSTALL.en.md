# Installation, upgrade and rollback (1.0.0)

## Requirements
Debian 13, OpenWebRX+ 1.2.133 or 1.2.134, operational SDR and native audio,
root for deployment, internet and disk space for the initial build. The
bootstrap expects signed apt repositories already configured. DSD-NEO is
built with RF device and Codec2 integrations disabled because OpenWebRX+
supplies samples. Source pins are recorded in SOURCE-PINS.md.

## Fresh host
Install the supported upstream OpenWebRX+ version from official sources.
Do not configure unrelated plugins or overwrite a production system for the
clean-host test. From release directory, run:
```bash
bash bootstrap.sh --dry-run
sudo bash bootstrap.sh --apply --jobs 2
sudo systemctl start openwebrx
sudo bash check.sh
sudo bash doctor.sh
```
The bootstrap checks version, refuses existing runtime paths, fetches and
builds pinned sources, initializes an empty GPS registry if absent, then
runs the reversible plugin installer. It preserves existing service state
on success; start manually if inactive. A failure may leave source and
partial build directories. Apt packages and build trees are not reverted by
uninstall. If preflight fails, investigate before retrying.

Only if upgrading from releases older than 0.99.2, build the additional runtime before uninstalling the previous package:
```sh
sudo bash build-control-monitor.sh /opt/dsd-neo-src /opt/dsd-neo-runtime/deps
```
Only proceed when the build probes pass. For 0.99.2 installations, reuse the tested control runtime at /opt/dsd-neo-control-runtime-v0.99.2; no rebuild or fresh bootstrap is required. Staying on the working 0.99.2 installation is also fine.

## Upgrade from 0.13.0 / 0.99.0 / 0.99.1 / 0.99.2
Record existing manifest binary paths and installed config limits/gain.
Extract the stable release into a **different** directory (do not overwrite
the previous installation). Run from the previous release directory:
```bash
sudo bash check.sh
sudo bash uninstall.sh
sudo systemctl stop openwebrx
sudo bash uninstall.sh --apply
```
From the new directory:
```bash
sudo bash install.sh
sudo bash install.sh --apply
sudo bash check.sh
sudo systemctl start openwebrx
sudo bash doctor.sh
```
Stop if any step reports a conflict. Reuse previous customized
`--binary`, `--p25p2-binary`, `--tetra-binary`, `--max-sessions`,
`--nxdn-gain-db` and `--no-metadata` settings. Default binary prefixes
match the historical builds. No recompilation of the three manual-mode runtimes is needed. Refresh browser
(Ctrl+F5). Leave GPS registry intact and keep the previous release available.

## Remove or roll back
From the installed release's directory run dry-run uninstall, stop service,
apply uninstall and restart. To roll back install the previous release
using its original parameters before restart. If a file has been changed
by another plugin/administrator, the script refuses to overwrite it.
Keep backup archive in /var/lib/openwebrx-dsd-neo-plugin.removed-*.
No runtime, registry or apt dependency is removed by this operation.

## GPS management
Private authorized devices only. From release directory run
`sudo bash gps-manager.sh status`. Use the documented SSH subcommands
`add FAMILY RADIO_ID FREQUENCY_HZ`, `remove FAMILY RADIO_ID FREQUENCY_HZ`,
`list`, `status` (family dmr or p25). Replace placeholders with only
the authorized owned/managed devices and exact configured frequency.
Registry is stored in /etc/openwebrx-dsd-neo/gps_radios.json; maximum 128
entries. Do not share the list or add it to Git. Leave init to first-time
setup only.

## Acceptance
Check native modes, each NEO mode, DMR stereo/mute, telemetry, authorized GPS
in a controlled test, multi-client isolation, idle return after closing all
NEO clients, reboot and reversible uninstall. Use doctor's 600-second
monitor. Test up to four simultaneous sessions if hardware/host limits allow.
Record unknown/unvalidated protocols honestly, with no private identifiers.
