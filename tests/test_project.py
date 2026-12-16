"""ctm.project on the JSON store must give the same selection as build_project.py on the workbooks, and a project record
builds into a project workbook (pytest)."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pytest                                                                         # noqa: E402
from openpyxl import Workbook, load_workbook                                          # noqa: E402

import build_project, make_catalogue                                                  # noqa: E402
from ctm.common import read_table                                                     # noqa: E402
from ctm.project import (AUTO_PREFIX, checklist_rows, cr_sources, merge_entries, natkey,  # noqa: E402
                         register_from_vocab, select_crs, select_project)
from ctm.register import read_register, write_register                                # noqa: E402
from ctm.schema import CI_COLS, PROJECT_INPUT                                         # noqa: E402
from ctm import vocab                                                                  # noqa: E402
from ctm.model import ProjectRecord                                                   # noqa: E402
from ctm.store import (CatalogueError, load_catalogue, load_project_record, load_project_seed,  # noqa: E402
                       seed_inputs, to_tables)
from ctm.vocab import FORMER_LABELS                                                   # noqa: E402

FIX = os.path.join(ROOT, 'tests', 'fixtures')
SAMPLE = os.path.join(FIX, 'sample', 'catalogue')
EXTRA = os.path.join(FIX, 'extra_packs')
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


# ---- merge_entries: the rules by which a rebuild keeps the project entries (spec § 8.4)

def _ci(ci_id, rule='Applicable', just=''):
    return dict(ci_id=ci_id, rule_applicability=rule, applicability=rule, applicability_justification=just,
                assessor_remarks='', verdict='')


def test_merge_keeps_a_manual_override_with_its_justification():
    prev = [dict(_ci('O-1/CR.A.001', 'Applicable'), applicability='N/A – feature absent',
                 applicability_justification='agreed in scoping')]
    rows, orphaned = merge_entries([_ci('O-1/CR.A.001', 'Applicable')], prev)
    assert (rows[0]['applicability'], rows[0]['applicability_justification'], orphaned) == \
        ('N/A – feature absent', 'agreed in scoping', [])


def test_merge_replaces_an_automatic_justification():
    prev = [_ci('O-1/CR.A.001', 'N/A – feature absent', f'{AUTO_PREFIX}not met: AI.learning = static')]
    rows, _ = merge_entries([_ci('O-1/CR.A.001', 'Applicable')], prev)
    assert (rows[0]['applicability'], rows[0]['applicability_justification']) == ('Applicable', '')


def test_merge_keeps_a_manual_justification_of_the_rule_proposal():
    prev = [_ci('O-1/CR.A.001', 'Applicable', 'confirmed with the client')]
    rows, _ = merge_entries([_ci('O-1/CR.A.001', 'Applicable', f'{AUTO_PREFIX}undetermined (AI.cat)')], prev)
    assert rows[0]['applicability_justification'] == 'confirmed with the client'


def test_merge_carries_only_the_named_fields():
    prev = [dict(_ci('O-1/CR.A.001'), assessor_remarks='seen', verdict='Pass', title='old title')]
    new = dict(_ci('O-1/CR.A.001'), title='new title')
    rows, _ = merge_entries([new], prev, fields=['assessor_remarks'])
    assert (rows[0]['assessor_remarks'], rows[0]['verdict'], rows[0]['title']) == ('seen', '', 'new title')


def test_merge_returns_orphaned_entries_in_their_previous_order():
    prev = [_ci('O-1/CR.A.003'), _ci('O-1/CR.A.001'), _ci('O-1/CR.A.002')]
    rows, orphaned = merge_entries([_ci('O-1/CR.A.001'), _ci('O-1/CR.A.004')], prev)
    assert [r['ci_id'] for r in rows] == ['O-1/CR.A.001', 'O-1/CR.A.004']
    assert [e['ci_id'] for e in orphaned] == ['O-1/CR.A.003', 'O-1/CR.A.002']


def test_merge_changes_none_of_its_arguments():
    new = [_ci('O-1/CR.A.001', 'Applicable')]
    prev = [dict(_ci('O-1/CR.A.001'), applicability='Not applicable', applicability_justification='x',
                 assessor_remarks='seen'), _ci('O-1/CR.A.009')]
    before = json.dumps([new, prev])
    rows, orphaned = merge_entries(new, prev)
    assert json.dumps([new, prev]) == before
    assert rows[0] is not new[0] and orphaned[0] is not prev[1]


# ------------------------------------------------------------------------------------------------ packaging
def _root_imports(name):
    """The modules of the repository root that the script `name` imports."""
    import ast
    with open(os.path.join(ROOT, name + '.py'), encoding='utf-8') as f:
        tree = ast.parse(f.read())
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module]
        else:
            continue
        found |= {n.split('.')[0] for n in names if os.path.isfile(os.path.join(ROOT, n.split('.')[0] + '.py'))}
    return found


def test_the_package_installs_every_script_the_installed_scripts_need():
    """build_project and make_catalogue are installed as modules (py-modules in pyproject.toml), and so is every script
    of the repository root they import, directly or through each other, so that they can be imported from an installed
    package and not only from a checkout."""
    tomllib = pytest.importorskip('tomllib')                 # Python 3.11+; CI runs 3.12
    with open(os.path.join(ROOT, 'pyproject.toml'), 'rb') as f:
        installed = set(tomllib.load(f)['tool']['setuptools'].get('py-modules', []))
    assert {'build_project', 'make_catalogue'} <= installed
    needed, todo = set(), sorted(installed)
    while todo:
        name = todo.pop()
        if name not in needed:
            needed.add(name)
            todo += sorted(_root_imports(name))
    assert 'check_catalogue' in needed                       # make_catalogue imports it: the check sees imports
    assert needed <= installed


# ------------------------------------------------------------------------------------------------ sources of a CR
def test_cr_sources_follow_the_selection_by_basis():
    C = to_tables(load_catalogue(SAMPLE, [EXTRA]))
    reg = register_from_vocab()
    src = cr_sources(C, reg)
    for sd in [r['sd_id'] for r in C['SD']]:
        needed = sorted([k for k, v in src.items() if sd in v['needed']], key=natkey)
        assert needed == select_crs(C, reg, [sd]) == list(select_project(C, reg, [sd], {}, []).crs), sd
    assert src['CR.ROB.001.1'] == dict(needed=['MR', 'AIA'], direct=[], conditional=[])     # through its parent
    assert 'AIA' in src['CR.PERF.004']['needed'] and 'AIA' not in src['CR.PERF.004']['direct']  # through its children
    assert src['CR.FS.001']['conditional'] == ['DEMO']                                       # DEMO's link has a condition


def test_cr_sources_ignore_non_counting_links_and_deprecated_crs():
    C = to_tables(load_catalogue(SAMPLE, []))
    reg = register_from_vocab()
    support = next(e['label'] for e in reg['LINKTYPE'] if e['attr'] != 'yes')
    deprecated = next(e['label'] for e in reg['CRSTATUS'] if e['key'] == 'DEPRECATED')
    C['LINK_SR_CR'] = [dict(l, link_type=support) if l['cr_id'] == 'CR.PHYS.001' else l for l in C['LINK_SR_CR']]
    C['CR'] = [dict(r, status=deprecated) if r['cr_id'] == 'CR.HO.001' else r for r in C['CR']]
    src = cr_sources(C, reg)
    assert src['CR.PHYS.001']['needed'] == [] and src['CR.HO.001']['needed'] == []
    assert 'CR.HO.001' not in select_crs(C, reg, ['MR'])


def test_cr_sources_condition_on_a_parent_marks_its_leaves_and_itself():
    C = to_tables(load_catalogue(SAMPLE, []))
    C['LINK_SR_CR'] = [dict(l, condition='AI.learning = dynamic') if l['cr_id'] == 'CR.ROB.001' and '.AIA.' in l['sr_id']
                       else l for l in C['LINK_SR_CR']]
    src = cr_sources(C, register_from_vocab())
    for k in ('CR.ROB.001', 'CR.ROB.001.1', 'CR.ROB.001.2'):
        assert src[k]['conditional'] == ['AIA'], k                                           # MR links without condition


def test_catalogue_workbook_shows_the_sources_of_each_cr(tmp_path):
    path = str(tmp_path / 'cat.xlsx')
    make_catalogue.build(path, to_tables(load_catalogue(SAMPLE, [EXTRA])))
    rows = list(load_workbook(path, read_only=True)['CR'].iter_rows(values_only=True))
    h = list(rows[0])
    assert h[-8:] == ['Sources (needed for)', 'Sources (direct link)', 'in MR', 'in AIA', 'in MR-AIDA', 'in EN18228',
                      'in TR5469', 'in DEMO']
    row = {r[0]: dict(zip(h, r)) for r in rows[1:] if r[0]}
    assert row['CR.FS.001']['Sources (needed for)'] == 'MR; DEMO*'
    assert (row['CR.FS.001']['in DEMO'], row['CR.FS.001']['in AIA']) == ('yes', 'no')
    assert row['CR.ROB.001.1']['Sources (direct link)'] is None


def make_catalogue_cli(*args):
    return subprocess.run([sys.executable, 'make_catalogue.py', SAMPLE, *args, '--public-only'], capture_output=True,
                          text=True, cwd=ROOT, env={**os.environ, 'CTM_PACKS': ''})


def cr_ids(path):
    return [r[0] for r in load_workbook(path, read_only=True)['CR'].iter_rows(min_row=2, values_only=True) if r[0]]


def test_crs_option_filters_by_the_packs_named(tmp_path):
    mr = str(tmp_path / 'mr.xlsx')
    r = make_catalogue_cli(mr, '--only', 'MR', '--crs', 'any')        # loads AIA and MR-AIDA too: required by MR
    assert r.returncode == 0, r.stderr
    tables = to_tables(load_catalogue(SAMPLE, []))
    assert cr_ids(mr) == [r['cr_id'] for r in tables['CR'] if r['cr_id'] in select_crs(tables, register_from_vocab(), ['MR'])]
    assert 'CR.PMM.001' not in cr_ids(mr)                             # needed by AIA only
    both = str(tmp_path / 'both.xlsx')
    assert make_catalogue_cli(both, '--only', 'AIA,TR5469', '--crs', 'all').returncode == 0
    assert cr_ids(both) == ['CR.PERF.004', 'CR.PERF.004.1']
    readme = [r for r in load_workbook(both, read_only=True)['README'].iter_rows(values_only=True) if r[0] == 'CR filter']
    assert readme and 'all of: AIA, TR5469' in readme[0][1]
    r = make_catalogue_cli(str(tmp_path / 'none.xlsx'), '--no-packs', '--crs', 'any')
    assert r.returncode == 1 and '--crs: no pack loaded' in r.stderr


def test_build_project_refuses_a_filtered_catalogue(tmp_path):
    cat, prj = str(tmp_path / 'cat.xlsx'), str(tmp_path / 'prj.xlsx')
    assert make_catalogue_cli(cat, '--crs', 'any').returncode == 0
    with pytest.raises(CatalogueError, match='filtered'):
        build_project.init_project(cat, prj, load_project_seed(SEED))
    with pytest.raises(CatalogueError, match='filtered'):
        build_project.build_from_record(cat, load_project_record(RECORD), prj)
    r = subprocess.run([sys.executable, 'build_project.py', cat, prj, '--init'], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 1 and 'cannot be the base of a project' in r.stderr and not os.path.exists(prj)


# ------------------------------------------------------------------------------------------------ object level labels
NEW_LEVELS = {'ORG': 'Organisation', 'PRD': 'Product', 'SF': 'Safety function', 'AIF': 'AI function',
              'TE': 'Technology element', 'DEV': 'Development'}


def _former(label):
    """The label an OBJLEVEL entry had before #23, for a current label."""
    return FORMER_LABELS['OBJLEVEL'][vocab.key_of('OBJLEVEL', label)][0]


