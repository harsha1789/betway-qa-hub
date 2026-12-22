import re, json, os, sys, base64, collections, zipfile, io, docx
from PIL import Image
from concurrent.futures import ProcessPoolExecutor

# Usage: python tools/build_content.py <folder with the .docx files> [output folder, default public]
# Needs: Python 3.9+, pandoc, and pip install python-docx pillow
SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else 'docs'
OUT = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else 'public'
REG = [
 ('za','South Africa','Betway_Document_-_South_Africa_Syn','https://www.betway.co.za/'),
 ('bw','Botswana','Betway_Document_-_Botswana','https://www.betway.co.bw/'),
 ('gh','Ghana','Betway_Document_-_Ghana','https://www.betway.com.gh/'),
 ('mw','Malawi','Betway_Document_-_Malawi','https://www.betway.mw/'),
 ('mz','Mozambique','Betway_Document_-_Mozambique','https://www.betway.co.mz/'),
 ('ng','Nigeria','Betway_Document_-_Nigeria','https://www.betway.com.ng/'),
 ('tz','Tanzania','Betway_Document_-_Tanzania_Syn','https://www.betway.co.tz'),
 ('zm','Zambia','Betway_Document_-_Zambia','https://www.betway.co.zm/'),
 ('sp','Sports markets','Sports',''),
]
IMG = re.compile(r'!\[[^\]]*\]\((media/[^)\s]+)\)(\{[^}]*\}?)?', re.S)
AREAS = [('login and sign-up','Login and sign-up'),('header','Account and menu'),('hamburger','Account and menu'),('features','Betting features'),('carousel banner','Products and games'),('footer','Footer')]

def clean_title(s):
    s = re.sub(r'\[\]\{#[^}]*\}', '', s)
    s = re.sub(r'\{#[^}]*\}', '', s)
    s = re.sub(r'\[([^\]]*)\]\{\.[a-z]+\}', r'\1', s)
    s = IMG.sub('', s)
    s = re.sub(r'\{width="[^}]*\}?', '', s)
    s = s.lstrip('#').replace('**', '').replace('\\', '').replace('*', '')
    return re.sub(r'\s+', ' ', s).strip()

def parse(md):
    # join image tags split across lines so headings carrying images are seen whole
    md = re.sub(r'(!\[[^\]]*)\n', r'\1 ', md)
    m = re.search(r'^#+ .*Introduction', md, re.M)
    lines = md[m.start():].split('\n') if m else md.split('\n')
    secs, cur, pre = [], None, []
    for ln in lines:
        is_h = ln.startswith('#')
        is_a = re.match(r'^\[\]\{#_Toc\d+ \.anchor\}\s*\d', ln)
        if is_h or is_a:
            t = clean_title(ln)
            imgs = IMG.findall(ln)
            if not t:  # heading that only holds an image
                (cur['raw'] if cur else pre).extend('![](%s)' % i[0] for i in imgs)
                continue
            lvl = len(ln) - len(ln.lstrip('#')) if is_h else None
            mm = re.match(r'^(\d+(?:\.\d+)*)\.?\s*(.*)$', t)
            num, name = (mm.group(1), mm.group(2).strip()) if mm else ('', t)
            depth = lvl if is_h else num.count('.') + 1
            cur = {'num': num, 'title': name or t, 'depth': depth, 'raw': ['![](%s)' % i[0] for i in imgs]}
            secs.append(cur)
            continue
        (cur['raw'] if cur else pre).append(ln)
    if pre and any(x.strip() for x in pre) and not m:
        secs.insert(0, {'num': '', 'title': 'Introduction', 'depth': 1, 'raw': pre})
    return secs

