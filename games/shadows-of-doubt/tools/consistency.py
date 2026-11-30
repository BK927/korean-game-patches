"""Cross-chunk consistency report.

1. terms: same English term reported with different Korean renderings.
2. near-duplicate sources (case/punctuation-only differences) translated differently.
3. term usage: for each agreed term, source strings containing it whose translation lacks it.
"""
import json, os, re, glob, collections, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
units = {u['id']: u for u in json.load(open(os.path.join(ROOT, 'units.json'), encoding='utf-8'))}
tr, terms = {}, collections.defaultdict(lambda: collections.defaultdict(list))
for p in sorted(glob.glob(os.path.join(ROOT, 'out', 'c*.json'))):
    n = os.path.basename(p)[:-5]
    d = json.load(open(p, encoding='utf-8'))
    tr.update(d.get('translations', {}))
    for t in d.get('terms', []) or []:
        if isinstance(t, dict) and t.get('en') and t.get('ko'):
            terms[t['en'].strip().lower()][t['ko'].strip()].append(n)
fixes = os.path.join(ROOT, 'fixes.json')
if os.path.exists(fixes):
    tr.update(json.load(open(fixes, encoding='utf-8')))

print('== 1. term conflicts')
agreed = {}
for en, kos in sorted(terms.items()):
    if len(kos) > 1:
        print(f'  {en}: ' + ' / '.join(f'{k}({",".join(v)})' for k, v in kos.items()))
    agreed[en] = max(kos.items(), key=lambda kv: len(kv[1]))[0]
print(f'  total reported terms={len(terms)} conflicts={sum(1 for k in terms.values() if len(k) > 1)}')

print('== 2. near-duplicate sources with different translations')
norm = lambda s: re.sub(r'[\s.!?:…]+$', '', s.strip()).lower()
groups = collections.defaultdict(list)
for i, ko in tr.items():
    if i in units and len(units[i]['en']) <= 60:
        groups[norm(units[i]['en'])].append(i)
cnt = 0
for k, ids in groups.items():
    kos = {re.sub(r'[\s.!?:…]+$', '', tr[i].strip()) for i in ids}
    if len(ids) > 1 and len(kos) > 1:
        cnt += 1
        if '-v' in sys.argv or cnt <= 80:
            print('  ' + ' | '.join(f'{units[i]["en"]!r}->{tr[i]!r}' for i in ids))
print(f'  groups with divergence={cnt}')

print('== 3. reported-term usage misses')
miss = collections.Counter(); ex = {}
for en, ko in agreed.items():
    if len(en) < 4:
        continue
    rx = re.compile(r'\b' + re.escape(en) + r'\b', re.I)
    for i, t in tr.items():
        if i in units and rx.search(units[i]['en']) and ko not in t:
            miss[en] += 1; ex.setdefault(en, (i, units[i]['en'][:70], t[:70]))
for en, c in miss.most_common(60):
    print(f'  {en} -> {agreed[en]}: {c} misses e.g. {ex[en]}')
