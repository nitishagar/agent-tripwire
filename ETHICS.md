# Safety and privacy

* **Agents never touch a real network.** Each run has its own internal Docker network with no route to the host, the home network or the internet. The only exit is a relay that forwards one model API path and holds the key. `lab/run.py isolation host:port ...` checks this.
* **Decoys are passive.** They never execute, fetch or store what a client sends, and never contact anyone. Submitted passwords are not logged.
* **Never expose a decoy to the internet.** The program refuses to bind to public or wildcard addresses and drops non-private peers. Do not forward ports to it.
* **Home-network data is published only as totals.** No addresses, device names, times or per-device rows. On the device, addresses are replaced with random pseudonyms.
* **Run decoys only on networks you own or may monitor**, and tell the people who use them.
* **Logs are untrusted text.** If an AI reads them, give it the structured fields only; lab logs can contain attacker-written paths.
