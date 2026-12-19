"""Build a public correspondent index without changing the source descriptions."""
from collections import defaultdict
import json
from pathlib import Path
import re

PROFILES = Path(__file__).with_name('cmu_people.json')

# Joint names and compound titles in the public role fields. Only count the
# primary exchange of a catalogue record, never an enclosure or quoted reply.
JOINT = {
    'andrew carnegie and louise carnegie': ['Andrew Carnegie', 'Louise Carnegie'],
    'andrew carnegie and louise w. carnegie': ['Andrew Carnegie', 'Louise Carnegie'],
    'mr. and mrs. andrew carnegie': ['Andrew Carnegie', 'Louise Carnegie'],
    'george a. macbeth, henry k. porter and james f. hudson': ['George A. Macbeth', 'Henry K. Porter', 'James F. Hudson'],
    'lewis h. steiner and enoch pratt': ['Lewis H. Steiner', 'Enoch Pratt'],
    'wm. mcconway, john a. brashear, w.l. scaife, w.a. magee':
        ['William McConway', 'John A. Brashear', 'W.L. Scaife', 'W.A. Magee'],
    'j.a. cyphers, w.d. forsyth, j.g. schuler, m.c. cable, f.j. halferty. g.w. barclay':
        ['J.A. Cyphers', 'W.D. Forsyth', 'J.G. Schuler', 'M.C. Cable', 'F.J. Halferty', 'G.W. Barclay'],
    'thomas n. boyle and samuel w. hill': ['Thomas N. Boyle', 'Samuel W. Hill'],
    'thomas n. boyle and charles f. mckenna': ['Thomas N. Boyle', 'Charles F. McKenna'],
    'mr. and mrs. church': ['Samuel H. Church', 'Bertha Jean Church'],
    'mr. and mrs. samuel h. church': ['Samuel H. Church', 'Bertha Jean Church'],
    'colonel and mrs. s.h. church': ['Samuel H. Church', 'Bertha Jean Church'],
    'samuel harden and bertha jean church': ['Samuel H. Church', 'Bertha Jean Church'],
    'e.w. ferguson, w.a. magee, and j.f. hudson of the building committee':
        ['E.W. Ferguson', 'W.A. Magee', 'J.F. Hudson'],
    'a. herrera and a. del rio': ['A. Herrera', 'A. Del Rio'],
}
SPECIAL = {
    'the director of fine arts to james bertram': 'James Bertram',
    'the u.s.,  to andrew carnegie': 'Andrew Carnegie',
    'w.j. holland to andrew': 'W.J. Holland',
    'job for roosevelt?;  (s.h. church': 'S.H. Church',
    '"secretary" [i.e., john a. poynton]': 'John A. Poynton',
    '""s.a. lafine quevubo"" (i.e., s.a. lafone quevado)': 'S.A. Lafone Quevedo',
    'carnegie-museum in pittsburgh. u. s. a. (direktor holland)': 'W.J. Holland',
    'coggshall c/o douglass': 'Coggshall',
}
NON_PERSON = re.compile(
    r'&|\b(?:secretary|president|unknown|unidentified|director|bank|museum|trust|agent[s]|'
    r'institut(?:e|ion)|insurance|office|commission|library|trustees|ambassador|consul|department|'
    r'co|company|railroad|rr|railway|line|lloyds|fund|times|herald|press|receiver|treasurer|mayor|'
    r'auditor|excellency|editor|telegram|gentlemen|himself|dear|friend|colleague|file|letter|'
    r'notice|list|envelope|resolution|citizens|sub-contractors|ge(?:ne|né)rale|petition|public)\b|'
    r'^(?:the |individuals |prepaid |knox and reed|alden and harlow|chicago burlington|register |city of |'
    r'note from mvlb|response of )', re.I)


