# Compliance Traceability Toolkit

Implements spec v0.4, §§ 8.1 and 8.3. Requires Python 3.9+, `openpyxl` and `pydantic` 2 (`pip install -e ".[dev]"`).
The end-to-end test needs LibreOffice to recalculate the formulas.

Installed with pip (not only from a checkout), the package provides `ctm` and the scripts `build_project`,
`make_catalogue` and `check_catalogue` as modules: a program that pins a commit of this repository, such as the
assessment application, imports them at that commit, e.g. `build_project.build_from_record`.

The catalogue is stored as JSON, which is the single source of truth. The data model in `ctm/model.py` defines
every file. The catalogue workbook is generated from the JSON and is read-only. In version 1, project workbooks are where
assessors, clients and reviewers work; with the assessment application (spec § 8.4), the project workbook is an
export of the project record.

**Master list and packs (spec § 8.3).** `catalogue/` is the public **master list**: every common requirement (CR),
the catalogue-wide decisions and the list of known packs. Each source document is a **pack** with the same format,
public or private: its raw text, our annotations, its source requirements (SRs) and their coverage links to the master
list. The public packs (Machinery Regulation, AI Act, MR-AIDA) are in `packs/` and loaded by default. Licensed
standards are private packs kept elsewhere, e.g. in a private repository, and loaded on request. Without a pack, its
CRs are still listed, but nothing says which source they give compliance against.

## Catalogue store

```
catalogue/                        master list (public)
  catalogue.json                  baseline ID, known packs (public ones with their default path)
  common_requirements.json        all CRs
  decisions.json                  catalogue-wide decision log (one ID sequence across master list and packs)
packs/<PACK>/                     one pack per source document; the same layout in a private repository
  pack.json                       pack ID, sources, amending acts, required packs
  sources/<SD>/raw.json           source text in its native structure (verbatim law; licensed text only in private packs)
  sources/<SD>/derived.json       SD record, our judgement per provision (role, scope, short label), SRs with their links
  sources/<ACT>/raw.json          amending act of the pack: replace / insert / delete operations applied to the pack's
                                  raw text at load time (MR: MR-COR, OMN-MR; AIA: OMN)
  decisions.json                  optional: decisions specific to this source
projects/<P>.json                 project seeds (PRJ, BASIS, TAGS, OBJECTS, EV) for build_project.py --init; a project
                                  record adds the check-item entries and findings (build_project.py --record)
ctm.local.json                    local only (git-ignored): extra packs to load, see ctm.local.json.example
schemas/*.schema.json             JSON Schemas generated from ctm/model.py (each file links its schema via "$schema")
```

Data conventions:

- **IDs:** an SP ID is `<SD>:<ref>`, where `ref` is the raw provision's native reference.
- **Enumerations** store register keys from `ctm/vocab.py` (e.g. `COVERS`, `ATOMIC`). Labels appear only in the workbooks.
- **Applicability rules and project tags** use the rule vocabulary (`AI.learning = dynamic`).
- **Licensed sources** may keep verbatim text in `raw.json` (internal store); workbook exports omit it unless
  `make_catalogue.py --internal` is used (spec § 7).
- **CR hierarchy vs refinement:** `parent_cr` builds the assessed hierarchy (selection, roll-up); `refines` records
  non-hierarchical refinements typed FULL/PARTLY. Full refinements carry a `set` (usually the refining source); a
  complete set substitutes the refined leaf CR in projects that select it (D0033, D0045).
- **Coverage links** are nested in their SR and identified by (SR, CR); `L<nnnn>` IDs are generated at export, in
  catalogue order. A link may carry a `condition` (applicability rule) and `guidance` that apply only because of that
  source: per source, the links on the nearest linked CR (leaf to root) decide; a CR applies if its own rule holds and
  the condition of at least one source of the project basis holds (D0044).
- **Adding a source:** create `packs/<SD>/pack.json` and `sources/<SD>/raw.json` + `derived.json`, link its SRs to
  CRs of the master list (add new CRs there), and list the pack in `known_packs` of `catalogue/catalogue.json`.

## Loading packs

Every tool loads the master list, its public packs and the extra packs given by, in this order: `--pack DIR`
(repeatable; a pack or a directory of packs), the environment variable `CTM_PACKS` (paths separated by `:` on
macOS/Linux, `;` on Windows), or `ctm.local.json` in the repository root. `--public-only` ignores the extra packs,
`--no-packs` loads the master list alone. `--only ID[,ID...]` (repeatable) keeps, of the packs found this way, only
the named ones and the packs they require (`requires` in `pack.json`; the tool names the packs it adds); a pack ID
that is not found stops the tool. CRs that only a known but unloaded pack reaches are counted as `UNREACHED` by the
check; orphans are warned only when all known packs are loaded.

```bash
cp ctm.local.json.example ctm.local.json      # {"packs": ["../compliance-traceability-private/packs"]}
python check_catalogue.py catalogue           # master list + public packs + configured packs
python check_catalogue.py catalogue --public-only
python make_catalogue.py catalogue data/Catalogue_MR.xlsx --only MR      # the MR pack only
```

**Sources of a CR.** The CR sheet of the catalogue workbook shows, after the check columns, which loaded source
documents need each CR: *Sources (needed for)* lists the sources whose selection contains it, the same selection by
basis as in a project (a counting link to the CR, to an ancestor or to a descendant; spec § 5.4), with `*` for a
source that needs it only under a link condition; *Sources (direct link)* lists the sources that link the CR itself;
one `in <SD>` column per source holds yes / no, so that Excel's filter shows, for example, the CRs both MR and
TR5469 need. `--crs any|all` writes only the CRs needed by any / all of the packs named in `--only` (without `--only`:
of the loaded packs; packs loaded only because a named pack requires them do not count). Such a workbook is a view:
`build_project.py` refuses it, because a project selects from the whole master list.

