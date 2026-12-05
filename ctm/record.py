"""Project record (ADR-0046): rendering, derived values and cross-reference checks, without any workbook or I/O.

render_citations(cits)       "P26001-EV-002 §4; P26001-EV-001": the evidence_refs text of the workbook
open_findings(rec)           findings that are not closed
derived_severity(rec)        {ci_id: SEV key}: highest severity among the open findings of each check item
check(rec) -> (errors, warnings)
                             citations, finding links and verdict rules (spec § 4.8, § 4.9, § 4.12)

The shape of the record (ID patterns, register keys, unique IDs, revision and closure fields) is enforced by
ctm/model.py when it is loaded. The rules here may be broken while an assessment is in progress, so they are checked,
not validated: a record that fails them can still be stored, but not built into a workbook.
"""
from . import vocab
from .model import ProjectRecord

SEV_ORDER = vocab.keys('SEV')            # MAJOR > MINOR > OBS
NONCONFORMITY = ('MAJOR', 'MINOR')


def render_citation(c):
    return f'{c.ev_id} {c.locator}'.strip()


def render_citations(cits):
    return '; '.join(render_citation(c) for c in cits)


def open_findings(rec: ProjectRecord):
    return [f for f in rec.findings if f.status != 'CLOSED']


def derived_severity(rec: ProjectRecord):
    out = {}
    for f in open_findings(rec):
        for ci in f.ci_ids:
            if ci not in out or SEV_ORDER.index(f.severity) < SEV_ORDER.index(out[ci]):
                out[ci] = f.severity
    return out


def check(rec: ProjectRecord):
    E, W = [], []
    pid = rec.prj.project_id
    revisions = {e.ev_id: [r.revision for r in e.revisions] for e in rec.ev}
    findings = {f.finding_id: f for f in rec.findings}
    entries = {c.ci_id: c for c in rec.ci}

    for e in rec.ev:
        if not e.ev_id.startswith(pid + '-'):
            E.append(f'EV {e.ev_id}: not an evidence ID of project {pid}')
    for f in rec.findings:
        if not f.finding_id.startswith(pid + '-'):
            E.append(f'FINDING {f.finding_id}: not a finding ID of project {pid}')

    def citations(where, cits):
        for c in cits:
            if c.ev_id not in revisions:
                E.append(f'{where}: cites {c.ev_id}, which is not in the evidence register')
            elif c.revision not in revisions[c.ev_id]:
                E.append(f'{where}: cites revision {c.revision!r} of {c.ev_id}, which has '
                         f'{revisions[c.ev_id] or "no revisions"}')

    for c in rec.ci:
        citations(f'CI {c.ci_id}', c.evidence_citations)
        for fid in c.finding_ids:
            if fid not in findings:
                E.append(f'CI {c.ci_id}: finding {fid} does not exist')
            elif c.ci_id not in findings[fid].ci_ids:
                E.append(f'CI {c.ci_id}: lists finding {fid}, which does not list this check item')
    for f in rec.findings:
        citations(f'FINDING {f.finding_id}', f.remediation_evidence)
        for ci in f.ci_ids:
            if ci not in entries or f.finding_id not in entries[ci].finding_ids:
                E.append(f'FINDING {f.finding_id}: lists CI {ci}, whose entry does not list this finding')

    open_by_ci = {}
    for f in open_findings(rec):
        for ci in f.ci_ids:
            open_by_ci.setdefault(ci, []).append(f)
    for c in rec.ci:
        nonconf = [f.finding_id for f in open_by_ci.get(c.ci_id, []) if f.severity in NONCONFORMITY]
        if c.verdict == 'FAIL' and not nonconf:
            E.append(f'CI {c.ci_id}: verdict Fail needs at least one open Major or Minor finding')
        if c.verdict == 'PASS' and nonconf:
            W.append(f'CI {c.ci_id}: verdict Pass with open Major/Minor finding(s) {", ".join(nonconf)} '
                     f'(only an Observation may be raised on a Pass)')
        if c.verdict and c.applicability not in (None, 'APPLICABLE'):
            W.append(f'CI {c.ci_id}: verdict {c.verdict} on an item that is {c.applicability} '
                     f'(verdicts are for Applicable items only)')
    return E, W
