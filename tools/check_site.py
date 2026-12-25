"""Static release checks: links, anchors, assets, IDs, translations and generated source."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit,unquote
import html,json,re,subprocess,sys
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent.parent

class Scan(HTMLParser):
    def __init__(self):super().__init__();self.ids=[];self.refs=[];self.images=[];self.headings=[];self.navs=0;self.footers=0;self.anchors=[];self.anchor=None
    def handle_starttag(self,tag,attributes):
        a=dict(attributes)
        if tag=='a':self.anchor=[a.get('href',''),a.get('aria-label',''),[]]
        if tag in {'h1','h2','h3','h4','h5','h6'}:self.headings.append(int(tag[1]))
        if a.get('id'):self.ids.append(a['id'])
        if tag=='nav' and a.get('id')=='navbar':self.navs+=1
        if tag=='footer':self.footers+=1
        for key in ['src','href']:
            if a.get(key):self.refs.append((tag,a[key]))
        if tag=='img':self.images.append(a)
        if a.get('srcset'):
            self.refs.extend(('img',v.strip().split()[0]) for v in a['srcset'].split(','))
    def handle_data(self,data):
        if self.anchor is not None:self.anchor[2].append(data)
    def handle_endtag(self,tag):
        if tag=='a' and self.anchor is not None:
            self.anchors.append((self.anchor[0],self.anchor[1],' '.join(''.join(self.anchor[2]).split())))
            self.anchor=None

def resolve(page,ref):
    url=urlsplit(ref)
    if url.scheme or url.netloc:return None
    path=page if not url.path else (ROOT/unquote(url.path).lstrip('/') if url.path.startswith('/') else page.parent/unquote(url.path))
    if path.is_dir():path=path/'index.html'
    if not path.exists() and Path(str(path)+'.html').exists():path=Path(str(path)+'.html')
    return path.resolve(),unquote(url.fragment)

def main():
    subprocess.run([sys.executable,str(ROOT/'tools/build_site.py'),'--check'],check=True,cwd=ROOT)
    logo=ROOT/'images/optimized/navbar-logo-96.webp'
    assert logo.is_file() and logo.stat().st_size<10_000,('optimized navbar logo missing or oversized',logo)
    for path in ['index.html','en/index.html','en/gallery.html','en/litter-h.html']:
        source=(ROOT/path).read_text('utf-8')
        assert 'navbar-logo-96.webp' in source,('navbar logo not optimized',path)
    for path in ['en/gallery.html','en/litter-h.html']:
        source=(ROOT/path).read_text('utf-8')
        assert 'sizes="(max-width: 640px) 50vw,' in source,('two-column mobile gallery sizes missing',path)
    styles=(ROOT/'css/style.css').read_text('utf-8')+(ROOT/'css/editorial.css').read_text('utf-8')
    assert '@keyframes bgKennelDrift' in styles and 'animation: bgKennelDrift 100s linear infinite' in styles,('kennel background animation missing',)
    assert re.search(r'@media \(prefers-reduced-motion: reduce\)[^{]*\{[^}]*\.bg-kennel-pattern[^}]*animation:\s*none',styles),('kennel background animation ignores reduced motion',)
    routes=json.loads((ROOT/'content/routes.json').read_text('utf-8'));pages={}
    strings=json.loads((ROOT/'content/strings.json').read_text('utf-8'))
    assert strings['en'].keys()==strings['hr'].keys(),'Missing common translation'
    assert strings['en']['home_copy'].keys()==strings['hr']['home_copy'].keys(),'Missing homepage translation'
    for language in ['en','hr']:
        copy=strings[language]['home_copy']
        assert copy['intro'] and copy['title'].casefold() not in copy['intro'].casefold(),('homepage intro repeats its H1',language)
        required_terms={'en':('welcome','home','premantura'),'hr':('dobrodošli','dom','premanturi')}[language]
        assert all(term in copy['intro'].casefold() for term in required_terms),('homepage intro does not reflect its H1',language,required_terms)
    for key,copy in json.loads((ROOT/'content/page-copy.json').read_text('utf-8')).items():
        assert set(copy)=={'en','hr'},('missing paired hero translation',key)
    for route in routes:
        path=ROOT/route['path'];scan=Scan();source=path.read_text('utf-8');scan.feed(source);pages[path.resolve()]=scan
        assert len(scan.ids)==len(set(scan.ids)),('duplicate IDs',path)
        assert scan.navs==1 and scan.footers==1,('shared shell',path)
        assert all(current<=previous+1 for previous,current in zip(scan.headings,scan.headings[1:])),('heading level skip',path,scan.headings)
        assert scan.headings.count(1)==1,('page must have one H1',path,scan.headings)
        for anchor in re.findall(r'<a\b[^>]*class="[^"]*\bfacebook-link\b[^"]*"[^>]*>.*?</a>',source,re.S):
            assert len(re.findall(r'class="facebook-icon"',anchor))==1,('Facebook link must have one icon',path)
        for anchor in re.findall(r'<a\b[^>]*>.*?</a>',source,re.S):
            label=html.unescape(re.sub(r'<[^>]+>',' ',anchor))
            assert not re.search(r'[←→↑↓↗]',label),('decorative arrow in hyperlink',path,anchor)
        if route['lang']=='en':
            for crumb in re.findall(r'<nav class="breadcrumb"[^>]*>.*?</nav>',source,re.S):
                assert 'href="../"' not in crumb,('English breadcrumb points to Croatian root',path)
        assert not re.search(r'\bhref="/(?:en|hr)/',source),('root-absolute internal href breaks subdirectory mounts',path)
        assert re.search(r'<html\b[^>]*\blang="'+route['lang']+r'"',source),('missing or incorrect document language',path)
        assert re.search(r'<title>[^<]+</title>',source),('missing page title',path)
        assert '\u2014' not in source,('em dash in generated page',path)
        expected_titles={'index.html':'Matej’s Angels uzgajivačnica, Premantura','en/index.html':'Matej’s Angels, Family Kennel in Premantura'}
        if route['path'] in expected_titles:
            assert f"<title>{expected_titles[route['path']]}</title>" in source,('homepage title mismatch',path)
        assert re.search(r'<meta name="description" content="[^"]+"',source),('missing meta description',path)
        assert re.search(r'<meta name="viewport"',source),('missing responsive viewport',path)
        schema=re.search(r'<script type="application/ld\+json" id="site-seo">(.*?)</script>',source,re.S)
        if schema:assert json.loads(schema[1]).get('@context')=='https://schema.org',('invalid structured data',path)
        if route['path'] in {'index.html','en/index.html'}:assert schema,('missing homepage structured data',path)
        assert '{{' not in source,('unrendered template',path)
        assert route['pair'] in [r['path'] for r in routes],('missing language pair',path)
        reverse=next(r for r in routes if r['path']==route['pair'])
        assert reverse['pair']==route['path'] or route['path']=='hr/blog.html',('nonreciprocal language pair',route)
        for img in scan.images:
            assert 'alt' in img,('image alt',path,img.get('src'))
            assert not re.search(r'\w\?\w',img.get('alt','')),('broken image alt encoding',path,img.get('src'))
            if img.get('src'):assert img.get('width') and img.get('height'),('image dimensions',path,img.get('src'))
        text=re.sub(r'<(?:script|style)\b.*?</(?:script|style)>','',source,flags=re.S)
        text=re.sub(r'<[^>]+>',' ',text)
        assert not re.search(r'\w\?\w',text),('broken text encoding',path)
        if route['path'] in {'index.html','en/index.html'}:
            main=re.search(r'<main\b.*?</main>',source,re.S)[0]
            main=re.sub(r'<(?:script|style)\b.*?</(?:script|style)>',' ',main,flags=re.S)
            main=re.sub(r'<[^>]+>',' ',main)
            assert len(re.findall(r'\b[\w’\'-]+\b',html.unescape(main)))>=120,('homepage main content below 120 words',path)
    for path,scan in pages.items():
        for tag,ref in scan.refs:
            result=resolve(path,ref)
            if not result:continue
            dest,fragment=result
            assert dest.is_file(),('missing local target',path,ref)
            if fragment and dest in pages:assert fragment in pages[dest].ids,('missing anchor',path,ref)
        destinations={}
        for href,aria_label,text in scan.anchors:
            result=resolve(path,href)
            if not result or result[0] not in pages:continue
            label=(text or aria_label).casefold()
            if label:destinations.setdefault(label,set()).add(result[0])
        duplicate_labels={label:targets for label,targets in destinations.items() if len(targets)>1}
        assert not duplicate_labels,('internal anchor text points to different pages',path,duplicate_labels)
    for lang,listing,folder in [('en','our-dogs','dogs'),('hr','nasi-psi','psi')]:
        source=(ROOT/lang/(listing+'.html')).read_text('utf-8')
        cards=re.findall(r'<a href="(?:dogs|psi)/([^\"]+)" class="dog-card"[^>]*>(.*?)</a>',source,re.S)
        assert len(cards)==15,('missing dog cards',lang)
        for slug,card in cards:
            profile=(ROOT/lang/folder/(slug+'.html')).read_text('utf-8')
            rows=re.findall(r'<span class="stat-key">(.*?)</span>\s*<span class="stat-val">(.*?)</span>',profile,re.S)
            expected=next(value for key,value in rows if 'birth' in key.lower() or key.startswith('Datum'))
            date=re.search(r'class="dog-card-born">[br]\. ([^<]+)</span>',card)
            assert date and html.unescape(date[1])==html.unescape(expected),('card/profile birthdate mismatch',lang,slug)
    for lang,prefix,label in [('en','litter-','Colour(s)'),('hr','leglo-','Boja/e')]:
        for letter in 'abcdefgh':
            path=ROOT/lang/(prefix+letter+'.html')
            source=path.read_text('utf-8')
            summary=None
            for block in re.findall(r'<div class="litter-meta-item">(.*?)</div>',source,re.S):
                text=' '.join(html.unescape(re.sub(r'<[^>]+>',' ',block)).split())
                if text.startswith(label):
                    summary=[colour.strip() for colour in text[len(label):].split(',')]
                    break
            puppy_colours=list(dict.fromkeys(
                html.unescape(colour).strip()
                for colour in re.findall(r'<span class="badge-status color-[^"]+">([^<]+)</span>',source)
                if html.unescape(colour).strip().casefold() not in {'unknown','nepoznato'}
            ))
            assert summary is not None,('missing litter colour summary',path)
            assert len(summary)==len(set(summary)) and set(summary)==set(puppy_colours),('litter colour summary does not match puppy badges',path,summary,puppy_colours)
    for album in json.loads((ROOT/'content/litter-albums.json').read_text('utf-8')):
        letter=album['letter'].lower()
        for lang,path in [('en',ROOT/'en'/f'litter-{letter}.html'),('hr',ROOT/'hr'/f'leglo-{letter}.html')]:
            text=path.read_text('utf-8')
            localized_names=album['names'] if lang=='en' else album['names'].replace(' & ', ' i ')
            for puppy in re.split(r',\s*|\s*&\s*|\s+i\s+',localized_names):
                assert puppy.strip() in text,('litter album puppy name mismatch',path,puppy)
        hr_index=(ROOT/'hr/legla.html').read_text('utf-8')
        localized_names=album['names'].replace(' & ', ' i ')
        assert f'<p class="litter-album-names">{html.escape(localized_names)}</p>' in hr_index,('Croatian litter index names are not localized',letter)
    en_faq_count=len(re.findall(r'class="faq-q"',(ROOT/'en/faq.html').read_text('utf-8')))
    hr_faq_count=len(re.findall(r'class="faq-q"',(ROOT/'hr/faq.html').read_text('utf-8')))
    assert en_faq_count==hr_faq_count,('EN/HR FAQ question count mismatch',en_faq_count,hr_faq_count)
    sitemap={item.text for item in ET.parse(ROOT/'sitemap.xml').getroot().iter() if item.tag.endswith('}loc')}
    canonical_urls=set()
    canonical_by_path={}
    for route in routes:
        source=(ROOT/route['path']).read_text('utf-8')
        canonical=re.search(r'<link rel="canonical" href="([^"]+)"',source)[1]
        canonical_by_path[route['path']]=canonical
        assert canonical.startswith('https://matejsangels.com/'),('canonical host',route)
        assert len(re.findall('rel="canonical"',source))==1,('duplicate canonicals',route)
        if route.get('canonical_path',route['path'])==route['path'] and not re.search(r'<meta name="robots" content="[^"]*noindex',source):canonical_urls.add(canonical)
    routes_by_path={route['path']:route for route in routes}
    for route in routes:
        source=(ROOT/route['path']).read_text('utf-8')
        alternates=re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)"',source)
        pair=routes_by_path[route['pair']]
        english=route if route['lang']=='en' else pair
        expected={
            route['lang']:canonical_by_path[route['path']],
            pair['lang']:canonical_by_path[route['pair']],
            'x-default':canonical_by_path[english['path']],
        }
        assert len(alternates)==3 and dict(alternates)==expected,('invalid or incomplete hreflang alternates',route,alternates,expected)
    assert sitemap==canonical_urls,('sitemap and canonical routes differ',sitemap^canonical_urls)
    llms_text=(ROOT/'llms.txt').read_text('utf-8')
    assert '\u2014' not in llms_text,('em dash in llms.txt')
    llms_links=set(re.findall(r'\]\((https://matejsangels\.com/[^)]+)\)',llms_text))
    assert llms_links <= sitemap | {'https://matejsangels.com/sitemap.xml','https://matejsangels.com/robots.txt'},('invalid llms.txt link',llms_links-sitemap)
    config=ROOT/'deploy/apache.htaccess'
    assert 'AddOutputFilterByType DEFLATE' in config.read_text('utf-8'),('missing text compression rule',config)
    print(f'Validated {len(pages)} pages: SEO metadata, links, anchors, media, IDs, shells and paired translations.')
if __name__=='__main__':main()
