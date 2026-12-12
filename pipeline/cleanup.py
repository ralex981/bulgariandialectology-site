"""Data clean-up applied while building (the Drupal database itself is never changed).

Every change is listed in build/cleanup-report.csv so it can be reviewed.

  1. Empty lines: line records that belong to no text (mostly blank shells titled ": ").
     They cannot be reached from any text page, so they are left out of the site.
  2. Test content: the "New location" placeholder, a phrase titled "test", and two test PDF uploads.
  3. Broken URL aliases: about 1,100 lines (and 3 news items) got URLs like
     locations/[field_location_reference-title-raw]/[field_text_number-raw]-4 because of an old
     Pathauto misconfiguration. They get clean URLs in the site's normal pattern; the old URLs keep
     working as redirects.
  4. Aliases that differ only by letter case (which clash on Mac/Windows disks) get a suffix.
  5. Tokens that no line uses are left out (Ronelle's decision; KEEP_ORPHAN_TOKENS=1 keeps them).
  6. Pages removed on request (Screenshots, Updates) and three PDF links repaired.
  7. Lexemes split where one record held two words (трън 'thorn' / Трън the town).
  8. Seven lexemes in Latin script/English (close, drug, ...) removed (Ronelle, round 4).
  9. Village names with H spelled with X (Xuxla, Xvojna, Malevo/Xsk, Stančov Xan) everywhere except
     glosses and English translations (Ronelle and Vlado, round 4). URLs are unchanged.
 11. Text normalized: every accented letter stored one way (Unicode NFC), and the plain apostrophe '
     written as ’ in transcriptions, so equal forms look and search the same (Ronelle, round 5).
 10. Duplicate tokens (same form, accents and every tag) merged into one; the merged tokens' URLs
     redirect to the one kept (Ronelle, round 4). Differences only in Unicode encoding or spacing count
     as the same.
 12. Vlado's round-6 edits (through Ronnie): the lexical trait "loan translation" removed (no lexeme
     used it); the aspect value I/P removed from the Aspect options and from the two tokens tagged
     with it; "(unexpected)" dropped from the trait "masculine plural -/e/" (its URL is unchanged);
     the token t’ičә̥ɤškɤ̀tɤ tagged ger under Verb-form.
 13. Round 7 (Ronnie and Vlado): "(unexpected)" also dropped from the trait "masculine plural -/je/"
     (-/ove/ keeps it); on How to Use the Site, English and Bulgarian, the I/P line is removed from
     the Aspect key, and "(unexpected)" / "(неочаквано)" is dropped for the plurals -/e/ (feminine
     and masculine) and masculine -/je/.
"""
import csv, os, re, unicodedata

TEST_NODE_TITLES = {('location', 'New location'), ('phrase', 'test')}
# pages Ronelle asked to remove (Site Information > Screenshots, Site Information > Updates)
REMOVED_PAGES = {32659: 'Screenshots', 66429: 'Future plans'}
# links to files that exist under a different name or path
LINK_FIXES = {
    '/sites/default/files/Strandzha.Cyr.pdf': '/sites/default/files/Strandzha.Cyr_.pdf',
    '/sites/default/files/vidinlom.pdf': '/sites/default/files/VidinLomCyr.pdf',
    '/file/Alexander.2021.Shumen.pdf': '/sites/default/files/Alexander.2021.Shumen.pdf',
}
TEST_FILES = {'test.pdf', 'cammerontestupload.pdf'}
# lexemes that mix two words: (lexeme nid, gloss of the tokens to move) -> title of the new lexeme
# трън "thorn" vs the town name Трън (Ronelle, round 3)
LEXEME_SPLITS = {(87000, 'Trŭn'): ('Трън', 'lexicon/lexemes/трън-town')}
SPLIT_NID = 9_000_000      # new lexemes get nids above anything Drupal used
# lexemes entered in Latin script / English by mistake (Ronelle, round 4)
REMOVED_LEXEMES = {94089: 'close', 76005: 'drug', 86991: 'horn', 86885: 'lambswool', 86311: 'әhә',
                   90765: 'wipe.out', 75128: 'zveno'}
# names spelled with X instead of H; not applied to glosses or translations
NAME_FIXES = [('Huhla', 'Xuxla'), ('Hvojna', 'Xvojna'), ('Hsk', 'Xsk'), ('Stančov Han', 'Stančov Xan'),
              ('Černovrŭh', 'Černovrŭx')]
