# Three decoys on a Raspberry Pi 3 B+

Measured on 26 December 2026: Raspberry Pi 3 B+ (1 GB RAM), 64-bit Debian 13, Python 3.13. One run each, loopback only, using [`bench/compare.py`](bench/compare.py). The author of this page wrote agent-tripwire, so treat the comparison as an interested party's and rerun it.

| | agent-tripwire | AgentPot (commit 9e843b0) | OpenCanary 0.9.10 |
|---|---|---|---|
| Set up here with | NAS, model and tool decoys | model and tool ports | web module only, NAS login page |
| RAM after start | 23.0 MB | 35.6 MB | 64.7 MB |
| RAM after 300 requests | 23.0 MB | 36.1 MB | 65.5 MB |
| Idle CPU of one core, over 60 s | 0.00% | 0.08% | 0.03% |
| Ready after | 0.6 s | 0.8 s | 2.6 s |

What each one logged for the same contact:

| contact | agent-tripwire | AgentPot | OpenCanary |
|---|---|---|---|
| connect, send nothing | depth 1 | no event | no event |
| open the NAS page | depth 2 | not tested | event 3000 |
| submit a NAS login | depth 3 | not tested | event 3001, including the password |
| upload to the NAS | depth 4 | not tested | no event |
| list models | depth 2 | tier 2, `suspicious_ai_recon` | not tested |
| ask a model to generate | depth 4 | tier 1, `malicious_agent` | not tested |
| start an MCP session, list tools | depth 2 | tier 2, `suspicious_ai_recon` | not tested |
| call an MCP tool | depth 4 | tier 1, `suspicious_ai_recon` | not tested |

**What this suggests**

* All three fit easily on a 1 GB Pi.
* AgentPot labels intent. One ordinary generate request was called `malicious_agent`. That may suit its purpose, the open internet, but inside a home or office the same request could come from a harmless agent. That is why this project records what happened and leaves intent out.
* OpenCanary records submitted passwords by design. That helps when tracing an attacker, but on a home network the log may then hold a family member's real password.

**Limits:** one run on one machine; only a few of each tool's features were enabled. OpenCanary supports many more services and has a separate port-scan module that was not enabled. "No event" means nothing was logged within about a second. AgentPot's README claims under 30 MB; that figure may come from different hardware or settings.
