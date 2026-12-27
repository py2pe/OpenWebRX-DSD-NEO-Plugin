# Publication checklist — 0.99.0 release candidate

1. Create an empty repository named OpenWebRX-DSD-NEO-Plugin under the
   maintainer's chosen GitHub account. Public visibility only when approved.
2. Review source package, license notices, and verify that no operator
   files, credentials, identifiers, private network addresses or recordings
   are included. Release contains source, tests and docs, not runtime binaries.
3. From unpacked release directory, initialize Git (if not already created),
   add the source files including .github/, commit, and push to the new
   repository using the maintainer's normal GitHub authentication. Do not
   place any authentication token in a command, file or Git remote.
4. Confirm both matrix jobs in GitHub Actions pass. Fix failures before
   tagging. Tag `v0.99.0` and mark the GitHub Release as a **pre-release**.
   Include the archive and SHA-256 if uploading an asset.
5. Run clean installation, boot/reboot, RF tests and rollback from the
   published source/tag on a separate Debian 13 host. Record only aggregate,
   non-sensitive evidence. Confirm open-voice audio per available mode.
6. After acceptance, update manifest/version/docs and publish v1.0.0.
   Do not tag a stable version based solely on synthetic tests.

The archive is the first consolidated source candidate, not a reconstruction
of individual Git commits. Historical releases are documented in CHANGELOG
and docs; actual publication date and remote CI outcome must be recorded
when they occur.