def _relabel_column(ws, header, change):
    j = [c.value for c in ws[1]].index(header) + 1
    for r in range(2, ws.max_row + 1):
        v = ws.cell(row=r, column=j).value
        if v not in (None, ''):
            ws.cell(row=r, column=j, value=change(v))


def test_object_levels_read_as_short_words():
    assert {k: vocab.label_of('OBJLEVEL', k) for k in vocab.keys('OBJLEVEL')} == NEW_LEVELS
    for k, former in FORMER_LABELS['OBJLEVEL'].items():
        assert former == (k,) and vocab.key_of('OBJLEVEL', k) == k      # the former label was the key
        assert vocab.key_of('OBJLEVEL', NEW_LEVELS[k]) == k


def test_no_former_label_is_the_current_label_of_another_entry():
    """Otherwise key_of would read a label written today as the key of a different entry."""
    for lst, former in FORMER_LABELS.items():
        current = {e[1]: e[0] for e in vocab.DEFAULT[lst]}
        for k, labels in former.items():
            assert k in vocab.keys(lst), (lst, k)
            for lab in labels:
                assert current.get(lab, k) == k, (lst, k, lab)


def test_select_project_matches_object_levels_given_with_the_former_labels():
    """A catalogue snapshot taken by the assessment application before #23 holds the former labels in its CR rows;
    the objects arrive with the current ones, or the other way round. Both select what the current labels do."""
    tables = to_tables(load_catalogue(SAMPLE, []))
    _, basis, tags, objects, _ = seed_inputs(load_project_seed(SEED))
    basis = [b['sd_id'] for b in basis]
    reg = register_from_vocab()
    want = select_project(tables, reg, basis, tags, objects).ci_rows
    assert want and {c['level'] for c in want} <= set(NEW_LEVELS.values())

    old_tables = dict(tables, CR=[dict(r, object_level=_former(r['object_level'])) for r in tables['CR']])
    old_objects = [dict(o, level=_former(o['level'])) for o in objects]
    for C, objs in ((old_tables, objects), (tables, old_objects), (old_tables, old_objects)):
        got = select_project(C, reg, basis, tags, objs).ci_rows
        assert got == want                          # the rows carry the current label, whatever came in


