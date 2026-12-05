"""Project record checks and derived values (ctm/record.py) on the synthetic sample record (pytest)."""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pytest                                                                         # noqa: E402

from ctm import record                                                                # noqa: E402
from ctm.model import EvidenceCitation, ProjectRecord                                 # noqa: E402

RECORD = os.path.join(ROOT, 'tests', 'fixtures', 'sample_record.json')
P = 'P26001'


def data():
    return json.load(open(RECORD, encoding='utf-8'))


def ci(d, ci_id):
    return next(c for c in d['ci'] if c['ci_id'] == f'{P}-{ci_id}')


def finding(d, n):
    return next(f for f in d['findings'] if f['finding_id'] == f'{P}-F-00{n}')


def checked(mutate):
    d = data()
    mutate(d)
    return record.check(ProjectRecord.model_validate(d))


def test_sample_record_clean():
    assert record.check(ProjectRecord.model_validate(data())) == ([], [])


def test_render_citations():
    cits = [EvidenceCitation(ev_id=f'{P}-EV-002', revision='1.0', locator='§4'),
            EvidenceCitation(ev_id=f'{P}-EV-001', revision='1.2', note='whole document')]
    assert record.render_citations(cits) == 'P26001-EV-002 §4; P26001-EV-001'
    assert record.render_citations([]) == ''


def test_derived_severity_is_highest_open():
    d = data()
    rec = ProjectRecord.model_validate(d)
    assert record.derived_severity(rec) == {f'{P}-SF-01/CR.ROB.001.1': 'MAJOR', f'{P}-SF-02/CR.ROB.001.1': 'MAJOR',
                                            f'{P}-AIF-01/CR.PERF.004.1': 'OBS'}   # F-003 (Minor) is closed
    # a second, lower open finding on the same item does not lower it; a higher one raises it
    d['findings'].append(dict(finding_id=f'{P}-F-004', severity='MINOR', ci_ids=[f'{P}-SF-01/CR.ROB.001.1'],
                              nonconformity='x'))
    d['findings'].append(dict(finding_id=f'{P}-F-005', severity='MINOR', ci_ids=[f'{P}-AIF-01/CR.PERF.004.1'],
                              nonconformity='y'))
    sev = record.derived_severity(ProjectRecord.model_validate(d))
    assert sev[f'{P}-SF-01/CR.ROB.001.1'] == 'MAJOR' and sev[f'{P}-AIF-01/CR.PERF.004.1'] == 'MINOR'


@pytest.mark.parametrize('mutate,error', [
    (lambda d: ci(d, 'AIF-01/CR.PERF.004.1')['evidence_citations'][0].update(revision='9.9'),
     "CI P26001-AIF-01/CR.PERF.004.1: cites revision '9.9' of P26001-EV-001, which has ['1.1', '1.2']"),
    (lambda d: ci(d, 'AIF-01/CR.PERF.004.1')['evidence_citations'][0].update(ev_id='P26001-EV-009'),
     'CI P26001-AIF-01/CR.PERF.004.1: cites P26001-EV-009, which is not in the evidence register'),
    (lambda d: finding(d, 1)['remediation_evidence'][0].update(revision='2.0'),
     "FINDING P26001-F-001: cites revision '2.0' of P26001-EV-001, which has ['1.1', '1.2']"),
    (lambda d: ci(d, 'AIF-01/CR.PERF.004.2').update(finding_ids=['P26001-F-009']),
     'CI P26001-AIF-01/CR.PERF.004.2: finding P26001-F-009 does not exist'),
    (lambda d: ci(d, 'AIF-01/CR.PERF.004.2').update(finding_ids=['P26001-F-002']),
     'CI P26001-AIF-01/CR.PERF.004.2: lists finding P26001-F-002, which does not list this check item'),
    (lambda d: ci(d, 'AIF-01/CR.PERF.004.1').update(finding_ids=[]),
     'FINDING P26001-F-002: lists CI P26001-AIF-01/CR.PERF.004.1, whose entry does not list this finding'),
    (lambda d: finding(d, 2).update(ci_ids=[f'{P}-AIF-01/CR.PERF.004.1', f'{P}-SF-01/CR.FS.001']),
     'FINDING P26001-F-002: lists CI P26001-SF-01/CR.FS.001, whose entry does not list this finding'),
    (lambda d: d['ev'][2].update(ev_id='P26002-EV-003'), 'EV P26002-EV-003: not an evidence ID of project P26001'),
    (lambda d: (finding(d, 2).update(finding_id='P26002-F-002'),
                ci(d, 'AIF-01/CR.PERF.004.1').update(finding_ids=['P26002-F-002'])),
     'FINDING P26002-F-002: not a finding ID of project P26001'),
    (lambda d: ci(d, 'SF-01/CR.ROB.001.2').update(verdict='FAIL'),
     'CI P26001-SF-01/CR.ROB.001.2: verdict Fail needs at least one open Major or Minor finding'),
    (lambda d: finding(d, 1).update(status='CLOSED', closed_date='2026-11-30'),       # closed: no longer counts
     'CI P26001-SF-01/CR.ROB.001.1: verdict Fail needs at least one open Major or Minor finding'),
    (lambda d: ci(d, 'AIF-01/CR.PERF.004.1').update(verdict='FAIL'),                   # an Observation is not enough
     'CI P26001-AIF-01/CR.PERF.004.1: verdict Fail needs at least one open Major or Minor finding'),
])
def test_check_errors(mutate, error):
    E, _ = checked(mutate)
    assert error in E, E


@pytest.mark.parametrize('mutate,warning', [
    (lambda d: finding(d, 2).update(severity='MAJOR'),
     'CI P26001-AIF-01/CR.PERF.004.1: verdict Pass with open Major/Minor finding(s) P26001-F-002 '
     '(only an Observation may be raised on a Pass)'),
    (lambda d: ci(d, 'PRD-01/CR.PHYS.001').update(verdict='PASS'),
     'CI P26001-PRD-01/CR.PHYS.001: verdict PASS on an item that is NIS (verdicts are for Applicable items only)'),
])
def test_check_warnings(mutate, warning):
    E, W = checked(mutate)
    assert not E and W == [warning]
