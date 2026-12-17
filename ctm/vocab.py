"""Controlled vocabularies (spec § 6.3): the single definition of every enumeration.

Each list holds (key, label, colour, attribute, description) entries. Data files store **keys**; labels are display
text written into the REGISTER sheet of generated workbooks. Exception: applicability rules and project tag values use
the rule vocabulary (TAG labels and value labels), as defined in spec § 4.6.
"""
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

# (key, label, colour, attribute, description)
DEFAULT = {
    'VERDICT': [
        ('PASS', 'Pass', 'C6EFCE', '', 'Requirement met (applicable items only)'),
        ('FAIL', 'Fail', 'FFC7CE', '', 'Requirement not met'),
        ('INFO', 'Info needed', 'FFEB9C', '', 'Evidence insufficient; returned to client'),
        ('PEND', 'Pending', 'EDEDED', '', 'Not yet assessed'),
    ],
    'APPL': [
        ('APPLICABLE', 'Applicable', 'FFFFFF', '', 'Item must be assessed'),
        ('NA_FEAT', 'N/A – feature absent', 'F2F2F2', '', 'Feature/system type not present (rule or assessor)'),
        ('NA_HAZ', 'N/A – hazard absent', 'F2F2F2', '', 'Hazard absent per risk assessment (reference required)'),
        ('INHERITED', 'Inherited', 'E2EFDA', '', 'Assessed elsewhere (ORG-level CI, host-machine DoC, certificate)'),
        ('NIS', 'Not in scope (agreed)', 'F4B084', '', 'Deliberately not assessed by agreement; disclosed in report'),
    ],
    'SEV': [
        ('MAJOR', 'Major', 'FF7C80', '', 'Nonconformity affecting safety/compliance'),
        ('MINOR', 'Minor', 'FFC000', '', 'Nonconformity of limited impact'),
        ('OBS', 'Observation', 'BDD7EE', '', 'Improvement potential; may be raised on Pass'),
    ],
    'ROLLUP': [
        ('PASS', 'Pass', 'C6EFCE', '', 'All counted items pass'),
        ('FAIL', 'Fail', 'FFC7CE', '', 'At least one counted item fails'),
        ('GAP', 'Gap', 'FF7C80', '', 'Catalogue gap: coverage incomplete or provision not atomised'),
        ('NOTASS', 'Not assessed', 'F4B084', '', 'At least one item not in scope (agreed)'),
        ('OOS', 'Out of catalogue scope', 'F8CBAD', '', 'Provision listed but not atomised (ingestion-scope rule)'),
        ('OPEN', 'Open', 'FFEB9C', '', 'At least one item pending / info needed'),
        ('NA', 'N/A', 'F2F2F2', '', 'Not applicable'),
        ('NOTINST', 'Not instantiated', 'EDEDED', '', 'No assessment object of the CR level in this project'),
        ('NOREQ', 'No requirement', 'FFFFFF', '', 'Definition / scope / informative provision'),
    ],
    'LINKTYPE': [
        ('COVERS', 'Covers', 'C6EFCE', 'yes', 'CR alone satisfies the SR'),
        ('PARTLY', 'Covers partly', 'FFEB9C', 'yes', 'CR satisfies part of the SR'),
        ('SUP_METHOD', 'Supports – method', 'DDEBF7', 'no', 'CR provides method / acceptance criterion'),
        ('SUP_PROCESS', 'Supports – process', 'DDEBF7', 'no', 'CR is a process producing evidence for the SR'),
        ('CONTEXT', 'Context', 'F2F2F2', 'no', 'Informative relationship'),
    ],
    'SPROLE': [
        ('UMBRELLA', 'Umbrella', '', 'children', 'Verdict rolled up from children'),
        ('ATOMIC', 'Atomic', '', 'own', 'Expressed by one or more SRs'),
        ('LEADIN', 'Lead-in', '', 'children', 'Chapeau without own content'),
        ('DEF', 'Definition', '', 'none', 'Glossary / term alignment'),
        ('SCOPE', 'Scope/Applicability', '', 'none', 'Applicability statement'),
        ('INFO', 'Informative', '', 'none', 'Note / example'),
        ('MTABLE', 'Measure table', '', 'own', 'Table of rated measures'),
        ('CATNA', 'Not applicable (catalogue)', '', 'none', 'Provision cannot apply to products in catalogue scope (e.g. biometric, financial institutions, authority tasks); decision logged'),
    ],
    'OBLIG': [('SHALL', 'Shall', '', '', ''), ('SHOULD', 'Should', '', '', ''), ('MAY', 'May', '', '', ''),
              ('DERIVED', 'Derived', '', '', 'Written by us from an informative source')],
    'ORIGIN': [('LITERAL', 'Literal', '', '', ''), ('DERIVED', 'Derived', '', '', 'Author + rationale mandatory')],
    'SDTYPE': [('REG', 'Regulation', '', '', ''), ('DA', 'Delegated/implementing act', '', '', ''),
               ('HEN', 'hEN', '', '', 'Harmonised European standard (candidate)'), ('EN', 'EN', '', '', ''),
               ('IS', 'ISO/IEC IS', '', '', ''), ('TS', 'TS', '', '', ''), ('TR', 'TR', '', '', ''),
               ('GUIDE', 'Guidance', '', '', ''), ('INHOUSE', 'In-house framework', '', '', '')],
    'SDSTATUS': [('ANTICIPATED', 'Anticipated', '', '', 'Not yet adopted (e.g. MR delegated act)'),
                 ('DRAFT', 'Draft', '', '', 'CD/DIS/ENQ/FprEN'), ('PUBLISHED', 'Published', '', '', ''),
                 ('CITED', 'Cited in OJ', '', '', 'Confers presumption of conformity'),
                 ('WITHDRAWN', 'Withdrawn', '', '', '')],
    'STRENGTH': [('BINDING', 'Binding law', '', '', ''), ('PRESUMPTION', 'Presumption-conferring', '', '', ''),
                 ('NORMATIVE', 'Voluntary normative', '', '', ''), ('INFORMATIVE', 'Informative', '', '', '')],
    'LICENCE': [('PUBLIC', 'Public domain', '', '', ''), ('LICENSED', 'Licensed (internal only)', '', '', ''),
                ('CLIENT', 'Client-confidential', '', '', '')],
    'CRTYPE': [('DESIGN', 'Design property', '', '', ''), ('TEST', 'Verification/test', '', '', ''),
               ('DOC', 'Document content', '', '', ''), ('PROCESS', 'Process', '', '', ''),
               ('ORG', 'Organisational', '', '', ''), ('IFU', 'Information for use', '', '', '')],
    # what an object of the level is; when a project needs one; how many; its usual parent (#27)
    'OBJLEVEL': [('ORG', 'Organisation', '', '', 'The manufacturer or provider as an organisation, with its quality '
                  'management, post-market monitoring and incident handling. Every project needs one, usually exactly '
                  'one: the organisation that places the product on the market. It has no parent.'),
                 ('PRD', 'Product', '', '', 'The product placed on the market: the machine, or the safety component '
                  'sold on its own. Every project needs one per product assessed, usually one. Its parent is the '
                  'organisation; the other objects of the project sit below it.'),
                 ('SF', 'Safety function', '', '', 'A safety function the AI system performs or takes part in, such as '
                  'slowing down or stopping when a person is detected. Needed when the AI system takes part in a '
                  'safety function (sys.control_system or sys.protective_device = yes); one per safety function. '
                  'Its parent is the product.'),
                 ('AIF', 'AI function', '', '', 'One task the AI system fulfils, with the model, data and software '
                  'behind it, such as person detection. Every project needs at least one; one per task that has a '
                  'model, training data and tests of its own. Its parent is the product.'),
                 ('TE', 'Technology element', '', '', 'A group of the AI function\'s technology elements of the same '
                  'class, such as the trained model, the inference software or the inference hardware '
                  '(TR 5469 7.1 / TS 22440 5.2). Needed whenever the AI function has to be classified element by '
                  'element; one per group of elements of the same class. Its parent is the AI function.'),
                 ('DEV', 'Development', '', '', 'The development process and its toolchain: data pipeline, labelling, '
                  'training, test and simulation tools. Needed in every project with a trained model; usually one, '
                  'more where AI functions are developed with separate processes. Its parent is the organisation, or '
                  'the product where the development belongs to that one product.')],
    'VMETHOD': [('DOCREV', 'Document review', '', '', ''), ('ANALYSIS', 'Analysis/calculation', '', '', ''),
                ('WITNESS', 'Test witnessing', '', '', ''), ('TESTREC', 'Test-record review', '', '', ''),
                ('INSPECT', 'Inspection', '', '', ''), ('INTERVIEW', 'Interview', '', '', ''),
                ('AUDIT', 'Process audit', '', '', '')],
    'CRSTATUS': [('DRAFT', 'Draft', '', '', ''), ('RELEASED', 'Released', '', '', 'Included in a catalogue baseline'),
                 ('DEPRECATED', 'Deprecated', '', '', 'Replacement named in notes; excluded from projects')],
    'DECOMP': [('AND', 'AND', '', '', 'All applicable children required'),
               ('OR', 'OR', '', '', 'At least one child; choice justified')],
    'REFCOV': [('FULL', 'Full', '', '', 'Together with the other full refinements of the same CR, satisfies it completely; '
                                        'in a project that selects them, the refined CR is substituted (no own CIs)'),
               ('PARTLY', 'Partly', '', '', 'Adds detail to part of the refined CR; the refined CR is still assessed')],
    'DOMAIN': [(k, k, '', '', d) for k, d in [
        # the AI system's lifecycle, from scoping to post-market (#25)
        ('GEN', 'Scope, classification, boundary'), ('ODD', 'Operational design domain & specification'),
        ('RM', 'Risk management'), ('DATA', 'Data & data governance'),
        ('MODEL', 'Model selection, creation, optimisation, explainability'),
        ('PERF', 'Performance, accuracy, uncertainty'),
        ('ROB', 'Robustness, fault control, architecture'), ('FS', 'Safety-function behaviour & integrity'),
        ('PHYS', 'Physical hazards'), ('HO', 'Human oversight & HMI'),
        ('SEC', 'Cybersecurity & protection against corruption'), ('LOG', 'Logging & traceability'),
        ('VV', 'Verification, validation & testing'), ('CONF', 'Conformity assessment, declaration & marking'),
        ('INFO', 'Information for use, marking, warnings'), ('PMM', 'Post-market monitoring'),
        ('INC', 'Incidents & corrective action'), ('CHG', 'Learning, change & modification management'),
        # cross-cutting
        ('QMS', 'Quality management'), ('TD', 'Technical documentation'), ('TOOL', 'AI-based development tools')]],
    'PHASE': [(k, l, '', '', '') for k, l in [
        ('CONCEPT', 'Concept & classification'), ('REQ', 'Requirements & ODD'), ('DATA', 'Data'),
        ('DEV', 'Design & development'), ('VV', 'Verification & validation'),
        ('DEPLOY', 'Deployment & operation'), ('POST', 'Post-market')]],
    'YN': [('YES', 'yes', '', '', 'Applies to the product'), ('NO', 'no', '', '', 'Does not apply to the product')],
    'YNT': [('YES', 'yes', '', '', 'Applies to the product'), ('NO', 'no', '', '', 'Does not apply to the product'),
            ('TBD', 'tbd', '', '', 'Not yet determined: rules that need the tag stay undetermined, and their check '
                                   'items are proposed as Applicable, assessor to confirm')],
    'ZACOV': [('COVERED', 'Covered', '', '', ''), ('PARTIAL', 'Partially covered', '', '', '')],
    'CORRBASIS': [('ZA', 'Annex ZA', '', '', 'Claim in a harmonised standard; needs OJ citation'),
                  ('LEGAL', 'Legal bridge', '', '', 'Claim made by law, e.g. MR Art 20(10)')],
    'DECTYPE': [(k, l, '', '', '') for k, l in [
        ('MERGE', 'Merge'), ('SPLIT', 'Split'), ('DERIVED', 'Derived SR'), ('LINK', 'Link type'),
        ('REFINE', 'Refinement'), ('CATNA', 'Catalogue N/A'), ('CONFLICT', 'Conflict resolution'),
        ('CRITERION', 'Acceptance criterion'), ('SCOPE', 'Ingestion scope'), ('OTHER', 'Other')]],
    'USECASE': [('UC1A', 'UC1a', '', '', 'Regulation, legal requirements'),
                ('UC1B', 'UC1b', '', '', 'Regulation via harmonised standards'),
                ('UC2', 'UC2', '', '', 'Specific standard'), ('UC2G', 'UC2-G', '', '', 'Guidance / TR')],
    'EVTYPE': [(k, l, '', '', '') for k, l in [
        ('ODD', 'ODD specification'), ('HARA', 'Risk assessment / HARA'),
        ('SRS', 'Safety requirements specification'), ('ARCH', 'Architecture description'),
        ('DMP', 'Data management plan'), ('DATASHEET', 'Data set documentation'),
        ('MODELDOC', 'Model documentation'), ('VVPLAN', 'V&V plan'), ('VVREP', 'V&V / test report'),
        ('FMEA', 'FMEA / FTA'), ('IFU', 'Instructions for use'), ('TD', 'Technical documentation'),
        ('QMS', 'QMS procedure'), ('PMM', 'PMM plan / records'), ('INC', 'Incident procedure / records'),
        ('CERT', 'Certificate / DoC'), ('OTHER', 'Other')]],
    'EVKIND': [('FILE', 'File', '', '', 'Imported into the evidence store (hash, media type, size, file name)'),
               ('LINK', 'Link', '', '', "URL into the client's document system"),
               ('REF', 'Reference', '', '', 'Document identified but not accessible to the tool (e.g. seen on site)')],
    'FSTATUS': [('OPEN', 'Open', 'FFC7CE', '', 'Raised; required action not yet met'),
                ('PROPOSED', 'Remediation proposed', 'FFEB9C', '', 'Assessee has proposed a remediation'),
                ('CLOSED', 'Closed', 'C6EFCE', '', 'Remediation verified by the assessor')],
    'AICAT': [
        ('A5', 'A5', '', '', 'Safety component with self-evolving behaviour (MR Annex I Part A item 5)'),
        ('A6', 'A6', '', '', 'Machinery with embedded self-evolving safety system (Part A item 6)'),
        ('B15', 'B15', '', '', 'AI-based protective device detecting persons, not self-evolving (Part B 15)'),
        ('B17', 'B17', '', '', 'AI-based logic unit for safety functions, not self-evolving (Part B 17)'),
        ('SC', 'SC', '', '', 'Other AI safety component (Annex II, MR Art 3(3), AIA Art 6(1b))'),
        ('NSF', 'NSF', '', '', 'AI not a safety function (AIA Art 6(1a))'),
        ('NSF_SE', 'NSF-SE', '', '', 'AI not a safety function, self-evolving')],
    'LEARNING': [('STATIC', 'static', '', '', 'Trained before it is placed on the market; does not learn in operation'),
                 ('DYNAMIC', 'dynamic', '', '', 'Keeps learning or adapting in operation (online or continual learning)')],
    # scales defined by a standard: the standard and clause only, never its definitions (#27)
    'USAGELVL': [(k, k, '', '', f'Usage level {k} of ISO/IEC TR 5469, 6.2') for k in ['A1', 'A2', 'B1', 'B2', 'C', 'D']],
    'TECHCLASS': [(k, k, '', '', f'AI technology class {k} of ISO/IEC TR 5469, 6.2') for k in ['I', 'II', 'III']],
    'PL': [(k.upper(), k, '', '', f'Performance level {k} of ISO 13849-1') for k in ['a', 'b', 'c', 'd', 'e']],
    'SIL': [(f'S{k}', str(k), '', '', f'Safety integrity level {k} of IEC 62061 / IEC 61508') for k in [1, 2, 3]],
    'AISC': [(f'S{k}', str(k), '', '', f'Systematic capability {k} on the scale of the AI standard applied')
             for k in [1, 2, 3]],
    'PRODTYPE': [('MACH', 'machinery', '', '', 'Machinery (MR Art 3(1))'),
                 ('RELPROD', 'related-product', '', '', 'Related product (MR Art 2(1)(a)-(e)): interchangeable equipment, safety '
                                                        'component, lifting accessory, chains/ropes/webbing, removable '
                                                        'mechanical transmission device'),
                 ('PCM', 'PCM', '', '', 'Partly completed machinery (MR Art 3(10))')],
    'CONFMOD': [('A', 'A', '', '', 'Internal production control (MR Annex VI)'),
                ('B_C', 'B+C', '', '', 'EU type-examination + conformity to type based on internal production control '
                                       '(MR Annexes VII + VIII)'),
                ('H', 'H', '', '', 'Conformity based on full quality assurance (MR Annex IX)'),
                ('G', 'G', '', '', 'Conformity based on unit verification (MR Annex X)')],
    'ORGSIZE': [('SME', 'SME', '', '', 'Small or medium-sized enterprise (Commission Recommendation 2003/361/EC)'),
                ('SMC', 'SMC', '', '', 'Small mid-cap enterprise: larger than an SME, within the limits Union law sets '
                                       'for small mid-caps'),
                ('LARGE', 'Large', '', '', 'Neither an SME nor a small mid-cap')],
    # scoping tags: key = name-safe id, label = tag as used in rules, attribute = value list, description = group | text
    'TAG': [
        ('AI_CAT', 'AI.cat', '', 'AICAT', 'AI system category | Which category does the AI system fall into? One list '
         'that combines the classification under the Machinery Regulation with the AI\'s role: decided by whether the '
         'AI performs a safety function, as what kind of product it is placed on the market, and whether its '
         'behaviour evolves in operation'),
        ('AI_LEARNING', 'AI.learning', '', 'LEARNING', 'AI system category | Does the AI system keep learning after it '
         'has been placed on the market? Decided by the training concept in the model documentation'),
        ('AI_RL', 'AI.rl', '', 'YN', 'AI system category | Is the model trained by reinforcement learning, or by another '
         'method that optimises against a reward? Decided by the training method (TR 5469 8.4.3)'),
        ('AIA_HR', 'AIA.high_risk_6_1', '', 'YNT', 'AIA classification | Is the AI system high-risk under AI Act '
         'Art 6(1): a safety component of a product under the Machinery Regulation, or such a product itself, where '
         'the product needs a third-party conformity assessment? Follows from AI.cat and the conformity route; tbd '
         'while either is open'),
        ('AI_USAGE', 'AI.usage_level', '', 'USAGELVL', 'AI classification | At which usage level is the AI technology '
         'used (TR 5469 6.2)? Decided by the role of the AI technology in the safety-related function; the project '
         'value is that of the AI system as a whole, the technology elements are classified on their TE objects'),
        ('AI_TECHCLASS', 'AI.tech_class', '', 'TECHCLASS', 'AI classification | Which AI technology class applies '
         '(TR 5469 6.2)? Decided by the AI technology used; the project value is that of the AI system as a whole, the '
         'technology elements are classified on their TE objects'),
        ('INT_PL', 'INT.PL', '', 'PL', 'Integrity level | Which performance level does the risk assessment require of '
         'the safety functions the AI system takes part in (ISO 13849-1)? The highest where they differ; empty where '
         'the integrity is set as a SIL'),
        ('INT_SIL', 'INT.SIL', '', 'SIL', 'Integrity level | Which safety integrity level does the risk assessment '
         'require of the safety functions the AI system takes part in (IEC 62061 / IEC 61508)? The highest where '
         'they differ; empty where the integrity is set as a PL'),
        ('INT_AISC', 'INT.AISC', '', 'AISC', 'Integrity level | Which systematic capability is required of the AI part, '
         'on the scale of the AI standard applied? Decided by the integrity level required of the safety function, '
         'as that standard allocates it'),
        ('SYS_CTRL', 'sys.control_system', '', 'YN', 'System type | Is the AI system, or is it part of, a '
         'safety-related part of a control system, such as a logic unit that processes safety signals? Yes when an '
         'output of the AI system is used to perform a safety function'),
        ('SYS_PROT', 'sys.protective_device', '', 'YN', 'System type | Is the AI system, or is it part of, a '
         'protective device that detects persons or obstacles, such as electro-sensitive protective equipment (ESPE)?'),
        ('SYS_GUARD', 'sys.guard_interlock', '', 'YN', 'System type | Is the AI system, or is it part of, a guard or '
         'an interlocking device that keeps persons out of a hazard zone?'),
        ('SYS_REMOTE', 'sys.remote_control', '', 'YN', 'System type | Is the machine controlled remotely through the '
         'AI system, or does the AI system take part in its remote control?'),
        ('SYS_WIRELESS', 'sys.wireless_control', '', 'YN', 'System type | Does the AI system send or receive control '
         'signals wirelessly, or take part in a wireless control?'),
        ('SYS_SUPERV', 'sys.supervisory_function', '', 'YN', 'System type | Is the AI system, or is it part of, the '
         'supervisory function of autonomous mobile machinery (MR Annex III 3.2.4)?'),
        ('SYS_HMI', 'sys.hmi', '', 'YN', 'System type | Does the AI system inform operators or interact with them, '
         'for example through displays, warnings or controls?'),
        ('FEAT_MOBILE', 'feat.mobile', '', 'YN', 'Machine feature | Is the machine mobile: does it move while working, '
         'or between places of work, under its own power (MR Annex III ch. 3)?'),
        ('FEAT_AMM', 'feat.autonomous_mobile', '', 'YN', 'Machine feature | Is the machine autonomous mobile '
         'machinery: does it move and work without a driver on board steering it (MR Annex III ch. 3)?'),
        ('FEAT_LIFT', 'feat.lifting', '', 'YN', 'Machine feature | Does the machine lift loads (MR Annex III ch. 4)?'),
        ('FEAT_LIFTP', 'feat.lifting_persons', '', 'YN', 'Machine feature | Does the machine lift or move persons '
         '(MR Annex III ch. 6)?'),
        ('PROD_TYPE', 'prod.type', '', 'PRODTYPE', 'Product | As which type of product under the Machinery Regulation '
         'is the product placed on the market: machinery, a related product or partly completed machinery (PCM)? '
         'An AI-based safety component placed on the market on its own is a related product'),
        ('CONF_MODULE', 'conf.module', '', 'CONFMOD', 'Conformity assessment | Which conformity assessment module has '
         'the manufacturer chosen under MR Art 25: A, B+C, H or G? Whether it is permitted for the product\'s '
         'category is checked as an acceptance criterion, not here'),
        ('IFU_DIGITAL', 'ifu.digital', '', 'YN', 'Information for use | Are the instructions for use supplied in '
         'digital form (MR Art 10(7))?'),
        ('USE_NONPRO', 'use.non_professional', '', 'YN', 'Information for use | Is the product intended for '
         'non-professional users, or can it reasonably be expected to be used by them (MR Art 10(7))?'),
        ('DEV_AI_TOOLS', 'dev.ai_tools', '', 'YN', 'Development | Did the manufacturer use AI-based software tools to '
         'develop the safety-related product, for example to generate code, data labels or tests (TS 22440-1 '
         'Annex C)?'),
        ('DEV_VIRTUAL_TESTING', 'dev.virtual_testing', '', 'YN', 'Development | Does the safety argument rely on results '
         'of virtual testing: simulation, a digital twin, model-, software- or hardware-in-the-loop (TR 5469 9.4.2)?'),
        ('ORG_SIZE', 'org.size', '', 'ORGSIZE', 'Organisation | How large is the manufacturer? Decides where the law '
         'allows proportionate measures for smaller enterprises'),
        ('SCOPE_FR', 'scope.FR', '', 'YN', 'Scope option | Does the assessment include the requirements that protect '
         'fundamental rights? Agreed with the client, not a property of the product; no unless agreed'),
    ],
}

