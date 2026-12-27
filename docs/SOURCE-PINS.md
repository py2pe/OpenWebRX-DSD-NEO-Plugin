# Source revisions

| Component | Version/ref | Commit |
|---|---|---|
| OpenWebRX+ | 1.2.133 | 9bfc9212f51c2f6088052a2f114c8e34da4dc908 |
| OpenWebRX+ | 1.2.134 | ec5b4d81294b662042ed003da5d9eb6e9da0952f |
| DSD-NEO | pinned | d2f02d879de8e135577a4864c8c90cdcbb75eb0c |
| mbelib-neo | upstream installer pin | 4fd42bd0fe379c4cbef8ab7b5a8b6a06c5e11385 |

CI fetches the exact OpenWebRX+ and DSD-NEO source commits. It compiles isolated
C harnesses and exercises source anchors, not full upstream binaries. Bootstrap
uses the upstream installer for dependencies and isolated local builds. Debian
apt packages are resolved by the machine's configured signed repositories;
this is a pinned source procedure, not a bit-for-bit reproducible build.
