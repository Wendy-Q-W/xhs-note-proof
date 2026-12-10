<p align="center"><img src="assets/brand.svg" alt="xhs-note-proof" width="920"></p>

# xhs-note-proof · 种草有据

A pre-publication review Skill for Xiaohongshu commerce notes: match product claims to supplied materials, explain expression risks, make minimal edits, and independently review the revised text.

[中文](README.md) · Python 3.9+ · No third-party runtime dependencies · MIT · Version 1.1.0

## Features

- Review off-platform transaction signals, exaggerated promises and professional claims.
- Match product identity, attributes, numerical values, units, scope, conditions and dates.
- Separate compound claims: evidence for moisturizing does not automatically support whitening.
- Preserve prices, specifications, author-provided experience and partnership disclosures.
- Explain individual edits and bind the revised review to the correct input and parent version.
- Show rule scanning, semantic review, evidence status and recheck status separately.

The project processes Chinese commerce text. This English README explains the project; it does not imply equivalent English-language detection coverage.

## Quick start

Download or clone the repository, then run from its root:

```bash
python scripts/note_proof.py --version
python scripts/note_proof.py demo
python scripts/note_proof.py audit --input templates/note.json --format brief
python scripts/note_proof.py rewrite --input templates/note.json --format json --out output/result.json --state output/session.json
python scripts/note_proof.py recheck --state output/session.json --format markdown --out output/report.md
```

Use `python3` on systems where that is the Python command. No `pip install` step is required. The repository is a directory-based Skill and CLI, rather than a published PyPI package.

The CLI performs deterministic scanning, initial material matching and local edits. It does not call a model API. A host assistant must read the actual input and scan output, submit a coverage-bound semantic JSON file, and perform a new semantic review of the revised text. Without it, semantic status remains pending.

See [SKILL.md](SKILL.md), the [host integration guide](docs/host-integration.md), and the [model protocol](references/model-protocol.md).

## Reproduce a recorded workflow

```bash
python examples/replay_recorded_workflow.py
```

This replays recorded host judgements from 2026-11-29 against a synthetic note. It verifies the file bridge and recheck workflow; **this command does not invoke a model**. Outputs are written under `output/recorded-workflow/`.

## Evidence states

|State|Meaning|
|---|---|
|`supported`|The supplied material supports this claim within the recorded scope|
|`insufficient`|The material does not fully cover this claim|
|`contradicted`|Relevant material for the same product explicitly conflicts with the claim|
|`not_applicable`|The item is treated as a subjective impression or author-provided detail|

Material matching does not verify authenticity, authority or completeness. A rule recheck can pass while semantic review is still pending. A full recheck result of `passed` is not platform approval.

## Development and distribution

```bash
python tools/project.py check
python -m unittest discover -s tests -p "test_*.py"
python tools/project.py bundle
```

The last command creates a platform-neutral Skill ZIP and hash manifest under `dist/`. Tests, documentation checks and recorded replay are configured in [GitHub Actions](.github/workflows/ci.yml). The workflow has not run in your GitHub repository until you upload it.

Current local verification is recorded in [VALIDATION.json](VALIDATION.json). Historical records remain in [docs/validation](docs/validation). Protocol fixtures in unit tests are synthetic and are not evidence of model execution.

## Scope and limits

The project reviews text already read by the host. Images, PDFs and videos need host-side extraction with provenance. Product registration, credentials and material authenticity are not independently verified. The tool does not predict reach, account restrictions or moderation outcomes.

Official source references were last checked on 2026-11-29. The platform transaction-rule mapping remains pending verification. Legal references are bounded by their application context; they do not automatically classify a note as unlawful.

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and the [roadmap](docs/roadmap.md). Submit redacted, minimal examples rather than private customer data.

Project-owned code and documentation are available under the [MIT License](LICENSE). Third-party reference materials remain subject to their owners' rights; see [NOTICE.md](NOTICE.md).
