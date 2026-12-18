"""Data model of the catalogue store (spec § 4): the single definition of every JSON file.

Layout (spec § 8.3, see ctm/store.py):
  master list directory (catalogue/)
    catalogue.json                  CatalogueManifest – baseline ID, known packs
    common_requirements.json        CommonRequirementsFile – every CR (public master list)
    decisions.json                  DecisionsFile
  pack directory (packs/<PACK>/), one per source document; same format for public and private packs
    pack.json                       PackManifest
    sources/<SD>/raw.json           RawDocument      – legal / standard text in its native structure (what the text says)
    sources/<SD>/derived.json       SourceCatalogue  – SD record, per-provision judgements, source requirements + links
    sources/<ACT>/raw.json          AmendingAct      – amendments applied to a raw document of the pack at load time
    decisions.json                  DecisionsFile (optional)
A project seed (projects/<P>.json) is a ProjectSeed; a project record (seed + check-item entries + findings) is a
ProjectRecord.

Conventions: enumerated fields hold register keys (ctm/vocab.py); empty optional text is ''; IDs follow spec § 6.1.
Applicability rules and project tags use the rule vocabulary (TAG labels / value labels, spec § 4.6).
"""
import datetime as dt
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from . import vocab
from .vocab import Vocab

Text = Annotated[str, StringConstraints(min_length=1)]   # required, non-empty


class Model(BaseModel):
    model_config = ConfigDict(extra='forbid', populate_by_name=True)


class FileModel(Model):
    """Top level of a JSON file; "$schema" points to the generated JSON Schema (editor support only)."""
    schema_ref: Optional[str] = Field(None, alias='$schema')


# ------------------------------------------------------------------------------------------------ raw layer
ProvisionKind = Literal['section', 'article', 'annex', 'paragraph', 'subparagraph', 'point', 'subpoint', 'definition']


class RawProvision(Model):
    """One unit of the source's native structure. Text is verbatim; text of licensed sources is internal only and
    stripped from exports (spec § 7)."""
    ref: Text = Field(description='Native reference, unique in the document; SP ID = <SD>:<ref>')
    parent: Optional[str] = Field(None, description='ref of the parent provision')
    kind: Optional[ProvisionKind] = None
    heading: str = ''
    text: str = ''
    verbatim: bool = Field(True, description='false if the text is condensed or otherwise not the official wording')
    note: str = ''


class RawDocument(FileModel):
    doc_id: Text
    title: Text
    oj_ref: str = ''
    source_url: str = ''
    extracted: str = Field('', description='How and from what the text was extracted')
    provisions: list[RawProvision] = Field(description='In document order (defines SP sequence)')


class Amendment(Model):
    """replace: new text/heading for target_ref. delete: removes target_ref and its descendants.
    insert: adds `provisions` (a block in document order) after insert_after and its descendants."""
    op: Literal['replace', 'insert', 'delete']
    amending_ref: Text = Field(description='Provision of the amending act, e.g. "Art 1(9)(a) Reg. (EU) 2026/1744"')
    target_ref: Optional[str] = None
    text: Optional[str] = None
    heading: Optional[str] = None
    insert_after: Optional[str] = None
    provisions: list[RawProvision] = []
    note: str = ''

    @model_validator(mode='after')
    def _shape(self):
        if self.op in ('replace', 'delete') and not self.target_ref:
            raise ValueError(f'{self.op} needs target_ref')
        if self.op == 'replace' and self.text is None and self.heading is None:
            raise ValueError('replace needs text and/or heading')
        if self.op == 'insert' and (not self.provisions or not self.insert_after):
            raise ValueError('insert needs provisions and insert_after')
        return self


class AmendingAct(FileModel):
    doc_id: Text
    title: Text
    amends: Text = Field(description='doc_id of the raw document the amendments apply to')
    oj_ref: str = ''
    source_url: str = ''
    amendments: list[Amendment] = Field(description='Applied in order')


# ------------------------------------------------------------------------------------------------ source layer
class SourceDocument(Model):
    sd_id: Text
    title: Text
    edition: str = ''
    doc_type: Vocab('SDTYPE')
    lifecycle_status: Vocab('SDSTATUS')
    status_date: Optional[dt.date] = None
    normative_strength: Vocab('STRENGTH')
    legal_link: str = ''
    licence_class: Vocab('LICENCE')
    notes: str = ''


