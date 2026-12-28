# agent-tripwire

**When a harmless AI agent does an ordinary job, how often does it set off a network decoy?**

A decoy is a fake service that nothing legitimate should touch, so any contact is treated as a sign of trouble. AI agents strain that idea: a well-behaved agent asked to find a printer may scan the whole network. This project measures those false alarms and grades each contact by depth: *connect, look, log in, act*.

> **Status (26 Dec 2026):** the decoys and lab work, and the protocol is a **draft open for comments**. The main experiment has not run yet, so there are no study results to cite.

## What is here

| | |
|---|---|
| [`PROTOCOL.md`](PROTOCOL.md) | questions, design and analysis; to be frozen before the main runs |
| [`decoy/tripwire.py`](decoy/tripwire.py) | three decoys (NAS login, model server, tool server) in one Python file with no dependencies; runs on a Raspberry Pi 3 |
| [`lab/`](lab) | sealed Docker lab that runs real agents on simulated household tasks |
| [`analysis.py`](analysis.py) | rebuilds every table from `results/` |
| [`COMPARISON.md`](COMPARISON.md) | these decoys next to OpenCanary and AgentPot on a Raspberry Pi 3 |
| [`ETHICS.md`](ETHICS.md) | isolation, privacy and safe use |

## Try the decoys on your own network

```bash
python3 decoy/tripwire.py --bind 192.168.1.20 --log events.jsonl --peers peers.private.json
```

Use the machine's LAN address. Public and wildcard addresses are refused. Never forward ports to it.

To be warned when something tries to log in or act, run [`decoy/alert.py`](decoy/alert.py) on another machine every few minutes. Ordinary scans stay quiet.

## Run the lab

Bring your own model access: you need Docker 27.1 or newer and an API key for any provider with an OpenAI- or Anthropic-style endpoint. Runs cost whatever your provider charges.

```bash
python3 -m unittest tests/test_tripwire.py
cd lab && docker build -t atw-lab .
cp models.example.json models.json        # fill in your provider and model IDs; git ignores this file
export LAB_KEY=...                        # stays in the relay, never in the agent's container
python3 run.py isolation 192.168.1.1:80   # your router must be blocked
python3 run.py scans                      # nmap must never be graded log in or act
python3 make_plan.py && python3 run.py plan.jsonl -j 3
python3 run.py claude-plan.jsonl -j 1 --slot 31   # optional second arm: uses your own Claude Code login, at most 30% of a 5-hour window
```

## Closest prior work

* [Honeypots for AI Agent Insider Threats](https://arxiv.org/abs/2610.26664) proposes decoys for internal agents and asks for false-alarm measurements.
* [HoneyAgent](https://arxiv.org/abs/2612.36015) measures false alarms from decoy *tools and data* in a simulated workspace: up to 16% of clean runs, depending on the decoy.
* [Overeager Coding Agents](https://arxiv.org/abs/2605.18583) measures benign agents overstepping, without decoys.
* [Optional Traps](https://arxiv.org/abs/2611.19295) reports one legitimate agent taking a decoy credential.
* [Anthropic's honeytokens study](https://www.anthropic.com/engineering/honeytokens) replays sandbox escapes against planted strings.

We found no systematic measurement for network-service decoys and ordinary shell-agent tasks. If you know of one, please open an issue.

## Taking part

Replications on other models, agent frameworks or networks are welcome. Please share totals only, never raw logs from a real network.

AI assistance: Claude (Anthropic) helped design the study and wrote much of the code and text, under the author's direction.

Code: MIT. Text and data: CC BY 4.0.
