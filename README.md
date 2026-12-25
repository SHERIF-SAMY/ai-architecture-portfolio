# AI Architecture Portfolio

Capstone and mini projects for the **AI Architecture Design** course (MLOps MENA Academy, Eng. Sameh Amin, Oct–Dec 2026).
One running design: an **enterprise AI platform for an e-commerce company in Saudi Arabia** (PDPL, data and models stay in-country) with two use cases:

1. **UC1 · Frequently Bought Together** at checkout: classical co-purchase lists, precomputed nightly, served by key lookup.
2. **UC2 · Policy & Refund Assistant**: multi-turn Arabic/English RAG with bidirectional safeguards, a read-only order tool and human handoff.

**Demo video (5 min):** [watch on Google Drive](https://drive.google.com/file/d/1IfBTiGoSonzxGdHe9l7mNhGd65Gk2lbJ/view?usp=sharing)

## Capstone deliverables

| Deliverable | Where |
|---|---|
| Architecture document, Sections A–E | [`capstone/architecture-document.md`](capstone/architecture-document.md) (full) · [`capstone/architecture-document.pdf`](capstone/architecture-document.pdf) (8 pages) |
| Walkthrough slides | [`capstone/walkthrough-slides.pdf`](capstone/walkthrough-slides.pdf) (10 slides) |
| Diagrams (.drawio + .png, same names in every view) | [C1 context](diagrams/c1-context.png) · [C2 deployment](diagrams/c2-deployment.png) · [C3 dual path](diagrams/c3-dual-path.png) · [eval loop](diagrams/d-eval-loop.png) · sources in [`diagrams/src/`](diagrams/src/) |
| ADRs | [`adr/`](adr/): 0001–0010 |
| Runnable PoC + 10 golden eval cases + release gate | [`poc/`](poc/) |
| Demo recording script | [`docs/demo-script.md`](docs/demo-script.md) |

## Run the PoC (Python 3.10+, no API key needed)

```bash
cd poc
python -m refund_assistant.cli demo            # guarded multi-turn RAG with per-hop latency
python -m evals.run_evals                      # golden set → metrics → RELEASE ALLOWED
python -m evals.run_evals --set INPUT_GUARD=off  # bad change → RELEASE BLOCKED
```

Add a free Groq key in `poc/.env` to use the real models (see [`poc/README.md`](poc/README.md)).

## How the sessions map

| Session | Mini project | Where it lives in the capstone |
|---|---|---|
| 1 · Views, steps, process | [MP1 governance pack](docs/mini-project-1-governance.md) | Section A, ADR 0001–0003 |
| 2 · AI building blocks | [MP2 FBT flow](docs/mini-project-2-fbt-flow.md) | UC1, ADR 0004, C3 F1–F6 / R1–R5 |
| 3 · Building blocks in motion | — | dual paths (offline / online) in C3 |
| 4 · LLM & RAG | [MP4 RAG refund assistant](docs/mini-project-4-rag-chatbot.md) | UC2, Section C.1, ADR 0005–0006, 0008 |
| 5 · One box to services + context | [MP5 deployment + multi-turn](docs/mini-project-5-deployment-context.md) | C2, Section C.2–C.4, ADR 0007, 0009 |
| 6 · Orchestration, evals, GPU capacity | — | ADR 0010, Section C.5, Section D, `poc/evals/` |