class VocabRef:
    """Marker in a field's metadata naming the register list the field is bound to."""
    def __init__(self, lst):
        self.lst = lst

    def __repr__(self):
        return f'VocabRef({self.lst!r})'


def keys(lst):
    return [e[0] for e in DEFAULT[lst]]


def labels(lst):
    return [e[1] for e in DEFAULT[lst]]


def label_of(lst, key):
    for e in DEFAULT[lst]:
        if e[0] == key:
            return e[1]
    raise KeyError((lst, key))


def key_of(lst, label):
    for e in DEFAULT[lst]:
        if e[1] == label:
            return e[0]
    raise KeyError((lst, label))


def attr_of(lst, key):
    for e in DEFAULT[lst]:
        if e[0] == key:
            return e[3]
    raise KeyError((lst, key))


def Vocab(lst):
    """str type restricted to the keys of register list `lst` (validated, and an enum in the JSON Schema)."""
    allowed = keys(lst)

    def check(v):
        if v not in allowed:
            raise ValueError(f'{v!r} is not a key of register list {lst} {allowed}')
        return v
    return Annotated[str, AfterValidator(check), WithJsonSchema({'type': 'string', 'enum': allowed,
                                                                 'description': f'Key of register list {lst}'}),
                     VocabRef(lst)]