@pytest.fixture
def old_catalogue_xlsx(tmp_path):
    """A catalogue workbook written before #23: the former OBJLEVEL labels on REGISTER and in the CR sheet."""
    cat = str(tmp_path / 'old-cat.xlsx')
    make_catalogue.build(cat, to_tables(load_catalogue(SAMPLE, [])))
    wb = load_workbook(cat)
    ws = wb['REGISTER']
    for r in range(2, ws.max_row + 1):
        if ws.cell(row=r, column=1).value == 'OBJLEVEL':
            ws.cell(row=r, column=3, value=_former(ws.cell(row=r, column=3).value))
    _relabel_column(wb['CR'], 'Object level', _former)
    wb.save(cat)
    return cat


def test_a_project_workbook_with_the_former_labels_rebuilds_to_the_same_check_items(tmp_path, catalogue_xlsx):
    prj = str(tmp_path / 'prj.xlsx')
    build_project.init_project(catalogue_xlsx, prj, load_project_seed(SEED))
    build_project.build_project(catalogue_xlsx, prj)
    want = [r['ci_id'] for r in read_table(load_workbook(prj), 'CI', CI_COLS)]
    assert want

    wb = load_workbook(prj)                         # as written before #23
    _relabel_column(wb['OBJECTS'], 'Level', _former)
    _relabel_column(wb['CI'], 'Level', _former)
    wb.save(prj)
    build_project.build_project(catalogue_xlsx, prj)

    wb = load_workbook(prj)
    assert [r['ci_id'] for r in read_table(wb, 'CI', CI_COLS)] == want
    assert {r['level'] for r in read_table(wb, 'CI', CI_COLS)} <= set(NEW_LEVELS.values())
    objects = read_table(wb, 'OBJECTS', PROJECT_INPUT['OBJECTS'])
    assert objects and {o['level'] for o in objects} <= set(NEW_LEVELS.values())