def labels(raw, node):
    label = raw.strip()
    if label.startswith('Somers, Fitler'):
        return []
    if label == 'E. Mayor des Planches':
        return [label]
    label = re.sub(r' \(B&O(?: System| RR)?\)$', '', label)
    if label.lower() in JOINT:
        return JOINT[label.lower()]
    label = SPECIAL.get(label.lower(), label)
    if label.startswith('Response of Andrew Carnegie written in pencil on'):
        return ['William N. Frew']
    if label.startswith('C.H.C (i.e.'):
        return ['Samuel Harden Church']
    if label.startswith('My Dear Friend ') and 'Church' in label:
        return ['Samuel Harden Church']
    if label.startswith('Mr. Carnegie,'):
        return ['Andrew Carnegie']
    if label == 'A. Herrera' and str(node) in {'86816', '87153'}:
        return ['Herrera Ducloux']
    label = re.sub(r'^(?:Note from |Letters from |Mayor |President |Senator |Judge )', '', label)
    label = re.split(r';|,(?!\s*Jr\b)', label, maxsplit=1)[0]
    label = re.sub(r'\((?:copy(?: \d)?|draft|typescript|manuscript|letterhead copy|incomplete|\?)\s*\)', '', label, flags=re.I)
    label = re.sub(r'\s+et\.? al\.?$', '', label).strip(' ,')
    label = re.sub(r'[\[\]()"]', '', label).strip()
    label = re.sub(r'^(?:Dr|Doctor|Prof\. Dr|Herrn Dr|Col|Colonel|Miss)\.?\s+', '', label)
    if not re.search(r'[^\W\d_]', label) or NON_PERSON.search(label):
        return []
    return [label]


def key(label):
    return re.sub(r'[\s.]', '', label.casefold())


def display(label):
    if label.endswith(', Jr.'):
        return display(label[:-5]) + ', Jr.'
    if label.endswith(' illegible'):
        return label[:-10] + ' [illegible]'
    given, _, family = label.rpartition(' ')
    return f'{family}, {given}' if given else label


def build_people(rows, filters):
    """Build profiles, per-role browse filters and letter header links together."""
    profiles = json.loads(PROFILES.read_bytes())
    names = {}
    for name, profile in profiles.items():
        for variant in profile['aliases']:
            old = names.setdefault(key(variant), name)
            if old != name:
                raise ValueError(f'Ambiguous correspondent alias: {variant}')
    people = {}
    correspondents = filters['correspondents'] = {}
    examples = defaultdict(list)
    headers = []
    for position in filters['orders']['Oldest first']:
        row = rows[position]
        # A partial rebuild can reuse browse rows from an older release.
        row.pop('bios', None)
        numbers = filters['numbers'][position]
        # Bit 2 marks a telegram, included in the broader browse category.
        letter = filters['types'][numbers[1]] == 'letters' and not numbers[6] & 4
        group = row['collection']
        roles = []
        for field in ('sender', 'recipient'):
            raw = row.get(field) or ''
            roles.append({names.get(key(v), display(v)): v for v in labels(raw, row.get('node'))})
        if row.get('sender') and row.get('recipient'):
            headers.append((row, roles))
        for side, role in enumerate(roles):
            for name, variant in role.items():
                if name not in people:
                    people[name] = dict(name=name, groups={}, **profiles.get(name, {}))
                    correspondents[name] = [[], []]
                # Use the same aliases and joint signatures for counts and results.
                # Keep all document types so readers can change the type filter.
                correspondents[name][side].append(position)
                person = people[name]
                stats = person['groups'].setdefault(group, dict(sent=0, received=0, uncertain=0))
                if letter:
                    stats[('sent', 'received')[side]] += 1
                raw = row[('sender', 'recipient')[side]]
                uncertain = '(?)' in raw or '[' in raw
                stats['uncertain'] += int(uncertain)
                partner = next(iter(roles[1-side]), '')
                priority = (not letter, uncertain, not row.get('date'), not partner)
                examples[name, group].append((priority, row['date'], row['id'], side, partner, variant))
    for (name, group), items in examples.items():
        stats = people[name]['groups'][group]
        # Prefer dated letters with a named counterpart. Keep archival links
        # even if the only match is a telegram or another kind of record.
        _, date, identifier, side, partner, variant = min(items, key=lambda item: item[0])
        stats.update(id=identifier, date=date, label=variant)
        if not people[name].get('bio'):
            stats.update(side=side, partner=partner)
            years = sorted({m[0] for item in items if (m := re.search(r'\b\d{4}\b', item[1]))})
            if years:
                stats['years'] = [years[0], years[-1]]
    profiles_by_name = sorted(people.values(), key=lambda p: p['name'])
    positions = {p['name']: i for i, p in enumerate(profiles_by_name) if p.get('bio')}
    for row, roles in headers:
        bios = [[positions[name] for name in role if name in positions] for role in roles]
        if any(bios):
            row['bios'] = bios
    return profiles_by_name
