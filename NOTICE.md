# Credits and third-party components

OpenWebRX-DSD-NEO-Plugin is an independent community integration. It is not
an official release or endorsement of any upstream project.

- [DSD-NEO (arancormonk and contributors)](https://github.com/arancormonk/dsd-neo):
  decoder engine, CLI and telemetry API. Pinned commit
  `d2f02d879de8e135577a4864c8c90cdcbb75eb0c`; upstream LICENSE contains GPLv3.
- [OpenWebRX+ (luarvique and contributors)](https://github.com/luarvique/openwebrx):
  host, DSP, web UI and native decoders. Upstream LICENSE.txt is AGPLv3.
  Tested source revisions: 1.2.133
  `9bfc9212f51c2f6088052a2f114c8e34da4dc908`, 1.2.134
  `ec5b4d81294b662042ed003da5d9eb6e9da0952f`.
- [mbelib-neo (arancormonk and contributors)](https://github.com/arancormonk/mbelib-neo):
  upstream bootstrap-pinned dependency
  `4fd42bd0fe379c4cbef8ab7b5a8b6a06c5e11385`; upstream LICENSE contains GPLv2.
  Component-specific licensing notices remain applicable.
- [OpenWebRX-Tetra-Plugin (mbbrzoza / SP8MB)](https://github.com/mbbrzoza/OpenWebRX-Tetra-Plugin):
  studied as an architectural reference for plugin integration. It is not bundled,
  nor is its installation required for this independent plugin.
- Thanks to the operator and contributors who tested the integration on RF.

Original plugin code is distributed under GPL-3.0-or-later; see LICENSE and
COPYING. Upstream projects retain their own copyrights, terms and notices.
Building locally applies small source transformations; no upstream binary or
complete upstream tree is bundled. Keep the original upstream notices in built
source trees. When redistributing a combined OpenWebRX installation or modified
DSD-NEO binaries, comply with their applicable GPL/AGPL source and notice
obligations (including AGPL network-source obligations where applicable).
The plugin license is not a grant of rights in third-party vocoders or signals.
See each component's actual license and file-level notices. No trademark rights
or permission to monitor third-party communications are implied.
