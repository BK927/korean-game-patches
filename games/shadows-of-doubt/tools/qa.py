"""Automated QA for Shadows of Doubt Korean translation chunks.

Usage:
  uv run --no-project python -I work/tools/qa.py            # all chunks
  uv run --no-project python -I work/tools/qa.py c08 c09    # specific chunks
Exit code 1 when any ERROR exists. WARN lines are advisory.
"""
import json, os, re, sys, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
CHUNKS = os.path.join(ROOT, 'chunks')
OUT = os.path.join(ROOT, 'out')

TOKEN = re.compile(r'\|[^|\s][^|]*\|')
PRONOUN = re.compile(r'(heshe|himher|hisher|hishers?|timeofday)\|$', re.I)  # tokens that may be dropped
TAG = re.compile(r'</?[a-zA-Z]+(?:=[^>]*)?>')
HANGUL = re.compile(r'[가-힣]')

GLOSSARY = [
    (r'\bcase ?board', ['사건 보드']),
    (r'\bsync ?disks?\b', ['싱크 디스크']),
    (r'\bsync clinic', ['싱크 클리닉']),
    (r'\benforcers?\b', ['집행관']),
    (r'\bsocial credit', ['사회 신용']),
    (r'\bstarch kola\b', ['스타치 콜라']),
    (r'\block-?picks?\b', ['락픽', '자물쇠']),
    (r'\bpasscodes?\b', ['비밀번호']),
    (r'\bfingerprints?\b', ['지문']),
    (r'\btrespass', ['무단 침입']),
    (r'\bcrows\b', ['크로우']),
    (r'\bv-?mails?\b', ['V-메일']),
    (r'\bcrunchers?\b', ['크런처']),
    (r'\bside jobs?\b', ['부업']),
    (r'\bcity hall\b', ['시청']),
    (r'\bcity directory\b', ['시민 명부']),
    (r'\bresolution forms?\b', ['해결 양식']),
    (r'\bhand-?ins?\b', ['제출']),
    (r'\belliot genetics\b', ['엘리엇 제네틱스']),
    (r'\bel[- ]?gen\b', ['엘젠']),
    (r'\bcandor\b', ['캔더']),
    (r'\bsticky notes?\b', ['메모지']),
    (r'\bcodebreakers?\b', ['코드브레이커']),
    (r"\bdetective's notebook", ['탐정 수첩']),
    (r'\bechelons?\b', ['에셜론']),
    (r'\bsuspects?\b', ['용의자']),
    (r'\bbas-boule', ['바스불']),
    (r'\bkaizen\b', ['카이젠']),
    (r'\bred gums\b', ['레드 검스']),
    (r'\banglo-french\b', ['앵글로-프렌치']),
    (r'\bmustard war\b', ['머스터드 전쟁']),
    (r'\bsandbox\b', ['샌드박스']),
    (r'\bstatus effects?\b', ['상태 효과']),
    (r'\bfathoms\b', ['패덤스']),
    (r'\bgemsteader\b', ['젬스테더']),
]
GLOSSARY = [(re.compile(p, re.I), ko) for p, ko in GLOSSARY]


def tokens(s):
    return [t for t in TOKEN.findall(s)]


def check_item(it, ko):
    errs, warns = [], []
    en = it['en']
    if not isinstance(ko, str) or not ko.strip():
        return ['empty translation'], []
    # tokens: non-pronoun multiset must match
    te = collections.Counter(t for t in tokens(en) if not PRONOUN.search(t))
    tk = collections.Counter(t for t in tokens(ko) if not PRONOUN.search(t))
    if te != tk:
        miss = te - tk; extra = tk - te
        errs.append(f'token mismatch missing={dict(miss)} extra={dict(extra)}')
    pe = set(t.lower() for t in tokens(en) if PRONOUN.search(t))
    pk = set(t.lower() for t in tokens(ko) if PRONOUN.search(t))
    if pk - pe:
        errs.append(f'unknown pronoun token {sorted(pk - pe)}')
    # tags
    ge = collections.Counter(TAG.findall(en)); gk = collections.Counter(TAG.findall(ko))
    if ge != gk:
        errs.append(f'tag mismatch en={dict(ge)} ko={dict(gk)}')
    # literal escapes and real newlines
    for seq, name in (('\\r\\n', r'\r\n'), ('\\n', r'\n'), ('\n', 'newline')):
        ce, ck = en.count(seq), ko.count(seq)
        if ce != ck:
            (errs if abs(ce - ck) > 1 or ce == 0 else warns).append(f'{name} count en={ce} ko={ck}')
    # leading / trailing whitespace
    le = en[:len(en) - len(en.lstrip(' '))]; lk = ko[:len(ko) - len(ko.lstrip(' '))]
    re_ = en[len(en.rstrip(' ')):]; rk = ko[len(ko.rstrip(' ')):]
    if le != lk or re_ != rk:
        errs.append(f'edge whitespace differs en={le!r}/{re_!r} ko={lk!r}/{rk!r}')
    # untranslated
    stripped = TOKEN.sub(' ', en)
    words = re.findall(r'[A-Za-z]{3,}', stripped)
    if len(words) >= 2 and not HANGUL.search(ko):
        warns.append('no Hangul in translation')
    if ko.strip() == en.strip() and len(words) >= 2:
        warns.append('identical to source')
    # glossary
    for rx, kos in GLOSSARY:
        if rx.search(stripped) and not any(k in ko for k in kos):
            warns.append(f'glossary: "{rx.pattern}" -> {kos}')
    if re.search(r'\|\s|\s\|', ''.join(re.findall(r'\|[^|]{0,60}\|', ko))) and te == tk:
        pass
    return errs, warns


def run(names):
    total_e = total_w = 0
    missing_files = []
    report = {}
    for n in names:
        items = json.load(open(os.path.join(CHUNKS, f'{n}.json'), encoding='utf-8'))
        op = os.path.join(OUT, f'{n}.json')
        if not os.path.exists(op):
            missing_files.append(n); continue
        try:
            data = json.load(open(op, encoding='utf-8'))
        except Exception as e:
            print(f'[{n}] ERROR invalid JSON: {e}'); total_e += 1; continue
        tr = data.get('translations', data)
        ids = {it['id'] for it in items}
        extra = set(tr) - ids
        if extra:
            print(f'[{n}] ERROR unknown ids: {sorted(extra)[:10]}'); total_e += 1
        rep = []
        for it in items:
            ko = tr.get(it['id'])
            if ko is None:
                e, w = ['missing id'], []
            else:
                e, w = check_item(it, ko)
            for x in e:
                rep.append(('ERROR', it['id'], x)); total_e += 1
            for x in w:
                rep.append(('WARN', it['id'], x)); total_w += 1
        report[n] = rep
        ne = sum(1 for r in rep if r[0] == 'ERROR'); nw = len(rep) - ne
        print(f'[{n}] items={len(items)} errors={ne} warnings={nw}')
        for lvl, i, msg in rep:
            if lvl == 'ERROR' or len(names) <= 3:
                src = next(x['en'] for x in items if x['id'] == i)
                print(f'  {lvl} {i}: {msg} | en={src[:90]!r}')
    if missing_files:
        print('no output yet:', ' '.join(missing_files))
    print(f'TOTAL errors={total_e} warnings={total_w}')
    return total_e


if __name__ == '__main__':
    args = sys.argv[1:]
    names = args or sorted(f[:-5] for f in os.listdir(CHUNKS) if f.endswith('.json'))
    sys.exit(1 if run(names) else 0)
