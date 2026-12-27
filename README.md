# OpenWebRX-DSD-NEO-Plugin

First stable release, approved by the operator after clean installation on Debian 13 with OpenWebRX+ 1.2.133. See [Control Channel Monitor](docs/CONTROL-MONITOR.en.md) for documented limits.

[Voice Channel Monitor](docs/VOICE-MONITOR.en.md) — existing lab upgrade on 1.2.134 and clean bootstrap on 1.2.133 confirmed; detailed RF coverage remains pending.

**1.0.0 — First stable release** | [Português](README.pt-BR.md)

Independent digital-voice decoder integration for **OpenWebRX+ 1.2.133
and 1.2.134 on Debian 13 (trixie)**. It adds NEO modes alongside the native
decoders, using isolated DSD-NEO builds. It is receive-only, not a trunk
following or encryption bypass tool.

## Supported modes and field validation

| Mode | Audio / telemetry | Field status |
|---|---|---|
| DMR NEO | Stereo S1 left / S2 right, independent mute, TG, ID, CC, authorized GPS | Confirmed |
| P25 NEO P1 | Mono, NAC, TG, ID, authorized GPS support | Audio/panel confirmed, GPS RF coverage pending |
| P25 NEO P2 | Stereo slots, signalling and authorized GPS support | Detection confirmed; clear-voice/GPS RF pending |
| NXDN NEO 48 / 96 | Mono, RAN, TG/ID, +3 dB default, GPS diagnostics | 48 confirmed; 96 RF pending |
| YSF NEO | Mono, callsign/call panel | Confirmed |
| D-STAR NEO | Mono, callsign/call panel, D-PRS diagnostics | Confirmed |
| TETRA NEO | Selected mono call, four physical slot indicators, network and quality panels | Confirmed; not four independent audio streams |
| dPMR NEO | Mono, call panel | Panel confirmed; RF pending |
| AUTO DETECT | Silent fixed-channel diagnostic, control panel, manual mode selection | P25 FDMA control and Protocol Lock field-confirmed; remaining control protocols pending |

M17 remains available in the original OpenWebRX; no NEO M17 mode included.
GPS is not a universal location decoder. DMR/P25 positions require explicit
authorized radio/frequency provisioning; other supported GPS formats are
diagnostic only. No location history service or automatic third-party
tracking. See [Security](SECURITY.md).

## Fresh installation — Debian 13

Use a dedicated clean host. Install OpenWebRX+ **1.2.133 or 1.2.134** from the
[official project](https://github.com/luarvique/openwebrx) / [package
repository](https://luarvique.github.io/ppa/). Do not substitute a newer version;
the installer intentionally rejects other versions. Configure a working SDR
and verify the native receiver first.

Clone the stable tag or unpack the release:

```bash
git clone --branch v1.0.0 https://github.com/py2pe/OpenWebRX-DSD-NEO-Plugin.git
cd OpenWebRX-DSD-NEO-Plugin
bash bootstrap.sh --dry-run
sudo bash bootstrap.sh --apply --jobs 2
sudo systemctl start openwebrx
sudo bash doctor.sh
```

Bootstrap fetches pinned source, installs apt build dependencies and compiles
four isolated decoder variants under /opt. The stable plugin deliberately retains the tested control runtime prefix ending in v0.99.2. It refuses existing runtime paths.
It does not add apt repositories or signing keys. If a trusted OpenWebRX+
repository is configured and the exact package version is available,
`--owrx-package-version EXACT_APT_VERSION` can install the absent host
package. Do not use bootstrap for upgrades. If a build fails, partial build
directories remain for diagnosis; do not delete them blindly.

## Existing installation / upgrade / rollback

See [Installation guide](docs/INSTALL.en.md) or
[Guia em português](docs/INSTALL.pt-BR.md). Always run dry-run, stop the
service, apply, check and restart. Existing runtime proof hashes and GPS
registry are preserved. The uninstall operation restores plugin-modified
files and refuses conflicts; it leaves dependencies/runtimes and GPS data.

## Diagnostics

```bash
sudo bash check.sh
sudo bash doctor.sh --duration 600 --interval 10
sudo bash gps-manager.sh status
```

The doctor reports only manifest-matched decoder children, summed CPU as %
of one core and RSS (MiB). A changed child set yields CPU n/a. It does not
perform RF tests. Default session limit is four; host client/SDR limits apply.

## Testing and limitations

- Offline Python tests, extracted native-C harnesses, JavaScript fixtures,
  shell syntax and transactional installer tests: see [test runner](ci/run-tests.sh).
- CI source pins: [SOURCE-PINS](docs/SOURCE-PINS.md).
- Clean Debian 13 bootstrap and operator acceptance confirmed. Detailed RF coverage, four real RF sessions, rollback and long-duration RF soak still
  require formal validation. See GitHub Actions for the current remote CI result.
- Retuning within the same NEO mode may require switching FM → NEO to renew
  the session / prevent stale GPS attribution.
- Compatible versions are explicitly allowlisted; review upstream changes
  before updating OpenWebRX+. No support claim for other platforms.

## License and credits

GPL-3.0-or-later for original plugin code. [COPYING](COPYING),
[NOTICE](NOTICE.md), [CHANGELOG](CHANGELOG.md), [Security](SECURITY.md).
Historical engineering notes in docs/ describe earlier versions, not current
installation instructions. Upstream code is fetched separately, not bundled.