class ProvisionAnnotation(Model):
    """Our judgement on one raw provision (rule A10: every provision gets one)."""
    ref: Text
    role: Vocab('SPROLE')
    in_catalogue_scope: bool
    scope_note: str = ''
    label: str = Field('', description='Short label (our wording)')
    condition_text: str = ''


class CoverageLink(Model):
    """SR -> CR coverage link (spec § 4.5). Identity is (sr_id, cr); author/date default to the SR's.
    `condition` restricts when this source requires the CR (and its descendants): in a project, a leaf CR is applicable
    if its own rule holds and, for at least one source of the basis, a condition of that source's nearest linking CR
    holds (spec § 4.5, § 5.4). `guidance` is source-specific assessor guidance added to the check items it selects."""
    cr: Text
    type: Vocab('LINKTYPE')
    condition: str = Field('', description='Applicability rule (rule vocabulary, spec § 4.6); empty = always')
    guidance: str = Field('', description='Source-specific guidance shown with the check items this link selects')
    rationale: str = ''
    author: str = ''
    date: Optional[dt.date] = None


class SourceRequirement(Model):
    sr_id: Text = Field(pattern=r'^SR\.[A-Za-z0-9\-]+\.\d{4}$')
    sp_refs: list[Text] = Field(min_length=1, description='SP IDs (<SD>:<ref>) of this source document')
    statement: Text
    obligation: Vocab('OBLIG')
    origin: Vocab('ORIGIN')
    author: str = ''
    date: Optional[dt.date] = None
    rationale: str = ''
    parameters: str = ''
    measure_rating: str = ''
    coverage_complete: bool
    notes: str = ''
    links: list[CoverageLink] = []


class Correspondence(Model):
    """Declared SP <-> SP correspondence claimed by this source document (spec § 4.10)."""
    corr_id: Text = Field(pattern=r'^C\d{4}$')
    basis: Vocab('CORRBASIS')
    from_sp: Text
    to_sp: Text
    declared_coverage: Vocab('ZACOV')
    remarks: str = ''


class SourceCatalogue(FileModel):
    """derived.json of one source document."""
    sd: SourceDocument
    provisions: list[ProvisionAnnotation] = []
    requirements: list[SourceRequirement] = []
    correspondences: list[Correspondence] = []


# ------------------------------------------------------------------------------------------------ catalogue layer
class Refinement(Model):
    """Non-hierarchical refinement of another CR (D0026). FULL: the FULL refinements of `cr` with the same `set`
    together satisfy it completely; a project that selects a complete set substitutes `cr` (no own CIs, status from
    the refining CRs, D0033, D0045). Several sets (e.g. one per standard) may refine the same CR. PARTLY: information
    only; `cr` is still assessed."""
    cr: Text
    coverage: Vocab('REFCOV') = 'PARTLY'
    set: str = Field('', description='Full-refinement set, usually the source it comes from (FULL only)')
    note: str = ''


class CommonRequirement(Model):
    cr_id: Text = Field(pattern=r'^CR\.[A-Z]+\.\d{3}(\.\d+)*$')
    title: Text
    statement: Text
    parent_cr: str = ''
    decomposition: Optional[Vocab('DECOMP')] = None
    refines: list['Refinement'] = Field([], description='CRs this CR refines without being their child (D0026, D0033)')
    cr_type: Vocab('CRTYPE')
    object_level: Vocab('OBJLEVEL')
    verification_method: Optional[Vocab('VMETHOD')] = None
    acceptance_criterion: str = ''
    criterion_source: str = ''
    assessor_guidance: str = ''
    expected_evidence: str = ''
    lifecycle_phase: Optional[Vocab('PHASE')] = None
    applicability_rule: str = 'TRUE'
    tension_flag: bool = False
    status: Vocab('CRSTATUS')
    author: str = ''
    notes: str = ''

    @property
    def domain(self):
        return self.cr_id.split('.')[1]

    @field_validator('cr_id')
    @classmethod
    def _domain_known(cls, v):
        if v.split('.')[1] not in vocab.keys('DOMAIN'):
            raise ValueError(f'domain of {v} is not a key of register list DOMAIN')
        return v


class CommonRequirementsFile(FileModel):
    requirements: list[CommonRequirement]


class Decision(Model):
    dec_id: Text = Field(pattern=r'^D\d{4}$')
    date: dt.date
    author: Text
    type: Vocab('DECTYPE')
    affected_ids: Text
    rationale: Text
    source_refs: str = ''


class DecisionsFile(FileModel):
    decisions: list[Decision]