def blocks_of(raw):
    text = '\n'.join(raw)
    text = IMG.sub(lambda m: '\n@@IMG ' + m.group(1) + '\n', text)
    text = re.sub(r'\{width="[^}]*\}?', '', text)
    text = re.sub(r'^\s*height="[^"]*"\}?\s*$', '', text, flags=re.M)
    text = re.sub(r'\[\]\{#[^}]*\}', '', text)
    text = re.sub(r'\[([^\]]*)\]\{\.[a-z]+\}', r'\1', text)
    text = re.sub(r'\{\.[a-z]+\}', '', text)
    text = re.sub(r'\{#[^}]*\}', '', text)
    out, para = [], []
    LI = r'^(?:[-•]|\(?[ivxlc]+[.)]|\d+[.)]|[a-z][.)])\s+'
    def flush():
        if para:
            s = ' '.join(p.strip() for p in para).replace('\\', '').strip()
            s = re.sub(r'\s+', ' ', s)
            s = re.sub(r'\*\*\s*\*\*', '', s)
            if re.sub(r'[\*\s>|:+=-]', '', s):
                kind = 'p'
                m = re.match(LI + r'(.*)$', s)
                if m: kind, s = 'li', m.group(1)
                out.append({'t': kind, 'x': s.lstrip('> ').strip()})
            para.clear()
    for ln in text.split('\n'):
        if ln.startswith('@@IMG '):
            flush(); out.append({'t': 'img', 'src': ln[6:].strip()}); continue
        st = ln.strip()
        if not st or re.match(r'^[-=+: |]{6,}$', st): flush(); continue
        if re.match(LI, st) and para: flush()
        para.append(st)
    flush()
    return out

def health(S, rev):
    H = []
    c = collections.Counter(s['num'] for s in S if s['num'])
    d = sorted([n for n, k in c.items() if k > 1], key=lambda x: [int(p) for p in x.split('.')])
    H.append({'k':'dup','title':'Duplicate section numbers','n':len(d),'detail':', '.join(d) or 'None found','ids':[s['id'] for s in S if s['num'] in d]})
    kid = lambda i: i + 1 < len(S) and S[i+1]['depth'] > S[i]['depth']
    emp = [s for i, s in enumerate(S) if not s['blocks'] and not kid(i)]
    H.append({'k':'empty','title':'Sections with no content','n':len(emp),'detail':', '.join((s['num']+' '+s['title']).strip() for s in emp) or 'None found','ids':[s['id'] for s in emp]})
    st = []
    for s in S:
        seq = [int(m) for b in s['blocks'] for m in re.findall(r'Step\s*(\d+)', b.get('x', ''))[:1]]
        bad = ['%d→%d' % (a, b) for a, b in zip(seq, seq[1:]) if b == a or b > a + 1]
        if bad: st.append((s, bad))
    H.append({'k':'steps','title':'Step numbering breaks (repeated or skipped)','n':len(st),'detail':'; '.join('%s %s (%s)' % (s['num'], s['title'], ', '.join(b)) for s, b in st) or 'None found','ids':[s['id'] for s, _ in st]})
    leaf = [s for i, s in enumerate(S) if s['blocks'] and not kid(i)]
    tc = [s for s in S if s['tc']]
    files = collections.Counter(t['file'] for s in S for t in s['tc'] if t['file'])
    det = ('Linked files: ' + ', '.join('“%s” (%d)' % (f, n) for f, n in files.most_common())) if files else 'No test-case links in this document.'
    H.append({'k':'tc','title':'Feature sections with a linked test-case sheet','n':len(tc),'of':len(leaf),'detail':det,'ids':[s['id'] for s in tc]})
    if rev:
        vs = [r[0] for r in rev]
        issues = []
        dv = [v for v, k in collections.Counter(vs).items() if k > 1]
        if dv: issues.append('version label used twice: ' + ', '.join(dv))
        if not any(r[4] for r in rev): issues.append('no reviewer recorded for any version')
        elif not rev[-1][4]: issues.append('latest version has no reviewer')
        H.append({'k':'rev','title':'Revision history issues','n':len(issues),'detail':'; '.join(issues) or 'None found','ids':[]})
    return H

def tcs(blocks):
    out = []
    for l, u in re.findall(r'\[([^\]]+)\]\((https://[^)\s]+)\)', ' '.join(b.get('x', '') for b in blocks)):
        if 'betway.' in u: continue
        f = re.search(r'file=([^&]+)', u)
        f = f.group(1).replace('%20', ' ') if f else (re.sub(r'[\*\\]', '', l).strip() if l.lower().endswith('.xlsx') else '')
        out.append({'label': re.sub(r'[\*\\]', '', l).strip(), 'url': u, 'file': f})
    return out