# village codes in the location descriptions: (H), (SH), H2: 105, SH1: 9, H1 = Xvojna 1  ->  X, SX
CODE_RE = re.compile(r'(?<![\w/])(S?)H(?=\)|\d)')
# transcription fields where ' is the palatalization mark (always right after a letter) -> ’
APOSTROPHE_FIELDS = {'token': ('title', 'token'), 'line': ('full_line', 'cyrillic_full_line'),
                     'phrase': ('title',), 'linguistic_trait': ('title',)}
# tokens to attach to a lexeme (token nid -> lexeme nid)
TOKEN_LEXEME = {86919: 10480}      # rògovete -> рог (its lexeme "horn" was removed)
# list of lexical-variation headwords on How to Use the Site (node 57915): (old HTML, new HTML)
HOWTO_FIXES = [('*довеждам&nbsp;&nbsp; "bring [someone]"<br />\r\n', ''),
               ('кумица&nbsp; &nbsp;"godmother"', 'кума&nbsp; &nbsp;"godmother"'),
               ('*стъпя&nbsp; &nbsp; "step" [v]', '*стъпвам&nbsp; &nbsp; "step" [v]')]
# round 6 (Vlado): taxonomy terms removed, terms renamed, list values removed, tags added to tokens
REMOVED_TERMS = {737: 'loan translation'}
TERM_RENAMES = {382: ('masculine plural -/e/ (unexpected)', 'masculine plural -/e/'),
                379: ('masculine plural -/je/ (unexpected)', 'masculine plural -/je/')}   # round 7
# round 7: How to Use the Site, English (57915) and Bulgarian (94500): page nid -> [(old HTML, new HTML)]
PAGE_FIXES = {
    57915: [('\r\n\t<li><em>I/P</em> –&nbsp;biaspectual</li>', ''),
            ('masculine plural -/e/ (unexpected)</li>', 'masculine plural -/e/</li>'),
            ('masculine plural -/je/ (unexpected)</li>', 'masculine plural -/je/</li>')],
    94500: [('\r\n\t<li><em>I/P</em>&nbsp;–&nbsp;двувидов<br />\r\n\t&nbsp;</li>', ''),
            ('окончание -/е/ за женски род (неочаквано)</li>', 'окончание -/е/ за женски род</li>'),
            ('masculine plural -/e/ (unexpected)</li>', 'masculine plural -/e/</li>'),
            ('окончание -/е/ за мъжки род (неочаквано)</li>', 'окончание -/е/ за мъжки род</li>'),
            ('masculine plural -/je/ (unexpected)</li>', 'masculine plural -/je/</li>'),
            ('окончание -/йе/ за мъжки род (неочаквано)</li>', 'окончание -/йе/ за мъжки род</li>')],
}
REMOVED_VALUES = {'aspect': ['I/P']}
TOKEN_TAGS = {57493: {'tense': 'ger'}}     # t’ičә̥ɤškɤ̀tɤ: Verb-form ger
NAME_FIX_SKIP_FIELDS = {'translation', 'meaning'}


def _name_re():
    alts = []
    for old, new in NAME_FIXES:
        for form in {unicodedata.normalize('NFC', old), unicodedata.normalize('NFD', old)}:
            alts.append((re.compile(r'(?<!\w)' + re.escape(form) + r'(?!\w)'), new))
    return alts


NAME_RES = _name_re()


def fix_names(s):
    """Apply NAME_FIXES to text, leaving HTML tags (and so link targets) alone."""
    if not s or not any(old[:3] in s or unicodedata.normalize('NFD', old)[:3] in s for old, _ in NAME_FIXES):
        return s
    parts = re.split(r'(<[^>]*>)', s)
    for i in range(0, len(parts), 2):
        for rx, new in NAME_RES:
            parts[i] = rx.sub(new, parts[i])
    return ''.join(parts)


def token_signature(t):
    """Everything that identifies a token: its form and every field, compared after Unicode
    normalization and with runs of spaces collapsed."""
    def n(v):
        return ' '.join(unicodedata.normalize('NFC', str(v)).split())
    sig = [n(t.title)]
    for f in sorted(t.f):
        vals = sorted(n(v) for v in t.f[f] if v not in ('', None))
        if vals:
            sig.append((f, tuple(vals)))
    return tuple(sig)


