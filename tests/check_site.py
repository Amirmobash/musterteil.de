from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
root=Path(__file__).resolve().parents[1]
class Check(HTMLParser):
    def __init__(self): super().__init__(); self.lang=None; self.anchors=set(); self.links=[]; self.noindex=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        assert tag not in ('script','iframe','form','input','object','embed'),tag
        assert not any(k.startswith('on') for k in a),a
        if tag=='html': self.lang=a.get('lang')
        if a.get('id'): self.anchors.add(a['id'])
        if tag=='meta' and a.get('name')=='robots': self.noindex='noindex' in a.get('content','')
        for k in ('src','href'):
            if k not in a: continue
            u=a[k]; p=urlsplit(u)
            if tag not in ('a','link'): assert not p.netloc and not p.scheme,u
            if tag=='link' and a.get('rel')=='stylesheet': assert not p.netloc and not p.scheme,u
            if tag=='a' and p.netloc: assert 'noreferrer' in a.get('rel',''),u
            if not p.netloc and not p.scheme and (tag=='a' or k=='src' or a.get('rel')=='stylesheet'): self.links.append(u)
pages={}
for f in root.rglob('*.html'):
    c=Check(); c.feed(f.read_text()); pages[f]=c
    locales={'en','zh-Hans','ja','ko','fr','it','es','ru','pt','tr','fa','he'}
    first=f.relative_to(root).parts[0]
    assert c.lang==(first if first in locales else 'de'),f
    assert c.noindex,f
    if c.lang in ('de','en'):
        partner=(root/'en'/f.relative_to(root)) if c.lang=='de' else root.joinpath(*f.relative_to(root).parts[1:])
        assert partner.is_file(),partner
    elif c.lang in ('fa','he'):
        assert 'dir="rtl"' in f.read_text(),f
for f,c in pages.items():
    for u in c.links:
        p=urlsplit(u)
        target=root/p.path.lstrip('/') if p.path.startswith('/') else (f.parent/p.path if p.path else f)
        if target.is_dir(): target=target/'index.html'
        target=target.resolve()
        assert target.is_file(),(f,u)
        if p.fragment and target in pages: assert p.fragment in pages[target].anchors,(f,u)
ET.parse(root/'sitemap.xml')
import json
matrix=json.loads((root/'research/languages.json').read_text())
assert len(matrix['languages'])==13
for entry in matrix['languages']:
    lang=entry['code']
    assert (root/('' if lang=='de' else lang)/'index.html').is_file(),lang
    assert entry['seed'] and set(entry['topics'])==set(matrix['topic_ids']),lang
print(f'Validated {len(pages)} static multilingual HTML pages, internal paths, draft noindex, and prohibited tags.')
