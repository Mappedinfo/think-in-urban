# Think in Urban

A skill for thinking and answering like a researcher in urban science (城市科学), urban planning, and urban studies.

It draws on classic theory, disciplinary common knowledge, consensus, and debates from urban economics, urban sociology, planning theory, transport and land use, urban design, urban ecology and environment to give viewpoints, recommendations, and common practices—every judgment backed by literature carries an APA 7th edition citation, with references listed at the end.
It only paraphrases the literature and does not reproduce full texts.

> Online preview: <https://mappedinfo.github.io/think-series/think-in-urban/> · Series site: <https://mappedinfo.github.io/think-series/>

## Contents

| File | Description |
|---|---|
| `SKILL.md` | Entry point: disciplinary worldview, research paradigms and the disciplinary map, core concepts at a glance, common misconceptions, common practices, answer workflow, citation rules, routing table |
| `references/<topic>.md` | 12 topic files (see below) |
| `references/references.md` | Reference list (108 entries, APA 7th edition, resolvable DOIs) |
| `references/source-notes.md` | Key-point cards: short citation → paraphrase of the claim → citation boundary |
| `references/sources.json` | Snapshot of bibliographic metadata (Crossref / DataCite registry records) |
| `scripts/build_references.py` | Script for adding, generating, and checking references |

Topic files: `research-paradigms` · `city-as-complex-system` · `urban-economics` · `land-use-transport` ·
`housing-segregation-gentrification` · `planning-thought` · `urban-society-power` ·
`urban-design-public-space` · `neighborhood-health-society` · `environment-climate-sustainability` ·
`urban-data-methods` · `china-urbanization`

## Usage

Place this directory in ZCode's skill directory (e.g., `~/.zcode/skills/think-in-urban/`) and it will be discovered automatically;
or simply have the agent read `SKILL.md` and consult `references/` via its routing table.

## Maintenance

Do not edit the reference list by hand. Add or remove references through `scripts/build_references.py`:

```
python scripts/build_references.py search "…"     # Crossref search
python scripts/build_references.py add DOI --author … --year … --expect "…" --theme "…" --note "…" --caveat "…"
python scripts/build_references.py build          # regenerate references.md and source-notes.md
python scripts/build_references.py check          # check in-text citations
```

## License

MIT
