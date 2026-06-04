#!/usr/bin/env python3
"""
원본 프로젝트 데이터(.jsonl)에서 웹사이트용 data.json을 다시 생성한다.
원본이 바뀌면 이 스크립트만 돌리면 data.json이 최신으로 갱신되고 _version이 +1 된다.
사용: python3 regen.py   (또는 ./update.sh 가 호출)
"""
import json, os, re, collections

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "..", "korean-ddi-kg", "phase2_kg")
ALIGNED = os.path.join(PROJ, "07_alignment", "07_aligned_ddi.jsonl")
CONFLICTS = os.path.join(PROJ, "07_alignment", "_conflicts.json")
TRIPLES = os.path.join(PROJ, "06_extraction", "06_ddi_triples.jsonl")
DRUGS = os.path.join(PROJ, "06_extraction", "06_drugs.jsonl")
OUT = os.path.join(HERE, "data.json")

# ---------- 한글 음역기 ----------
def comp(c, j, k=0): return chr(0xAC00 + (c * 21 + j) * 28 + k)
CHO = {'g':0,'k':15,'n':2,'d':3,'t':16,'r':5,'l':5,'m':6,'b':7,'p':17,'s':9,'':11,'j':12,'c':15,'h':18,'f':17,'v':7,'w':11,'y':11,'z':12,'q':15}
JUNGi = {'a':0,'ae':1,'ya':2,'eo':4,'e':5,'ye':7,'o':8,'wa':9,'oe':11,'yo':12,'u':13,'wo':14,'wi':16,'yu':17,'eu':18,'ui':19,'i':20,'ou':13,'oo':13,'ee':20,'au':8,'ay':1,'ai':1}
CODA = {'n':4,'l':8,'r':8,'m':16}; VOW = 'aeiou'
SUF = [('conazole','코나졸'),('prazole','프라졸'),('azole','아졸'),('sartan','사르탄'),('statin','스타틴'),('dipine','디핀'),('tinib','티닙'),('floxacin','플록사신'),('thromycin','트로마이신'),('mycin','마이신'),('micin','마이신'),('cillin','실린'),('profen','프로펜'),('olol','올롤'),('lol','롤'),('pril','프릴'),('platin','플라틴'),('taxel','탁셀'),('parin','파린'),('gliptin','글립틴'),('gliflozin','글리플로진'),('glitazone','글리타존'),('glutide','글루타이드'),('setron','세트론'),('navir','나비르'),('vir','비르'),('mab','맙'),('nib','닙'),('rubicin','루비신'),('caine','카인'),('zepam','제팜'),('zolam','졸람'),('terol','테롤'),('phylline','필린'),('barbital','바르비탈')]
def readv(s, i):
    t = s[i:i+2]
    if t in JUNGi: return JUNGi[t], 2
    return JUNGi.get(s[i], 0), 1
def core(s):
    s = s.lower().replace('ph','f').replace('th','t').replace('ck','k').replace('qu','kw').replace('sch','sk').replace('sh','s').replace('ch','c').replace('x','ks')
    s = re.sub(r'c(?=[eiy])', 's', s)
    s = re.sub(r'(?<=[^aeiou ])y', 'i', s)
    if len(s) > 2 and s.endswith('e') and s[-2] not in VOW: s = s[:-1]
    syl = []; i = 0; n = len(s)
    def sc(c):
        if syl and syl[-1][2] == 0 and c in CODA: syl[-1][2] = CODA[c]; return True
        return False
    while i < n:
        ch = s[i]
        if ch == ' ': i += 1; continue
        if ch in VOW:
            v, a = readv(s, i); syl.append([11, v, 0]); i += a; continue
        j = i; cons = ''
        while j < n and s[j] not in VOW and s[j] != ' ': cons += s[j]; j += 1
        if j < n and s[j] in VOW:
            for pc in cons[:-1]:
                if not sc(pc): syl.append([CHO.get(pc, 11), 18, 0])
            v, a = readv(s, j); syl.append([CHO.get(cons[-1], 11), v, 0]); i = j + a
        else:
            for pc in cons:
                if not sc(pc): syl.append([CHO.get(pc, 11), 18, 0])
            i = n
    return ''.join(comp(*x) for x in syl)
def tr(name):
    out = []
    for tok in name.split(' '):
        s = tok.lower(); r = None
        for suf, ko in sorted(SUF, key=lambda x: -len(x[0])):
            if s.endswith(suf) and len(s) > len(suf): r = core(s[:-len(suf)]) + ko; break
            if s == suf: r = ko; break
        out.append(r if r is not None else core(s))
    return ' '.join(out)

CUR = json.load(open(os.path.join(HERE, "korean_names.json"), encoding="utf-8"))

def korean(name):
    return CUR.get(name.lower()) or tr(name)