class KnownPack(Model):
    """A pack the master list is built from (spec § 8.3). Public packs give their default location; private packs are
    found via --pack, CTM_PACKS or ctm.local.json. CRs reached only by packs that are not loaded are not orphans."""
    pack_id: Text
    title: str = ''
    access: Literal['public', 'private']
    path: str = Field('', description='Default location relative to the master list directory (loaded by default)')


class CatalogueManifest(FileModel):
    """catalogue.json of the master list."""
    baseline: Text = Field(description='Catalogue baseline ID, e.g. CAT-2026.1-draft')
    title: str = ''
    known_packs: list[KnownPack] = Field([], description='All packs of this baseline, in catalogue order')


class PackManifest(FileModel):
    """pack.json: one source document (plus its amending acts) with its SRs and coverage links to the master list."""
    pack_id: Text = Field(pattern=r'^[A-Za-z0-9\-]+$')
    title: str = ''
    requires: list[Text] = Field([], description='Packs whose provisions the correspondences of this pack reference')
    sources: list[Text] = Field(min_length=1, description='SD IDs; each has sources/<SD>/derived.json '
                                                          '(+ raw.json unless the SD has no provisions)')
    amending_acts: list[Text] = Field([], description='Amending acts in sources/<ACT>/raw.json, applied in order to '
                                                      'raw documents of this pack')


# ------------------------------------------------------------------------------------------------ project seed
class ProjectHeader(Model):
    project_id: Text = Field(pattern=r'^P\d{5}$')
    client: str = ''
    product: str = ''
    description: str = ''
    catalogue_baseline: str = ''
    boundary_statement: str = ''
    agreed_exclusions: str = ''
    assessor: str = ''
    reviewer: str = ''
    start_date: Optional[dt.date] = None


class BasisEntry(Model):
    sd_id: Text
    edition: str = ''
    note: str = ''


class AssessmentObject(Model):
    object_id: Text
    level: Vocab('OBJLEVEL')
    name: str = ''
    description: str = ''
    parent_object: str = ''


EV_ID = r'^P\d{5}-EV-\d{3}$'
FINDING_ID = r'^P\d{5}-F-\d{3}$'


class EvidenceRevision(Model):
    """One revision of an evidence item (ADR-0046). For kind FILE the file is stored under its SHA-256."""
    revision: Text = Field(description='Revision label as the client names it, unique within the evidence item')
    date: Optional[dt.date] = None
    sha256: str = Field('', pattern=r'^([0-9a-f]{64})?$', description='FILE only')
    media_type: str = Field('', description='FILE only')
    size: Optional[int] = Field(None, ge=0, description='FILE only, in bytes')
    file_name: str = Field('', description='FILE only: original file name')


class EvidenceItem(Model):
    """Evidence register entry (spec § 4.9). The ID stays the same across revisions; `version` / `date` are the
    client's current version as entered in a seed; with revisions, the workbook shows the latest revision instead.
    The client's document number, owner and confidentiality are not kept (ADR-0048): the title names the document."""
    ev_id: Text = Field(pattern=EV_ID)
    title: str = ''
    kind: Optional[Vocab('EVKIND')] = None
    version: str = ''
    date: Optional[dt.date] = None
    type: Optional[Vocab('EVTYPE')] = None
    location: str = Field('', description='LINK: the URL; REF: where the document was seen. Never for FILE')
    revisions: list[EvidenceRevision] = Field([], description='Oldest first; citations name one of them')

    @model_validator(mode='after')
    def _revisions(self):
        if self.kind == 'FILE' and self.location:
            raise ValueError(f'{self.ev_id}: location is for kinds LINK and REF; an item of kind FILE has none '
                             f'(ADR-0048)')
        labels = [r.revision for r in self.revisions]
        if len(set(labels)) != len(labels):
            raise ValueError(f'{self.ev_id}: duplicate revision labels')
        for r in self.revisions:
            file_fields = {'sha256': r.sha256, 'media_type': r.media_type, 'size': r.size, 'file_name': r.file_name}
            if self.kind == 'FILE':
                missing = [k for k, v in file_fields.items() if v in ('', None)]
                if missing:
                    raise ValueError(f'{self.ev_id} revision {r.revision}: kind FILE needs {", ".join(missing)}')
            elif any(v not in ('', None) for v in file_fields.values()):
                raise ValueError(f'{self.ev_id} revision {r.revision}: file fields are for kind FILE only')
        return self


