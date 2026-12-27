# Security and responsible use

Use only with communications you are authorized to receive and process.
The plugin does not offer key discovery, brute force or bypass of encrypted
communications. A missing encryption indication does not establish clear audio.

DSD-NEO telemetry is authenticated on loopback and uses local temporary token
files. Do not expose those endpoints or share process arguments or token files.
Use a private, access-controlled OpenWebRX deployment when receiving sensitive
data. The plugin does not replace the host's access controls.

GPS display for DMR and P25 uses an explicit local radio/frequency registry
managed via SSH. Keep that file outside the repository. Other GPS modes are
diagnostic only or unsupported. Do not attach real coordinates, radio IDs,
capture files, hostnames, service logs, private URLs, keys or credentials to
public issues. Provide synthetic examples and redacted diagnostics.

Report suspected security issues privately to the repository maintainer rather
than disclosing operational details publicly.