# ---------- 약물층 + 상호작용 (07_aligned_ddi) ----------
SR = {'major':3,'moderate':2,'minor':1,'unknown':0}
edges = {}
with open(ALIGNED) as f:
    for line in f:
        d = json.loads(line)
        a, b = d.get('_inn_a'), d.get('_inn_b')
        if not a or not b or a == b: continue
        key = tuple(sorted((a, b)))
        rec = {'s': d.get('severity') or 'unknown', 'ev': d.get('evidence_level') or 'unknown', 'src': d.get('source') or 'ddinter'}
        cur = edges.get(key)
        if cur is None or SR.get(rec['s'], 0) > SR.get(cur['s'], 0):
            edges[key] = rec

deg = collections.Counter(); maj = collections.Counter()
for (a, b), r in edges.items():
    deg[a] += 1; deg[b] += 1
    if r['s'] == 'major': maj[a] += 1; maj[b] += 1
names = sorted(deg)
nid = {n: i for i, n in enumerate(names)}
drugs = [{'id': i, 'name': n, 'ko': korean(n), 'deg': deg[n], 'maj': maj[n]} for i, n in enumerate(names)]

# DUR 기전 + conflict
durmech = {}
with open(TRIPLES) as f:
    for line in f:
        d = json.loads(line)
        if d.get('source') != 'mfds_dur': continue
        m = d.get('mechanism'); a = (d.get('_drug_a_en') or '').lower(); b = (d.get('_drug_b_en') or '').lower()
        if m and a and b: durmech.setdefault(tuple(sorted((a, b))), m)
conf = {}
for c in json.load(open(CONFLICTS)):
    conf[tuple(sorted((c['inn_a'].lower(), c['inn_b'].lower())))] = {'ds': c['dur_severity'], 'is': c['ddinter_severity'], 'm': c['dur_mechanism']}

inter = collections.defaultdict(list)
for (a, b), r in edges.items():
    lk = tuple(sorted((a.lower(), b.lower())))
    extra = {}
    if lk in durmech: extra['m'] = durmech[lk]
    if lk in conf: extra['cf'] = conf[lk]
    inter[nid[a]].append({'o': nid[b], **r, **extra})
    inter[nid[b]].append({'o': nid[a], **r, **extra})
for k in inter: inter[k].sort(key=lambda x: -SR.get(x['s'], 0))
inter = {k: v[:60] for k, v in inter.items()}

# ---------- 질환/타겟/병용금기 (06_*) ----------
dis_name = {}; tgt_name = {}
with open(DRUGS) as f:
    for line in f:
        d = json.loads(line); t = d.get('entity_type')
        if t == 'Disease': dis_name[d['node_id']] = d['names'].get('en')
        elif t == 'Target': tgt_name[d['node_id']] = d.get('attributes', {}).get('gene_symbol') or d['names'].get('en')

treats = collections.defaultdict(set); targets = collections.defaultdict(set); contra = collections.defaultdict(set)
with open(TRIPLES) as f:
    for line in f:
        d = json.loads(line); rt = d.get('relation_type')
        if rt == 'treats':
            a = (d.get('drug_a') or '').lower()
            if a in nid and d.get('_disease_node') in dis_name: treats[nid[a]].add(d['_disease_node'])
        elif rt == 'has_target':
            a = (d.get('drug_a') or '').lower()
            if a in nid and d.get('_target_node') in tgt_name: targets[nid[a]].add(d['_target_node'])
        elif rt == 'contraindicated_with':
            a = (d.get('_drug_a_en') or '').lower(); b = (d.get('_drug_b_en') or '').lower()
            if a in nid and b in nid: contra[nid[a]].add(nid[b]); contra[nid[b]].add(nid[a])

used_dis = {}; used_tgt = {}
def did(x): used_dis.setdefault(x, 'd' + str(len(used_dis))); return used_dis[x]
def tid(x): used_tgt.setdefault(x, 't' + str(len(used_tgt))); return used_tgt[x]
CAP = 24
treats_o = {k: [did(x) for x in list(s)[:CAP]] for k, s in treats.items()}
targets_o = {k: [tid(x) for x in list(s)[:CAP]] for k, s in targets.items()}
contra_o = {k: list(s) for k, s in contra.items()}

# ---------- version bump ----------
ver = 1
if os.path.exists(OUT):
    try: ver = json.load(open(OUT)).get('_version', 0) + 1
    except Exception: ver = 1

OUTOBJ = {
    '_version': ver,
    'drugs': drugs,
    'dis': {v: dis_name[k] for k, v in used_dis.items()},
    'tgt': {v: tgt_name[k] for k, v in used_tgt.items()},
    'inter': inter, 'treats': treats_o, 'targets': targets_o, 'contra': contra_o,
}
json.dump(OUTOBJ, open(OUT, 'w'), separators=(',', ':'), ensure_ascii=False)
print(f"data.json 재생성 완료 — version={ver}, 약물 {len(drugs)}개, 질환 {len(used_dis)}, 타겟 {len(used_tgt)}")
