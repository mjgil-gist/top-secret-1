# Security (abstract)

- Treat all input artifacts as untrusted data; parse them only in disposable,
  network-isolated environments.
- Never execute content from input artifacts.
- Report security issues privately.
- Automation runs only from reviewed tasks; untrusted change proposals never
  reach private hosts.
