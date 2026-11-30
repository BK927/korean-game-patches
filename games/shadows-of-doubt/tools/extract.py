"""Extract English source strings into deduplicated translation units and chunks."""
import csv, sys, os, json, re
S, OUT = sys.argv[1], sys.argv[2]
FILES = ['ui.interface.csv','ui.popups.csv','ui.tooltips.csv','ui.states.csv','ui.interaction.csv','ui.gamemessage.csv','ui.handbook.csv','ui.loading.csv','ui.context.csv','ui.chapters.csv','ui.virtualkeyboard.csv','misc.csv','descriptors.csv','jobs.csv','names.rooms.csv','computer.csv','evidence.generic.csv','evidence.names.csv','evidence.syncdisks.csv','missions.postings.csv','chapter.introduction.csv','dds.blocks.csv']
src = {}
for dp, dn, fn in os.walk(os.path.join(S, 'English')):
    for f in fn:
        if f in FILES: src[f] = os.path.join(dp, f)
units = {}   # en text -> unit
order = []
rows_out = {}
for f in FILES:
    with open(src[f], encoding='utf-8-sig', newline='') as fh:
        rows = list(csv.reader(fh))
    rows_out[f] = rows
    for i, r in enumerate(rows[3:], start=3):
        if len(r) < 3: continue
        key, notes = r[0], r[1]
        if 'LOC_IGNORE' in notes: continue
        for col, field in ((2, 'text'), (3, 'alt')):
            if len(r) <= col: continue
            t = r[col]
            if not t.strip(): continue
            if not re.search(r'[A-Za-z]', t): continue  # numbers/symbols only
            u = units.get(t)
            if u is None:
                u = {'id': f'u{len(order):05d}', 'en': t, 'file': f, 'refs': []}
                if notes.strip(): u['note'] = notes.strip()
                units[t] = u; order.append(u)
            u['refs'].append([f, key, field])
os.makedirs(OUT, exist_ok=True)
json.dump(order, open(os.path.join(OUT, 'units.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
# chunking: keep file order, cap by chars
chunks = []; cur = []; cur_chars = 0; cur_file = None
LIMIT_DDS, LIMIT_UI = 11000, 9000
for u in order:
    lim = LIMIT_DDS if u['file'] == 'dds.blocks.csv' else LIMIT_UI
    grp = 'dds' if u['file'] == 'dds.blocks.csv' else 'ui'
    if cur and (cur_chars + len(u['en']) > lim or grp != cur_file):
        chunks.append(cur); cur = []; cur_chars = 0
    cur.append(u); cur_chars += len(u['en']); cur_file = grp
if cur: chunks.append(cur)
ja = {}
jdir = os.path.join(S, 'Japanese')
for f in FILES:
    jp = os.path.join(jdir, f)
    if os.path.exists(jp):
        with open(jp, encoding='utf-8-sig', newline='') as fh:
            for r in list(csv.reader(fh))[3:]:
                if len(r) >= 3: ja[(f, r[0])] = r[2]
cdir = os.path.join(OUT, 'chunks'); os.makedirs(cdir, exist_ok=True)
for n, ch in enumerate(chunks):
    items = []
    for u in ch:
        it = {'id': u['id'], 'en': u['en'], 'ctx': f"{u['file']}:{u['refs'][0][1]}"}
        if u.get('note'): it['note'] = u['note']
        f0, k0, fld0 = u['refs'][0]
        j = ja.get((f0, k0))
        if fld0 == 'text' and j and len(u['en']) <= 120 and j != u['en']: it['ja'] = j
        items.append(it)
    json.dump(items, open(os.path.join(cdir, f'c{n:02d}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"c{n:02d}", len(ch), sum(len(u['en']) for u in ch), ch[0]['file'], '->', ch[-1]['file'])
print('units', len(order), 'chars', sum(len(u['en']) for u in order), 'refs', sum(len(u['refs']) for u in order))
