"""ctm.project on the JSON store must give the same selection as build_project.py on the workbooks, and a project record
builds into a project workbook (pytest)."""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pytest                                                                         # noqa: E402
from openpyxl import Workbook, load_workbook                                          # noqa: E402

import build_project, make_catalogue                                                  # noqa: E402
from ctm.common import read_table                                                     # noqa: E402
from ctm.project import checklist_rows, register_from_vocab, select_project           # noqa: E402
from ctm.register import read_register, write_register                                # noqa: E402
from ctm.schema import CI_COLS, PROJECT_INPUT                                         # noqa: E402
from ctm.model import ProjectRecord                                                   # noqa: E402
from ctm.store import load_catalogue, load_project_record, load_project_seed, seed_inputs, to_tables  # noqa: E402

FIX = os.path.join(ROOT, 'tests', 'fixtures')
SAMPLE = os.path.join(FIX, 'sample', 'catalogue')
SEED = os.path.join(FIX, 'sample_project.json')
RECORD = os.path.join(FIX, 'sample_record.json')


@pytest.fixture(scope='module')
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp('prj')
    cat, prj = str(d / 'cat.xlsx'), str(d / 'prj.xlsx')
    tables = to_tables(load_catalogue(SAMPLE, []))
    make_catalogue.build(cat, tables)
    build_project.init_project(cat, prj, load_project_seed(SEED))
    build_project.build_project(cat, prj)
    _, basis, tags, objects, _ = seed_inputs(load_project_seed(SEED))
    sel = select_project(tables, register_from_vocab(), [b['sd_id'] for b in basis], tags, objects)
    return load_workbook(prj), sel


def test_register_from_vocab_matches_workbook_register():
    wb = Workbook(); wb.remove(wb.active)
    write_register(wb)
    assert register_from_vocab() == read_register(wb)


def test_cis_match_workbook(built):
    wb, sel = built
    ws_rows = {r['ci_id']: r for r in read_table(wb, 'CI', CI_COLS)}
    assert [c['ci_id'] for c in sel.ci_rows] == list(ws_rows)
    for c in sel.ci_rows:
        w = ws_rows[c['ci_id']]
        assert (c['rule_applicability'], c['applicability_justification']) == \
               (w['rule_applicability'], w['applicability_justification'] or '')
    assert sel.subst                                # the fixture exercises full-refinement substitution


def test_checklist_rows_match_views(built):
    wb, sel = built
    for sd in sel.basis:
        ws = wb[f'V_CL_{sd}'[:31]]
        sheet = [(r[2], r[5] if r[18] else None, r[18]) for r in ws.iter_rows(min_row=4, values_only=True) if r[2]]
        rows = [(r['sr_id'], cr, c['ci_id'] if c else None) for _, _, r, cr, c in checklist_rows(sel, sd)]
        assert rows == sheet, sd


# ------------------------------------------------------------------------------------------------ project record
@pytest.fixture(scope='module')
def catalogue_xlsx(tmp_path_factory):
    cat = str(tmp_path_factory.mktemp('cat') / 'cat.xlsx')
    make_catalogue.build(cat, to_tables(load_catalogue(SAMPLE, [])))
    return cat


@pytest.fixture(scope='module')
def from_record(catalogue_xlsx, tmp_path_factory):
    out = str(tmp_path_factory.mktemp('rec') / 'prj.xlsx')
    info = build_project.build_from_record(catalogue_xlsx, load_project_record(RECORD), out)
    return info, load_workbook(out)


def test_record_build_counts(from_record):
    info, _ = from_record
    assert (info['ci'], info['orphaned'], info['findings'], info['warnings']) == (13, 1, 3, [])


def test_record_entries_in_ci_sheet(from_record):
    _, wb = from_record
    ci = {r['ci_id']: r for r in read_table(wb, 'CI', CI_COLS)}
    f = lambda cid, *keys: tuple(ci['P26001-' + cid][k] or '' for k in keys)
    assert f('AIF-01/CR.PERF.004.1', 'evidence_refs', 'verdict', 'finding_severity') == \
        ('P26001-EV-001 §3', 'Pass', 'Observation')
    assert f('AIF-01/CR.PERF.004.2', 'evidence_refs') == ('P26001-EV-001 §4',)
    assert f('SF-01/CR.ROB.001.1', 'verdict', 'finding_severity', 'assessor_remarks') == \
        ('Fail', 'Major', 'No second channel.')
    assert f('SF-02/CR.ROB.001.1', 'finding_severity') == ('Major',)                # one finding, two check items
    assert f('PRD-01/CR.PERF.004.4', 'finding_severity') == ('',)                   # its only finding is closed
    assert f('SF-01/CR.FS.001', 'reviewer_signoff', 'reviewer_remarks') == ('R. Reviewer, 2026-11-25', 'Agreed.')
    assert f('PRD-01/CR.PHYS.001', 'rule_applicability', 'applicability', 'applicability_justification') == \
        ('Applicable', 'Not in scope (agreed)', 'Offer 2026-117 §3')                 # override kept
    assert f('PRD-01/CR.HO.001', 'applicability') == ('N/A – feature absent',)       # no entry: rule proposal
    orphaned = [r[0] for r in wb['CI_ORPHANED'].iter_rows(min_row=2, values_only=True) if r[0]]
    assert orphaned == ['P26001-PRD-01/CR.GEN.999']


def test_record_findings_view(from_record):
    _, wb = from_record
    rows = [r for r in wb['V_FINDINGS'].iter_rows(min_row=4, values_only=True) if r[0]]
    assert [(r[0], r[1], r[2], r[3], r[7], r[8]) for r in rows] == [
        ('P26001-F-001', 'Major', 'Remediation proposed', 'P26001-SF-01/CR.ROB.001.1; P26001-SF-02/CR.ROB.001.1',
         'P26001-EV-001 §6', None),
        ('P26001-F-002', 'Observation', 'Open', 'P26001-AIF-01/CR.PERF.004.1', None, None),
        ('P26001-F-003', 'Minor', 'Closed', 'P26001-PRD-01/CR.PERF.004.4', 'P26001-EV-003 §7', '2026-11-20')]


def test_record_evidence_sheet(from_record):
    _, wb = from_record
    ev = {r['ev_id']: r for r in read_table(wb, 'EV', PROJECT_INPUT['EV'])}
    assert [(e['kind'], e['version'], e['date']) for e in ev.values()] == [
        ('File', '1.2', '2026-10-20'), ('Link', '1.0', '2026-10-01'), ('Reference', 'B', '2026-11-18')]


def test_record_with_errors_is_not_built(catalogue_xlsx, tmp_path):
    d = json.load(open(RECORD, encoding='utf-8'))
    next(c for c in d['ci'] if c['ci_id'] == 'P26001-SF-01/CR.ROB.001.2')['verdict'] = 'FAIL'
    out = str(tmp_path / 'prj.xlsx')
    with pytest.raises(build_project.RecordError, match='verdict Fail needs at least one open Major or Minor'):
        build_project.build_from_record(catalogue_xlsx, ProjectRecord.model_validate(d), out)
    assert not os.path.exists(out)


def test_seed_workbook_keeps_ci_based_findings_view(built):
    wb, _ = built
    assert wb['V_FINDINGS']['A1'].value == 'Findings register (Major / Minor / Observation)'
