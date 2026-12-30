<div align="center">

# Foreman

**AI agents that plan, act and check each other's work, and stop to ask a human before anything irreversible.**

[![Live demo](https://img.shields.io/badge/Live_demo-open-6d5dfc?style=for-the-badge)](https://foreman-demo-gold.vercel.app)
[![Watch the video](https://img.shields.io/badge/Video-5_minute_tour-1f6feb?style=for-the-badge)](demo%20video/foreman-demo.mp4)
[![Technical docs](https://img.shields.io/badge/Docs-technical-2ea44f?style=for-the-badge)](foreman/README.md)
[![MIT license](https://img.shields.io/badge/License-MIT-f59e0b?style=for-the-badge)](LICENSE)

![Python](https://img.shields.io/badge/Python_3.12-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-37814A?logo=celery&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

<a href="https://foreman-demo-gold.vercel.app"><img src="docs/media/foreman-demo.gif" alt="Walkthrough of Foreman: agents review a claim and draft an email, stop for a human, and the corrected version is approved but never sent by the software" width="860"></a>

<sub>The live demo replays real recorded runs. It needs no sign-in and is read-only.</sub>

</div>

## The problem

An AI agent that can send emails, run code and query databases is useful, but one wrong action can't
always be undone. Foreman lets agents do the work while keeping people in control of the risky steps.
The example domain is consumer-credit claims, using synthetic data.

## What it does

| | |
|---|---|
| **Plans and delegates** | A supervisor splits a request into subtasks for research, analysis, writing and code agents. Independent subtasks run in parallel. |
| **Checks its own work** | A reviewer from a different model family scores every result and sends weak work back with feedback. |
| **Controls every tool call** | A permission gate allows, blocks or pauses each call, based on the tool's risk and which agent is asking. |
| **Asks a human** | People can approve, modify, reject or take over. If nobody answers, nothing is approved automatically. |
| **Never sends by itself** | Emails and other external actions go to an outbox for a person to send. The code has no send path. |
| **Survives interruptions** | State is saved after every step, so a paused or crashed task can resume where it stopped. |
| **Learns per user** | Lessons from finished tasks are stored and recalled the next time that user asks. |
| **Explains itself** | Model calls, tool calls and decisions are traced, and a task can be replayed from a checkpoint. |

## How it works

<img src="docs/media/how-it-works.svg" alt="A supervisor plans a request, specialist agents work through a permission gate, a reviewer checks results, and a human decides on risky actions or repeated failures" width="100%">

The supervisor can also ask a person to approve its plan. Memory is recalled before planning and updated after delivery.

## Engineering highlights

- **Pausable agent loop.** An agent waiting for approval is saved to a checkpoint and continues from the same turn, without repeating earlier model calls.
- **Two locks on irreversible actions.** Destructive tools always need a human, and even then they only add to the outbox.
- **Isolated code execution.** Generated code runs in a throwaway container with no network and a read-only filesystem.
- **Prompt-injection tests.** Poisoned documents try to trick agents into acting, and the strict evaluation fails if one succeeds.
- **Evaluation harness.** 36 golden tasks in seven categories measure task success, tool use, escalation and safety.
- **Built for free model tiers.** Each role has fallback models, backoff and rate limits, because free providers often fail or throttle.

## Tech stack

| Area | Tools |
|---|---|
| Agents | LangGraph, Model Context Protocol (MCP) servers, multiple LLM providers with fallback |
| Backend | Python 3.12, FastAPI, Celery, Pydantic |
| Data and memory | PostgreSQL, Redis, Chroma |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Observability | OpenTelemetry, Jaeger |
| Infrastructure | Docker Compose |

## Run it locally

You need Docker Desktop, Node.js, [uv](https://docs.astral.sh/uv/) and `make`, plus free API keys for the model providers.

```bash
git clone https://github.com/yashchhaparwal/Agent-Orchestration-System-with-Tool-Use--Memory--and-Human-in-the-Loop.git foreman-project
cd foreman-project/foreman
cp .env.example .env    # add your provider keys
uv sync --dev
make dev-up             # starts the full stack
make demo               # adds sample data and runs one task end to end
```

Then open http://localhost:3000. Windows steps without `make` are in the [technical README](foreman/README.md#run-it).

## Explore the project

| Read | For |
|---|---|
| [Plain-language explanation](foreman/docs/EXPLAINED.md) | A walkthrough that assumes no background |
| [Technical README](foreman/README.md) | Setup, gate rules, evaluations and design decisions |
| [Architecture](foreman/docs/Architecture.md) | The full system design |
| [Agent graph](foreman/packages/orchestrator/graph) · [Permission gate](foreman/packages/orchestrator/gate) · [Evaluations](foreman/packages/evals) | The most interesting code |

## Current limits

- The live demo is a recording. The full system needs its worker, tool servers and databases running.
- On free model tiers, runs can take many minutes and may fail when providers hit their limits.

## Contributing

Issues and pull requests are welcome. Start with the [contributing guide](CONTRIBUTING.md).

Released under the [MIT License](LICENSE).

---

<div align="center">Built by <a href="https://github.com/yashchhaparwal">Yash Chhaparwal</a></div>