def fold(alias):
    """Key under which two URLs land on the same file on a Mac or Windows disk
    (letter case and Unicode composition are both ignored there)."""
    return unicodedata.normalize('NFD', alias).casefold()


def slug(s):
    """Approximation of Pathauto's cleaning: lower case, punctuation removed, spaces to hyphens."""
    s = s.lower()
    s = re.sub(r"[^\w\s-]", '', s)
    s = re.sub(r'[\s_]+', '-', s).strip('-')
    return re.sub(r'-{2,}', '-', s)


def apply(c, report_path=None, drop_orphan_tokens=None):
    if drop_orphan_tokens is None:      # Ronelle: leave out tokens no line uses (KEEP_ORPHAN_TOKENS=1 keeps them)
        drop_orphan_tokens = os.environ.get('KEEP_ORPHAN_TOKENS') != '1'
    rows = []

    def drop(n, why):
        if n.status:
            n.status = 0
            rows.append(['removed', n.type, n.nid, n.title, n.alias, why])

    # 11. one Unicode form for every accented letter; ’ for the apostrophe in transcriptions
    n_apos = 0
    for n in c.nodes.values():
        n.title = unicodedata.normalize('NFC', n.title)
        for f, vals in n.f.items():
            for i, v in enumerate(vals):
                if isinstance(v, str):
                    vals[i] = unicodedata.normalize('NFC', v)
        for f in APOSTROPHE_FIELDS.get(n.type, ()):
            if f == 'title':
                if "'" in n.title:
                    n.title = n.title.replace("'", '’'); n_apos += 1
            else:
                for i, v in enumerate(n.f.get(f, [])):
                    if isinstance(v, str) and "'" in v:
                        n.f[f][i] = v.replace("'", '’'); n_apos += 1
    for t in c.terms.values():
        t.name = unicodedata.normalize('NFC', t.name)
    rows.append(['normalized', 'text', '', "' -> ’", '', f"{n_apos} transcriptions used ' for the apostrophe"])
    page = c.nodes.get(57915)
    if page is not None and page.get('body'):
        b = page.f['body'][0]
        for old, new in HOWTO_FIXES:
            if old in b:
                b = b.replace(old, new)
                rows.append(['edited', 'page', 57915, page.title, page.alias, f'lexical variation list: {old[:20]} -> {new[:20] or "(deleted)"}'])
        page.f['body'][0] = b

    # 12. Vlado's round-6 edits
    for tid, name in REMOVED_TERMS.items():
        t = c.terms.get(tid)
        if t is None or t.name != name:
            continue
        users = [n.nid for n in c.nodes.values() if tid in n.all('lexical_traits')]
        if users:
            raise ValueError(f'term {name!r} is still used by {users}')
        for p in t.parents:
            c.terms[p].children.remove(tid)
        del c.terms[tid]
        rows.append(['removed', 'term', tid, name, t.alias, 'Vlado, round 6'])
    for tid, (old, new) in TERM_RENAMES.items():
        t = c.terms.get(tid)
        if t is not None and t.name == old:
            t.name = new
            rows.append(['renamed', 'term', tid, new, t.alias, f'was "{old}" (Vlado, rounds 6-7)'])
    for field, values in REMOVED_VALUES.items():
        for v in values:
            c.allowed.get(field, {}).pop(v, None)
            for n in c.nodes.values():
                if v in n.f.get(field, []):
                    n.f[field] = [x for x in n.f[field] if x != v]
                    rows.append(['tag removed', n.type, n.nid, n.title, n.alias, f'{field} {v} (Vlado, round 6)'])
    for nid, tags in TOKEN_TAGS.items():
        n = c.nodes.get(nid)
        if n is None:
            continue
        for field, v in tags.items():
            if v not in n.f.get(field, []):
                n.f.setdefault(field, []).append(v)
                rows.append(['tag added', n.type, nid, n.title, n.alias, f'{field} {v} (Vlado, round 6)'])

    # 13. round 7: How to Use the Site pages
    for nid, fixes in PAGE_FIXES.items():
        page = c.nodes.get(nid)
        if page is None or not page.get('body'):
            continue
        b = page.f['body'][0]
        for old, new in fixes:
            if b.count(old) != 1:
                print(f'cleanup: page {nid}: expected one {old[:40]!r}, found {b.count(old)}; not changed')
                continue
            b = b.replace(old, new)
            rows.append(['edited', 'page', nid, page.title, page.alias, f'{old.strip()[:40]} -> {new[:40] or "(deleted)"} (round 7)'])
        page.f['body'][0] = b

    # 1. lines that belong to no text
    for n in list(c.nodes.values()):
        if n.type == 'line' and n.status and not n.get('text_reference'):
            has = 'has text content, review' if (n.get('full_line') or n.get('translation')) else 'empty'
            drop(n, f'line not attached to any text ({has})')

    # 2. test content
    for n in c.nodes.values():
        if (n.type, n.title) in TEST_NODE_TITLES:
            drop(n, 'test/placeholder record')
    for nid, title in REMOVED_PAGES.items():
        n = c.nodes.get(nid)
        if n is not None and n.title == title:
            drop(n, 'page removed at Ronelle\'s request')
    for n in c.nodes.values():               # repair links to misnamed files
        for f, vals in n.f.items():
            for i, v in enumerate(vals):
                if isinstance(v, str) and ('.pdf' in v):
                    w = v
                    for old, new in LINK_FIXES.items():
                        w = w.replace('bulgariandialectology.org' + old, 'bulgariandialectology.org' + new)
                    if w != v:
                        vals[i] = w
                        rows.append(['fixed link', n.type, n.nid, n.title, n.alias, 'PDF link pointed at a missing file'])
    # pages whose Drupal title is a file-style placeholder (How_to_use_the_site.Bulgarian) take the title of
    # the menu item that links to them (Как се използва сайтът)
    for r in c.db.execute("select link_path, link_title from menu_links where menu_name='main-menu' and hidden=0"):
        path = re.sub(r'^https?://(www\.)?bulgariandialectology\.org/', '', r['link_path'])
        nid = int(path.split('/')[1]) if path.startswith('node/') and path.split('/')[1].isdigit() else \
            next((int(src.split('/')[1]) for src, al in c.alias_of.items() if al == path and src.startswith('node/')), None)
        n = c.nodes.get(nid) if nid else None
        if n is not None and n.status and re.fullmatch(r'[\w.]+', n.title) and '_' in n.title:
            rows.append(['new title', n.type, n.nid, r['link_title'], n.alias, f'was {n.title}'])
            n.title = r['link_title']
    # lexemes split in two
    from model import Node
    for i, ((lx, gloss), (title, alias)) in enumerate(LEXEME_SPLITS.items()):
        old = c.nodes.get(lx)
        moved = [t for t in c.nodes.values() if t.type == 'token' and t.get('lexeme') == lx and t.get('meaning') == gloss]
        if old is None or not moved:
            continue
        new = Node(SPLIT_NID + i, 'lexeme', title, 1, old.created, old.changed)
        new.alias = alias
        c.nodes[new.nid] = new
        c.alias_of[f'node/{new.nid}'] = alias
        for t in moved:
            t.f['lexeme'] = [new.nid]
        rows.append(['new lexeme', 'lexeme', new.nid, title, alias,
                     f'{len(moved)} token(s) glossed "{gloss}" moved from {old.title} ({lx})'])
    # Latin-script lexemes
    for nid, title in REMOVED_LEXEMES.items():
        n = c.nodes.get(nid)
        if n is not None and n.type == 'lexeme' and n.title.strip() == title:
            drop(n, 'lexeme in Latin script, removed at Ronelle\'s request')
            for t in c.nodes.values():
                if t.type == 'token' and t.get('lexeme') == nid:
                    t.f['lexeme'] = []
                    rows.append(['lexeme cleared', 'token', t.nid, t.title, t.alias, f'its lexeme "{title}" was removed'])

    for tok, lx in TOKEN_LEXEME.items():
        if tok in c.nodes and lx in c.nodes:
            c.nodes[tok].f['lexeme'] = [lx]
            rows.append(['lexeme set', 'token', tok, c.nodes[tok].title, c.nodes[tok].alias, f'now under {c.nodes[lx].title}'])

    # H -> X in names
    n_names = 0
    for n in c.nodes.values():
        if n.status and n.type == 'location':
            for i, v in enumerate(n.f.get('body', [])):
                if isinstance(v, str):
                    parts = re.split(r'(<[^>]+>)', v)
                    parts[::2] = [CODE_RE.sub(r'\1X', p) for p in parts[::2]]
                    w = ''.join(parts)
                    if w != v:
                        n.f['body'][i] = w; n_names += 1
    for n in c.nodes.values():
        if not n.status:
            continue
        new = fix_names(n.title)
        if new != n.title:
            n.title = new; n_names += 1
        for f, vals in n.f.items():
            if f in NAME_FIX_SKIP_FIELDS:
                continue
            for i, v in enumerate(vals):
                if isinstance(v, str):
                    w = fix_names(v)
                    if w != v:
                        vals[i] = w; n_names += 1
    for t in c.terms.values():
        for attr in ('name', 'description'):
            v = getattr(t, attr)
            w = fix_names(v) if isinstance(v, str) else v
            if w != v:
                setattr(t, attr, w); n_names += 1
    rows.append(['renamed', 'names', '', 'H -> X', '', f'{n_names} titles/fields changed (Xuxla, Xvojna, Malevo/Xsk, Stančov Xan)'])

    # duplicate tokens -> one
    c.merged = {}
    groups = {}
    for t in sorted(c.nodes.values(), key=lambda n: n.nid):
        if t.type == 'token' and t.status:
            groups.setdefault(token_signature(t), []).append(t)
    for ts in groups.values():
        keep = ts[0]
        for t in ts[1:]:
            c.merged[t.nid] = keep.nid
            t.status = 0
            rows.append(['merged', 'token', t.nid, t.title, t.alias, f'same as token {keep.nid} ({keep.alias})'])
    if c.merged:
        for ln in c.nodes.values():
            if ln.type == 'line' and ln.all('token_reference'):
                ln.f['token_reference'] = [c.merged.get(x, x) for x in ln.f['token_reference']]
    c.skip_files = set(TEST_FILES)
    for f in TEST_FILES:
        rows.append(['removed', 'file', '', f, 'sites/default/files/' + f, 'test upload'])

    # 5. (optional) tokens no line uses
    if drop_orphan_tokens:
        used = set()
        for n in c.nodes.values():
            if n.type == 'line' and n.status:
                used.update(n.all('token_reference'))
        for n in c.nodes.values():
            if n.type == 'token' and n.nid not in used:
                drop(n, 'token not used in any line')

    # 3. broken aliases -> clean ones (old ones become redirects via url_alias)
    taken = {fold(a) for a in c.alias_of.values()}

    def unique(base):
        a, i = base, 0
        while fold(a) in taken:
            a = f'{base}-{i}'; i += 1
        taken.add(fold(a))
        return a

    for n in sorted(c.nodes.values(), key=lambda n: n.nid):
        if not n.status or '[' not in n.alias:
            continue
        old = n.alias
        prefix = 'news' if n.type == 'news' else 'locations'
        n.alias = unique(f'{prefix}/{slug(n.title) or n.type}')
        c.alias_of[f'node/{n.nid}'] = n.alias
        rows.append(['new URL', n.type, n.nid, n.title, n.alias, f'was {old}'])

    # 4. URLs that differ only in letter case or accent encoding (one file on Mac/Windows disks)
    seen = {}
    objs = [('node', n) for n in sorted(c.nodes.values(), key=lambda n: n.nid) if n.status] + \
           [('term', t) for t in sorted(c.terms.values(), key=lambda t: t.tid)]
    for kind, o in objs:
        k = fold(o.alias)
        if k in seen and seen[k] != o.alias:
            old = o.alias
            o.alias = unique(o.alias)
            src = f'node/{o.nid}' if kind == 'node' else f'taxonomy/term/{o.tid}'
            c.alias_of[src] = o.alias
            rows.append(['new URL', o.type if kind == 'node' else 'term', o.nid if kind == 'node' else o.tid,
                         o.title if kind == 'node' else o.name, o.alias, f'was {old} (clashed with {seen[k]})'])
        else:
            seen[k] = o.alias

    if report_path:
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        with open(report_path, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['action', 'type', 'nid', 'title', 'url', 'reason'])
            w.writerows(rows)
    return rows
