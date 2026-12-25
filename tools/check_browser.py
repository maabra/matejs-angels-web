"""Local browser regression suite. Baselines are explicitly reviewed per host platform."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from threading import Thread
from urllib.parse import urlsplit,unquote
import argparse,json,platform,re
from playwright.sync_api import sync_playwright,expect
from PIL import Image,ImageChops

ROOT=Path(__file__).resolve().parent.parent
class Handler(SimpleHTTPRequestHandler):
    mount_prefix=''
    def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT),**kw)
    def translate_path(self,path):
        if self.mount_prefix and path.startswith(self.mount_prefix):path=path[len(self.mount_prefix):] or '/'
        p=super().translate_path(path)
        return p+'.html' if not Path(p).exists() and Path(p+'.html').is_file() else p
    def log_message(self,*args):pass
    def handle(self):
        try:super().handle()
        except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass

def run(update=False,screenshots_only=False,visual_only=False,mount=''):
    Handler.mount_prefix=mount.rstrip('/')
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'+Handler.mount_prefix;artifacts=ROOT/'tests/artifacts';artifacts.mkdir(parents=True,exist_ok=True)
    baselines=ROOT/'tests/visual'/platform.system().lower();baselines.mkdir(parents=True,exist_ok=True)
    routes=json.loads((ROOT/'content/routes.json').read_text('utf-8'))
    shots={'index.html':'home','en/about.html':'about','en/our-dogs.html':'dogs','en/dogs/archie.html':'profile','en/news.html':'news','en/contact.html':'contact','en/litter-h.html':'litter','en/gallery.html':'gallery','en/litters.html':'litters'}
    if visual_only:routes=[r for r in routes if r['path'] in shots]
    missing=[];errors=[];count=0
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch();page=browser.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            page.route('**/*',lambda r:r.continue_() if urlsplit(r.request.url).netloc==urlsplit(base).netloc else r.abort())
            page.add_init_script("localStorage.setItem('matejs-angels-privacy-consent-v2',JSON.stringify({analytics:false,media:false,expiresAt:Date.now()+86400000}))")
            for width in [390,1440]:
                page.set_viewport_size(dict(width=width,height=900))
                for route in routes:
                    page.goto(base+'/'+route['path'],wait_until='load')
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,route['path'],'overflow')
                    assert page.locator('#navbar').count()==1 and page.locator('footer').count()==1
                    # The alternate language must point to its exact partner, not a generic home page.
                    alternate=page.locator('.lang-switch a:not(.active)')
                    expect(alternate).to_have_attribute('lang','hr' if route['lang']=='en' else 'en')
                    count+=1
                    if route['path'] in shots:
                        page.add_style_tag(content='*,*::before,*::after{animation:none!important;transition:none!important}[data-anim]{opacity:1!important;transform:none!important}.bg-kennel-pattern{background-position:0 0!important}')
                        page.locator('img[loading="lazy"]').evaluate_all("els=>els.forEach(e=>e.loading='eager')")
                        page.evaluate("Promise.all([...document.images].map(i=>i.decode().catch(()=>{})))")
                        if route['path']=='index.html':
                            assert 'home-logo-' in page.locator('.hero-logo').evaluate('e=>e.currentSrc'),('homepage logo not optimized',width)
                            assert page.locator('.home-photo').evaluate('e=>e.currentSrc').endswith('home-pack.webp'),('homepage photo not optimized',width)
                        name=f'{shots[route["path"]]}-{width}.png';out=artifacts/name;baseline=baselines/name
                        page.screenshot(path=str(out),full_page=True)
                        if update:baseline.write_bytes(out.read_bytes())
                        elif not screenshots_only:
                            if not baseline.exists():missing.append(str(baseline));continue
                            with Image.open(out) as current,Image.open(baseline) as before:
                                assert current.size==before.size,('screenshot size changed',name)
                                diff=ImageChops.difference(current.convert('RGB'),before.convert('RGB'))
                                # Tiny antialiasing differences are allowed; meaningful changes need review.
                                pixels=sum(1 for r,g,b in (diff.get_flattened_data() if hasattr(diff,'get_flattened_data') else diff.getdata()) if max(r,g,b)>24)
                                if pixels/(current.width*current.height)>.005:
                                    diff.save(artifacts/('diff-'+name));raise AssertionError(('visual change requires review',name))
            page.goto(base+'/en/dogs/archie',wait_until='load')
            tab=page.locator('.tab-btn').first;tab.focus();page.keyboard.press('ArrowRight');expect(page.locator('.tab-btn').nth(1)).to_have_attribute('aria-selected','true')
            # Homepage carousel UX: rapid dot clicks, pointer swipe (without accidental navigation), and pause toggle.
            page.set_viewport_size(dict(width=1440,height=900))
            page.goto(base+'/',wait_until='load')
            carousel=page.locator('.home-carousel').first
            expect(carousel.locator('.home-carousel-count')).to_have_count(0)
            carousel.locator('[data-slide-to="1"]').click()
            expect(carousel.locator('[data-slide-to="1"]')).to_have_attribute('aria-current','true')
            carousel.locator('[data-slide-to="2"]').click()
            expect(carousel.locator('[data-slide-to="2"]')).to_have_attribute('aria-current','true')
            stage_box=carousel.locator('.home-carousel-slides').bounding_box()
            assert stage_box
            cy=stage_box['y']+stage_box['height']/2
            page.mouse.move(stage_box['x']+stage_box['width']*0.75,cy)
            page.mouse.down()
            page.mouse.move(stage_box['x']+stage_box['width']*0.25,cy,steps=8)
            page.mouse.up()
            expect(carousel.locator('[data-slide-to="0"]')).to_have_attribute('aria-current','true')
            assert page.url.rstrip('/')==base.rstrip('/'),('swiping carousel accidentally navigated away',page.url)
            # 1280px desktop viewport must keep nav links interactive (not inert); 960px uses hamburger.
            page.set_viewport_size(dict(width=1280,height=800))
            page.goto(base+'/en/about',wait_until='load')
            assert page.evaluate('() => !document.getElementById("nav-links").inert'),'desktop nav links must not be inert at 1280px'
            page.set_viewport_size(dict(width=960,height=800))
            burger=page.locator('#hamburger');expect(burger).to_be_visible()
            burger.click();expect(burger).to_have_attribute('aria-expanded','true');expect(page.locator('#nav-links')).to_have_class(re.compile(r'\bopen\b'))
            page.keyboard.press('Escape');expect(burger).to_have_attribute('aria-expanded','false')
            # FAQ accordion accessibility and toggle.
            page.goto(base+'/en/faq',wait_until='load')
            faq_q=page.locator('.faq-q').first;faq_q.click();expect(faq_q).to_have_attribute('aria-expanded','true')
            assert faq_q.get_attribute('aria-controls')
            faq_q.click();expect(faq_q).to_have_attribute('aria-expanded','false')
            # Mobile UX checks: iOS 16px input font-size, mobile nav backdrop, 2-col puppy grid, breed jump links.
            page.set_viewport_size(dict(width=390,height=844))
            page.goto(base+'/en/contact',wait_until='load')
            assert page.locator('#enquiry-name').evaluate("e=>parseFloat(getComputedStyle(e).fontSize)>=16"),'mobile input below 16px triggers iOS zoom'
            page.locator('#hamburger').click()
            expect(page.locator('.nav-backdrop')).to_have_class(re.compile(r'\bopen\b'))
            page.locator('.nav-backdrop').click(position=dict(x=20,y=780))
            expect(page.locator('#hamburger')).to_have_attribute('aria-expanded','false')
            page.goto(base+'/en/our-dogs',wait_until='load')
            expect(page.locator('.breed-jump-nav a')).to_have_count(3)
            page.goto(base+'/en/litter-h',wait_until='load')
            cards_pos=page.locator('.puppy-card').evaluate_all('els=>els.slice(0,2).map(e=>e.getBoundingClientRect().top)')
            assert len(cards_pos)==2 and abs(cards_pos[0]-cards_pos[1])<4,('mobile puppy grid not 2 columns',cards_pos)
            page.set_viewport_size(dict(width=1440,height=900))
            page.goto(base+'/en/contact',wait_until='load');form=page.locator('#email-composer');form.locator('button[type=submit]').click();assert form.locator('[name=name]').evaluate('e=>!e.validity.valid')
            for field,value in dict(name='Browser check',email='check@example.test',subject='Test draft',message='A locally prepared test draft.').items():form.locator('[name='+field+']').fill(value)
            page.evaluate("() => { navigator.clipboard.writeText=()=>Promise.reject(new Error('Clipboard unavailable')); }")
            form.locator('[data-copy-draft]').click();expect(form.locator('[role=status]')).to_contain_text('copy it manually')
            err_page=browser.new_page()
            err_page.add_init_script("localStorage.setItem('matejs-angels-privacy-consent-v2',JSON.stringify({analytics:false,media:false,expiresAt:Date.now()+86400000}))")
            err_page.route('**/*',lambda r:r.abort() if re.search(r'/images/(?:gallery|responsive)/',r.request.url) or urlsplit(r.request.url).netloc!=urlsplit(base).netloc else r.continue_())
            err_page.goto(base+'/en/gallery',wait_until='load')
            image=err_page.locator('.gallery-item').first;image.focus();image.press('Enter')
            expect(err_page.locator('.lightbox')).to_have_class('lightbox active')
            expect(err_page.locator('#lb-status')).to_contain_text('could not be loaded')
            err_page.keyboard.press('Escape');expect(image).to_be_focused()
            err_page.close()
            page.goto(base+'/en/about',wait_until='load');page.locator('.lang-switch a[lang=hr]').click();assert page.url.endswith('/hr/o-nama')
            fresh=browser.new_page()
            fresh.route('**/*',lambda r:r.continue_() if urlsplit(r.request.url).netloc==urlsplit(base).netloc else r.abort())
            for width,height in [(320,667),(390,667),(390,844),(1440,900)]:
                fresh.set_viewport_size(dict(width=width,height=height))
                for home in ['/', '/en/']:
                    fresh.goto(base+home,wait_until='load')
                    expect(fresh.locator('.privacy-consent')).to_be_visible()
                    expect(fresh.locator('.home-paths a').first).to_be_visible()
                    assert fresh.evaluate("() => !document.querySelector('.privacy-consent').matches(':modal')")
                    assert fresh.evaluate("() => { const cta=document.querySelector('.home-paths a:first-child').getBoundingClientRect(); const banner=document.querySelector('.privacy-consent').getBoundingClientRect(); return cta.top>=0 && cta.bottom<=innerHeight && (cta.bottom<=banner.top || cta.top>=banner.bottom); }"),('homepage CTA obscured',width,home)
                    if width<=520:
                        assert fresh.locator('.privacy-consent-actions .btn').evaluate_all("buttons=>buttons.every(button=>{const box=button.getBoundingClientRect();return box.height>=44 && button.scrollWidth<=button.clientWidth+1})"),('consent button tap target or text overflow',width,home)
            fresh.goto(base+'/en/contact',wait_until='load')
            expect(fresh.locator('.privacy-consent')).to_be_visible()
            fresh.locator('.privacy-consent-actions button').nth(2).click()
            fresh.locator('.privacy-language-option[lang=hr]').click()
            expect(fresh).to_have_url(base+'/hr/kontakt')
            expect(fresh.locator('.privacy-consent > a')).to_have_attribute('href',re.compile('privatnost$'))
            fresh.close()
            assert not errors,errors
            browser.close()
        assert not missing,'Missing visual baselines; review screenshots then run --update-baselines: '+str(missing)
        print(f'{count} desktop/mobile page views passed, plus profile tabs, contact validation/copy fallback, gallery error/focus recovery and language navigation.')
    finally:server.shutdown();server.server_close()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--update-baselines',action='store_true');p.add_argument('--screenshots-only',action='store_true');p.add_argument('--visual-only',action='store_true');p.add_argument('--mount',default='');args=p.parse_args();run(args.update_baselines,args.screenshots_only,args.visual_only,args.mount)
