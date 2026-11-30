# AI Presales & Solution Architect Agent

Internal portal that ingests RFPs, BOQs, PDFs, and Excel files; extracts requirements; finds missing
information; asks clarification questions; recommends technologies and OEM products; and drafts BOMs,
HLD/LLD, technical proposals, and SOWs.

## Documentation map
| Doc | Purpose |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design and diagrams |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Phases, steps, status |
| [docs/BUILD_LOG.md](docs/BUILD_LOG.md) | What was built, why, how it was verified |
| [docs/adr/](docs/adr/) | One file per significant decision |

Rule: every change that alters behavior, structure, or a decision gets a BUILD_LOG entry; every
non-obvious decision gets an ADR. Docs ship in the same commit as the code.

## Quick start (Windows, cmd)
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements-dev.txt
    pip install -e .
    copy .env.example .env      (then set POSTGRES_PASSWORD and POSTGRES_PORT)
    docker compose up -d --wait
    python -m pytest -q

Some tools may be blocked by the laptop's Application Control policy; run tools as `python -m <tool>`.