def test_a_catalogue_workbook_with_the_former_labels_still_builds_projects(tmp_path, catalogue_xlsx,
                                                                            old_catalogue_xlsx):
    def ci_ids(cat, how):
        out = str(tmp_path / f'{how}-{os.path.basename(cat)}')
        if how == 'record':
            build_project.build_from_record(cat, load_project_record(RECORD), out)
        else:
            build_project.init_project(cat, out, load_project_seed(SEED))
            build_project.build_project(cat, out)
        return [r['ci_id'] for r in read_table(load_workbook(out), 'CI', CI_COLS)]
    for how in ('rebuild', 'record'):
        want = ci_ids(catalogue_xlsx, how)
        assert want and ci_ids(old_catalogue_xlsx, how) == want, how


def test_generated_workbooks_show_the_new_object_level_labels(catalogue_xlsx, tmp_path):
    wb = load_workbook(catalogue_xlsx)
    assert {e['key']: e['label'] for e in read_register(wb)['OBJLEVEL']} == NEW_LEVELS
    levels = {r[[c.value for c in wb['CR'][1]].index('Object level')] for r in wb['CR'].iter_rows(min_row=2, values_only=True)}
    assert levels - {None, ''} <= set(NEW_LEVELS.values())
    prj = str(tmp_path / 'prj.xlsx')
    build_project.init_project(catalogue_xlsx, prj, load_project_seed(SEED))
    objects = read_table(load_workbook(prj), 'OBJECTS', PROJECT_INPUT['OBJECTS'])
    assert {o['level'] for o in objects} <= set(NEW_LEVELS.values())
