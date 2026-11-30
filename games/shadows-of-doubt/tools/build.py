"""Build the Korean language folder for Shadows of Doubt.

usage: build.py <game Strings dir> <work/data dir> <output Korean dir>
Reads English CSVs, units.json, out/*.json and pinned.json, then writes
flat CSVs (same layout as the official Japanese folder) plus LanguageSettings.txt.
"""
import csv, json, os, sys, glob

S, DATA, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
FILES = ['chapter.introduction.csv', 'computer.csv', 'dds.blocks.csv', 'descriptors.csv',
         'evidence.generic.csv', 'evidence.names.csv', 'evidence.syncdisks.csv', 'jobs.csv',
         'misc.csv', 'missions.postings.csv', 'names.rooms.csv', 'ui.chapters.csv',
         'ui.context.csv', 'ui.gamemessage.csv', 'ui.handbook.csv', 'ui.interaction.csv',
         'ui.interface.csv', 'ui.loading.csv', 'ui.popups.csv', 'ui.states.csv',
         'ui.tooltips.csv', 'ui.virtualkeyboard.csv']

tr = {}
mem_path = os.path.join(DATA, 'memory.json')         # English source -> Korean (repository form)
if os.path.exists(mem_path):
    tr.update(json.load(open(mem_path, encoding='utf-8')))
units_path = os.path.join(DATA, 'units.json')        # working form: chunk outputs + supervisor fixes
if os.path.exists(units_path):
    by_id = {u['id']: u for u in json.load(open(units_path, encoding='utf-8'))}
    for p in sorted(glob.glob(os.path.join(DATA, 'out', 'c*.json'))):
        d = json.load(open(p, encoding='utf-8'))
        for k, v in d.get('translations', d).items():
            if k in by_id and isinstance(v, str) and v.strip():
                tr[by_id[k]['en']] = v
    fix_path = os.path.join(DATA, 'fixes.json')      # supervisor corrections by unit id
    if os.path.exists(fix_path):
        for k, v in json.load(open(fix_path, encoding='utf-8')).items():
            tr[by_id[k]['en']] = v
pinned_path = os.path.join(DATA, 'pinned.json')      # forced translations by English text
pinned = json.load(open(pinned_path, encoding='utf-8')) if os.path.exists(pinned_path) else {}
# key-specific overrides: "file|key|field" -> text
keyfix_path = os.path.join(DATA, 'keyfixes.json')
keyfix = json.load(open(keyfix_path, encoding='utf-8')) if os.path.exists(keyfix_path) else {}

src = {}
for dp, dn, fn in os.walk(os.path.join(S, 'English')):
    for f in fn:
        if f in FILES:
            src[f] = os.path.join(dp, f)

os.makedirs(OUT, exist_ok=True)
stats = {'translated': 0, 'english': 0}
untranslated = []
for f in FILES:
    with open(src[f], encoding='utf-8-sig', newline='') as fh:
        rows = list(csv.reader(fh))
    out_rows = []
    for i, r in enumerate(rows):
        r = (r + [''] * 7)[:7]
        if i >= 3 and 'LOC_IGNORE' not in r[1]:
            for col, field in ((2, 'text'), (3, 'alt')):
                t = r[col]
                if not t.strip():
                    continue
                kf = keyfix.get(f'{f}|{r[0]}|{field}')
                if kf is not None:
                    r[col] = kf; stats['translated'] += 1
                elif t in pinned:
                    r[col] = pinned[t]; stats['translated'] += 1
                elif t in tr:
                    r[col] = tr[t]; stats['translated'] += 1
                else:
                    stats['english'] += 1
                    if any(c.isalpha() for c in t):
                        untranslated.append((f, r[0], t[:60]))
        out_rows.append(r)
    with open(os.path.join(OUT, f), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, quoting=csv.QUOTE_ALL, lineterminator='\r\n')
        w.writerows(out_rows)

settings = {
    "languageCode": "Korean",
    "displayName": "한국어",
    "documentColumn": 1,
    "systemLanguage": 23,
    "swapCitizenTitleOrder": True,
    "staticKillerMoniker": True,
    "startText": "아무 버튼이나 누르세요",
    "useShortenedDays": False,
    "shortenedDaysLength": 3,
}
with open(os.path.join(OUT, 'LanguageSettings.txt'), 'w', encoding='utf-8', newline='\r\n') as fh:
    json.dump(settings, fh, ensure_ascii=False, indent=4)
print(stats, 'untranslated-with-letters:', len(untranslated))
for x in untranslated[:15]:
    print('  ', x)