def rev_of(path):
    d = docx.Document(path)
    if not d.tables: return []
    rows = [[c.text.strip().replace('\n', ' ') for c in r.cells] for r in d.tables[0].rows]
    return [r[:6] for r in rows if r and r[0].startswith('V ')]

def conv(a):
    zp, src, dst = a
    with zipfile.ZipFile(zp) as z:
        im = Image.open(io.BytesIO(z.read('word/' + src)))
        im.load()
    if im.mode not in ('RGB', 'RGBA'): im = im.convert('RGBA')
    if im.width > 960: im = im.resize((960, round(im.height * 960 / im.width)), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, 'WEBP', quality=64, method=4)
    return dst, im.width, im.height, base64.b64encode(buf.getvalue()).decode()

if __name__ == '__main__':
    os.makedirs(OUT + '/d', exist_ok=True); os.makedirs(OUT + '/b', exist_ok=True)
    index = []
    for code, name, stem, url in REG:
        mdp = '%s/%s.md' % (SRC, stem)
        if not os.path.exists(mdp):
            import subprocess
            subprocess.run(['pandoc', '%s/%s.docx' % (SRC, stem), '-t', 'markdown', '-o', mdp], check=True)
        S = parse(open(mdp, encoding='utf-8').read())
        area = 'About'
        for i, s in enumerate(S):
            s['id'] = 's%d' % i
            s['blocks'] = blocks_of(s.pop('raw'))
            s['tc'] = tcs(s['blocks'])
            tl = s['title'].lower()
            for k, a in AREAS:
                if tl.startswith(k) and s['depth'] <= 3: area = a; break
            s['area'] = area if code != 'sp' else 'Sports markets'
        srcs = []
        for s in S:
            for b in s['blocks']:
                if b['t'] == 'img' and b['src'] not in srcs: srcs.append(b['src'])
        m = {x: '%s/%03d' % (code, i) for i, x in enumerate(srcs)}
        with ProcessPoolExecutor(2) as ex:
            res = list(ex.map(conv, [('%s/%s.docx' % (SRC, stem), x, m[x]) for x in srcs]))
        R = {k: (w, h, b64) for k, w, h, b64 in res}
        # bundle consecutive sections up to ~3.6 MB
        bundles, curb, size, bi = {}, {}, 0, 0
        for s in S:
            keys = []
            for b in s['blocks']:
                if b['t'] == 'img':
                    k = m[b['src']]; b['src'] = k; b['w'], b['h'] = R[k][0], R[k][1]; keys.append(k)
            if not keys: continue
            add = sum(len(R[k][2]) for k in keys if k not in curb)
            if curb and size + add > 3_600_000:
                json.dump(curb, open('%s/b/%s-%d.json' % (OUT, code, bi), 'w'), separators=(',', ':')); bi += 1; curb, size = {}, 0
            for k in keys:
                if k not in curb: curb[k] = R[k][2]; size += len(R[k][2])
            s['b'] = '%s-%d' % (code, bi)
        if curb: json.dump(curb, open('%s/b/%s-%d.json' % (OUT, code, bi), 'w'), separators=(',', ':'))
        for s in S:
            s['words'] = sum(len(b.get('x', '').split()) for b in s['blocks'])
            s['imgs'] = sum(1 for b in s['blocks'] if b['t'] == 'img')
        rev = rev_of('%s/%s.docx' % (SRC, stem)) if code != 'sp' else []
        H = health(S, rev)
        json.dump({'code': code, 'sections': S}, open('%s/d/%s.json' % (OUT, code), 'w'), ensure_ascii=False, separators=(',', ':'))
        last = rev[-1] if rev else None
        index.append({'code': code, 'name': name, 'url': url, 'rev': rev, 'last': last, 'health': H,
                      'words': sum(s['words'] for s in S), 'imgs': sum(s['imgs'] for s in S),
                      'toc': [[s['id'], s['num'], s['title'], s['depth'], s['area'], s['imgs'], s['words'], len(s['tc'])] for s in S]})
        print(code, len(S), 'sections', len(srcs), 'imgs', bi + 1, 'bundles', [ (h['k'], h['n']) for h in H])
    json.dump(index, open(OUT + '/index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