## Files

| Path | Purpose |
|---|---|
| `ctm/model.py` | Data model (pydantic) of every JSON file |
| `ctm/vocab.py` | Controlled vocabularies (register lists) |
| `ctm/store.py` | Load / validate / consolidate / save the store; export as workbook tables |
| `ctm/checks.py` | Catalogue release check |
| `ctm/schemas.py` | `python -m ctm.schemas` regenerates `schemas/` after a model change |
| `ctm/schema.py` | Workbook layout (sheets, columns, widths, actors) |
| `ctm/register.py` | Writes / reads the REGISTER sheet and its defined names |
| `ctm/rules.py` | Applicability rule parser / evaluator |
| `ctm/rollup.py` | The roll-up rules (spec § 5.6), authoritative: used by the assessment application; the workbook formulas are tested against it |
| `check_catalogue.py` | Release check of a JSON catalogue (`--fmt` rewrites files in canonical form first) |
| `make_catalogue.py` | Generate the catalogue workbook from a JSON catalogue |
| `build_project.py` | Create project input sheets (`--init [--seed]`) / build check items and views / build the workbook from a project record (`--record`) |
| `ctm/record.py` | Project record: evidence citations rendered as text, finding severity derived from open findings, record checks |
| `ctm/project.py` | Project selection and applicability on catalogue tables, and the merge of project entries on a rebuild (used by `build_project.py`, the web viewer and the assessment application) |
| `backend/` | Web viewer API (FastAPI): `python -m backend CATALOGUE_DIR` |
| `frontend/` | Web viewer UI (React + Vite) |
| `tools/backbone_metrics.py` | Checkpoint metrics of a catalogue |
| `tests/test_model.py` | Model, store, schema and checker tests (pytest) |
| `tests/test_project.py`, `tests/test_record.py` | Project selection and workbooks, project record checks and the workbook built from it (pytest; synthetic `tests/fixtures/sample_record.json`) |
| `tests/test_phase1.py` | End-to-end test of the workbooks (sample fixture in `tests/fixtures/`) |
| `tests/fixtures/sample/` | Sample master list (`catalogue/`) with public packs (`packs/`); `extra_packs/DEMO` is a synthetic private pack |

## Typical workflow

```bash
# catalogue: edit the JSON files, then
python check_catalogue.py catalogue --fmt                                   # canonical format (master list + packs) + release check
python make_catalogue.py catalogue data/Catalogue_CAT-2026.1-draft.xlsx     # generated, read-only workbook
                                                                           # (--internal: include licensed text, internal use only)
                                                                           # a workbook built with packs is as confidential as the packs
python make_catalogue.py catalogue data/CRs_MR_TR5469.xlsx --only MR,TR5469 --crs any   # only the CRs MR or TR5469 need

# project
python build_project.py data/Catalogue_CAT-2026.1-draft.xlsx data/P26901.xlsx --init --seed ../compliance-traceability-private/projects/P26901.json
python build_project.py data/Catalogue_CAT-2026.1-draft.xlsx data/P26901.xlsx   # generates CI + views; re-run after any input change

# project record (e.g. exported from the assessment application): the workbook is built from it, not edited
python build_project.py data/Catalogue_CAT-2026.1-draft.xlsx data/P26901.xlsx --record data/P26901.record.json
```

Rebuilding keeps every entry in the CI sheet (matched by CI ID `<object>/<CR>`). It also keeps manual
applicability overrides, and moves check items that no longer exist to `CI_ORPHANED`. A `.bak` copy is written first.

## Web viewer

A local browser alternative to the workbooks. It lets you browse every source document (provisions → SRs → linked CRs),
the master list and the decisions. It can also open a project seed and show one view per basis document, holding only
the selected requirements down to the check items. Scoping tags filter any view to the applicable items. In a project
the tags start from the seed and can be changed temporarily. Every ID is a link, and `/id/<ID>` opens any ID
(e.g. `/id/CR.VV.009.4`).

```bash
pip install -e ".[web]"                                # fastapi + uvicorn
cd frontend && npm install && npm run build && cd ..   # once, and after frontend changes
python -m backend catalogue --projects ../compliance-traceability-private/projects    # http://127.0.0.1:8765
```

- Options: the same pack options as the other tools (`--pack`, `--public-only`, `--no-packs`, `--only`).
- `--internal` serves the verbatim text of licensed sources. Keep the server local (default host 127.0.0.1).
- `--projects DIR` (repeatable) sets the seed folders; the default is `projects/`. A seed can also be loaded from a file
  in the browser.
- *Reload catalogue* picks up JSON edits without a restart.
- Frontend development: run `npm run dev` in `frontend/` (http://localhost:5173; `/api` is proxied to port 8765).
- Applicability (selection by basis, D0044 link conditions, refinement substitution) is computed by `ctm/project.py`,
  the same code that builds the project workbooks. The viewer shows the rule proposal; verdicts and evidence stay in
  the workbook.

## Tests

```bash
pytest                                              # test_model.py, test_project.py, backend/tests/test_api.py
cd frontend && npm test                             # data layer of the web viewer (vitest)
python tests/test_phase1.py OUTDIR path/to/recalc.py
```

`recalc.py` is any script that recalculates an .xlsx with LibreOffice and prints a JSON status.