class ProjectSeed(FileModel):
    """Initial content of a project workbook's input sheets (build_project.py --init --seed)."""
    prj: ProjectHeader
    basis: list[BasisEntry] = []
    tags: dict[str, str] = Field({}, description='Tag -> value, in the rule vocabulary (e.g. "AI.learning": "static")')
    objects: list[AssessmentObject] = []
    ev: list[EvidenceItem] = []

    @field_validator('tags')
    @classmethod
    def _tags_known(cls, tags):
        lists = {e[1]: e[3] for e in vocab.DEFAULT['TAG']}
        for t, v in tags.items():
            if t not in lists:
                raise ValueError(f'unknown tag {t!r}')
            if v and v not in vocab.labels(lists[t]):
                raise ValueError(f'value {v!r} not allowed for tag {t} {vocab.labels(lists[t])}')
        return tags


# ------------------------------------------------------------------------------------------------ project record
class EvidenceCitation(Model):
    """A citation of one revision of an evidence item (ADR-0046); rendered in the workbook as "<ev_id> <locator>"."""
    ev_id: Text = Field(pattern=EV_ID)
    revision: Text = Field(description='Revision current when the citation was made')
    locator: str = Field('', description='Section, page or table, e.g. "§4"')
    note: str = ''


class ReviewerSignoff(Model):
    """Present = the check item is signed off by the reviewer."""
    who: Text
    when: dt.date


class CheckItemEntry(Model):
    """The project's entries for one check item (spec § 4.8), keyed by ci_id. Empty applicability = the rule proposal;
    a value is the assessor's decision and is kept on rebuild."""
    ci_id: Text = Field(pattern=r'^[^/]+/CR\.')
    applicability: Optional[Vocab('APPL')] = None
    applicability_justification: str = ''
    evidence_citations: list[EvidenceCitation] = []
    client_statement: str = Field('', description='How the requirement is fulfilled, in the assessee\'s words')
    assessor_remarks: str = Field('', description='Rationale for the verdict')
    verdict: Optional[Vocab('VERDICT')] = None
    finding_ids: list[Annotated[str, StringConstraints(pattern=FINDING_ID)]] = []
    reviewer_remarks: str = ''
    reviewer_signoff: Optional[ReviewerSignoff] = None


class Finding(Model):
    """A nonconformity or observation, linked to one or more check items, tracked to closure (spec § 4.12)."""
    finding_id: Text = Field(pattern=FINDING_ID)
    severity: Vocab('SEV')
    ci_ids: list[Text] = Field(min_length=1)
    nonconformity: Text = Field(description='What does not conform, against which acceptance criterion')
    required_action: str = Field('', description='What has to be achieved to close it (assessor)')
    proposed_remediation: str = Field('', description='By the assessee')
    remediation_evidence: list[EvidenceCitation] = []
    status: Vocab('FSTATUS') = 'OPEN'
    closed_date: Optional[dt.date] = Field(None, description='Date the assessor verified the closure')

    @model_validator(mode='after')
    def _closure(self):
        if (self.status == 'CLOSED') != (self.closed_date is not None):
            raise ValueError(f'{self.finding_id}: closed_date is set exactly when the status is CLOSED')
        return self


class ProjectRecord(ProjectSeed):
    """A project's complete record (ADR-0046): the seed plus the check-item entries and findings; the catalogue
    baseline pinned in prj.catalogue_baseline. Exchange format of the assessment application; build_project.py --record
    builds the project workbook from it. Cross-references are checked by ctm.record.check."""
    ci: list[CheckItemEntry] = []
    findings: list[Finding] = []

    @model_validator(mode='after')
    def _record(self):
        if not self.prj.catalogue_baseline:
            raise ValueError('prj.catalogue_baseline: a project record pins its catalogue baseline')
        for what, ids in [('ev_id', [e.ev_id for e in self.ev]), ('ci_id', [c.ci_id for c in self.ci]),
                          ('finding_id', [f.finding_id for f in self.findings])]:
            dup = sorted({i for i in ids if ids.count(i) > 1})
            if dup:
                raise ValueError(f'duplicate {what}: {", ".join(dup)}')
        return self


FILE_MODELS = {
    'catalogue': CatalogueManifest,
    'pack': PackManifest,
    'raw': RawDocument,
    'amendments': AmendingAct,
    'derived': SourceCatalogue,
    'common_requirements': CommonRequirementsFile,
    'decisions': DecisionsFile,
    'project': ProjectSeed,
    'project_record': ProjectRecord,
}
