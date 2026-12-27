"""Offline regression: no Supabase requests, no account actions."""
import os, tempfile
from urllib.parse import urlsplit, unquote
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
out=Path(os.getenv('CAPTURES',tempfile.mkdtemp()))
out.mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
    for width in (360,390,768,1366):
        page=browser.new_page(viewport={'width':width,'height':844})
        page.set_default_timeout(3000)
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.route('https://**/*',lambda r:r.abort())
        page.goto(Path(os.getenv('ENTRY',root/'index.html')).resolve().as_uri())
        def click(label):
            page.get_by_role('button',name=label,exact=True).click()
        def capture(name):
            page.evaluate('window.scrollTo(0,0)')
            page.screenshot(path=out/f'{name}-{width}.png')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),name
        assert not page.locator('#account').is_visible()
        assert page.locator('.tile').count()==6
        if width==1366:assert page.locator('.tile').last.bounding_box()['y']+page.locator('.tile').last.bounding_box()['height']<=768
        if width<768:
            assert page.locator('nav').evaluate("n=>getComputedStyle(n).position==='fixed'")
            assert all(b.bounding_box()['height']>=48 and b.bounding_box()['width']>=48 for b in page.locator('nav button').all())
            page.evaluate('window.scrollTo(0,document.body.scrollHeight)')
            assert page.locator('#site-footer').evaluate("f=>f.getBoundingClientRect().bottom<=document.querySelector('nav').getBoundingClientRect().top+1")
            page.evaluate('window.scrollTo(0,0)')
        page.keyboard.press('Tab')
        assert page.evaluate("document.activeElement.matches(':focus-visible')")
        click('Sign in')
        dialog=page.locator('#account')
        assert dialog.is_visible() and '18' not in dialog.inner_text()
        click('Continue with Google')
        assert '18 or older' in dialog.inner_text()
        click('Back')
        click('Continue with email')
        click('Forgot password?')
        assert 'Reset password' in dialog.inner_text()
        click('Back')
        click('Create an email account')
        click('I’m 18 or older · Continue')
        assert dialog.locator('input[type=email]').is_visible()
        click('Continue as guest')
        click('Colleges')
        capture('directory')
        notice=page.locator('#site-footer .site-notice')
        assert notice.is_visible() and '© 2026 Pathway. All rights reserved.' in notice.inner_text()
        assert notice.evaluate('el=>el.scrollWidth<=el.clientWidth')
        notice.screenshot(path=out/f'footer-{width}.png')
        assert page.locator('.cc article').count()==6
        total=page.evaluate('Object.keys(window.pathwayData.colleges).length')
        assert total>=50
        seen=[]
        while True:
            seen.extend(page.locator('.cc article button').evaluate_all('xs=>xs.map(x=>x.dataset.id)'))
            if page.get_by_role('button',name='Next',exact=True).is_disabled():
                break
            click('Next')
        assert len(set(seen))==len(seen)==total
        click('Previous')
        page.get_by_label('District',exact=True).select_option(label='Hyderabad')
        assert all('Hyderabad district' in v for v in page.locator('.cc article .meta').all_inner_texts())
        assert '1–' in page.locator('#campuses [role=status]').inner_text()
        click('Hyderabad area')
        page.get_by_label('State',exact=True).select_option(label='Telangana')
        page.get_by_label('Branch',exact=True).select_option(label='ECE')
        page.get_by_label('Admission route').select_option(label='JEE Main')
        assert page.locator('.cc article').count()==1
        click('Clear filters')
        search=page.get_by_label('Search campuses')
        for q,n in [('NIT Trichy',1),('IIT Bombay',1),('Kozhikode',1),('medchal malkajgiri',6),('Gandipet',2),('Rangareddy',6),('kandlakoya',4),('BVRW',1),('NoSuchCollege',0),('mgit',1)]:
            search.fill(q)
            assert page.locator('.cc article').count()==n,q
        click('View campus')
        capture('profile')
        assert '5,862' in page.locator('main').inner_text() or '5862' in page.locator('main').inner_text()
        click('Shortlist CSE')
        click('Back to colleges')
        search.fill('iiit-h')
        click('View campus')
        click('Shortlist ECE')
        click('College shortlist (2)')
        for i in range(2):
            page.locator('.cmarks input').nth(i).check()
        click('Compare programmes')
        pairs=page.locator('.pair')
        assert pairs.count()>=10
        for row in pairs.all():
            a,b=[e.bounding_box() for e in row.locator(':scope > div').all()]
            if width<768:
                assert b['y']>=a['y']+a['height']-1
                assert a['width']>260 and abs(a['x']-b['x'])<1
            else:
                assert b['x']>a['x']+a['width']-1
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth && [...document.querySelectorAll(".pair>div")].every(x=>x.scrollWidth<=x.clientWidth)')
        fee=page.locator('#comparison .cf').filter(has=page.get_by_text('Tuition',exact=True))
        assert '1,67,000' in fee.inner_text() and '5,00,000' in fee.inner_text()
        fee.evaluate("x=>x.scrollIntoView()")
        page.screenshot(path=out/f'compare-{width}.png')
        click('Remove ECE')
        assert page.locator('#comparison').count()==0
        click('Courses')
        assert page.locator('#list article').count()>0
        page.get_by_label('Search',exact=True).fill('MGIT')
        page.locator('#list article').first.get_by_text('Details',exact=False).first.click()
        click('View engineering campus')
        assert 'Mahatma Gandhi' in page.locator('.cc h1').inner_text()
        page.get_by_role('button',name='Dark theme').click()
        assert page.locator('html').get_attribute('data-theme')=='dark'
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.get_by_role('button',name='Dark theme').click()
        click('Home')
        page.reload()
        assert not page.locator('#account').is_visible()
        click('Colleges')
        assert page.get_by_text('College shortlist (1)',exact=True).is_visible()
        assert not errors,errors
        print(width,'px guest flow passed')
        page.close()
    browser.close()

# Check a second launch against the same local browser profile.
url='https://pathwayguide.me/pathway/'
entry=Path(os.getenv('ENTRY',Path(__file__).resolve().parents[1]/'index.html')).resolve()
def intercept(route):
    parts=urlsplit(route.request.url)
    if parts.hostname=='pathwayguide.me' and parts.path=='/pathway/':
        return route.fulfill(path=entry)
    if parts.hostname=='pathwayguide.me' and parts.path.split('/')[-1] in ('colleges.js','careers.js','opportunities.js','career-data.js','colleges.css','directory-data.js','pathway-auth-sdk.js'):
        return route.fulfill(path=entry.parent/parts.path.split('/')[-1])
    route.abort()
with tempfile.TemporaryDirectory() as profile,sync_playwright() as pw:
 def launch():
    b=pw.chromium.launch_persistent_context(profile,executable_path=os.getenv('CHROMIUM'),viewport={'width':360,'height':800},permissions=['clipboard-read','clipboard-write'])
    b.route('**/*',intercept)
    p=b.new_page()
    p.set_default_timeout(4000)
    p.goto(url)
    return b,p
 b,p=launch()
 def click(name):p.get_by_role('button',name=name,exact=True).click()
 def saved():return p.evaluate('JSON.parse(localStorage.getItem("pathway:guest-public-ids:v1"))')
 assert not p.locator('dialog[open]').count()
 for i in range(6):
    p.locator('.tile').nth(i).click()
    assert p.locator('#list').is_visible()
    click('Home')
 click('How we check our information')
 assert p.get_by_role('heading',name='About Pathway').is_visible()
 click('Home')
 click('Explore colleges')
 assert p.get_by_role('button',name='Hyderabad area').get_attribute('aria-pressed')=='false'
 p.get_by_label('Search campuses').fill('MGIT')
 click('View campus')
 click('Shortlist CSE')
 assert p.locator('#save-note').inner_text()=='Saved on this device.'
 click('Courses')
 p.get_by_label('Search',exact=True).fill('MGIT')
 p.locator('#list .save').first.click()
 ids=saved()
 assert len(ids)==2 and ids[0].startswith('v1-') and ids[1]=='tg:MGIT:CSE',ids
 b.close()
 b,p=launch()
 click('Shortlist 2')
 assert saved()==ids and p.locator('#list article').count()==1
 assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
 with p.expect_download() as event:click('Download as PDF')
 pdf=event.value.path().read_bytes()
 assert pdf.startswith(b'%PDF') and pdf.endswith(b'%%EOF')
 if os.getenv('CAPTURES'):event.value.save_as(Path(os.environ['CAPTURES'])/'sample.pdf')
 click('Share shortlist')
 link=p.get_by_label('Shortlist link').input_value()
 assert unquote(link)==url+'#list='+','.join(ids)
 assert unquote(p.get_by_role('link',name='WhatsApp').get_attribute('href'))=='https://wa.me/?text='+link
 click('Copy link')
 assert p.evaluate('navigator.clipboard.readText()')==link
 p.keyboard.press('Escape')
 p.once('dialog',lambda d:d.accept())
 click('Clear saved choices')
 assert saved()==None
 p.goto(link)
 p.get_by_role('heading',name='Shared shortlist').wait_for()
 assert p.locator('.shared-items button').count()==2 and saved()==None
 p.keyboard.press('Escape')
 p.goto(url+'#list=%3Cimg%3E,constructor,__proto__,v1-99999')
 assert p.locator('.shared-items button').count()==0 and saved()==None
 p.keyboard.press('Escape')
 p.reload()
 assert p.get_by_role('button',name='Shortlist 0').is_visible()
 b.close()
 print('Restart, all stages, guest IDs, PDF, WhatsApp URL, copy, clear and link isolation passed')

# Only local fixtures. Intercept every request, including Google navigation.
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
 cloud={'profile':None,'choices':[],'paths':[],'programmes':[],'careers':[]}
 for approval in ['pending','verified','restore','google']:
    calls=[]
    def fixture(route):
        req=route.request
        part=urlsplit(req.url)
        if part.hostname=='pathwayguide.me':
            if part.path.endswith('/pathway-auth-sdk.js'):
                calls.append('sdk')
                return route.fulfill(path=entry.parent/'pathway-auth-sdk.js')
            return intercept(route)
        if req.method=='OPTIONS':
            return route.fulfill(status=204,headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'*','Access-Control-Allow-Methods':'POST, GET'})
        op=part.path.split('/')[-1]
        calls.append(op)
        if op=='authorize':
            assert 'provider=google' in part.query
            return route.fulfill(body='Simulated Google redirect')
        if op=='pathway_courses':return route.abort()
        profile={'id':'fixture','email':'test@example.invalid','user_metadata':{'name':'Fixture'}}
        responses={'token':{'access_token':'fixture-session','refresh_token':'fixture-refresh','expires_in':3600,'token_type':'bearer','user':profile},
                   'pathway_adult_review':{'status':'verified' if approval=='restore' else approval,'reference':'sample'},'pathway_guide_v3':cloud,'pathway_actions':False,'user':profile}
        if op=='pathway_store_guide_v3':
            assert req.post_data_json['previous']==cloud
            cloud.update(req.post_data_json['payload'])
            responses[op]=cloud
        if op not in responses:return route.abort()
        route.fulfill(json=responses[op],headers={'access-control-allow-origin':'*','access-control-expose-headers':'*'})
    p=browser.new_page()
    p.set_default_timeout(5500)
    p.route('**/*',fixture)
    p.goto(url)
    assert 'sdk' not in calls
    p.get_by_text('Retry course updates').wait_for()
    click('Sign in')
    if approval=='google':
        click('Continue with Google')
        assert 'authorize' not in calls
        click('I’m 18 or older · Continue')
        p.get_by_text('Simulated Google redirect').wait_for()
        assert 'authorize' in calls
    else:
        click('Continue with email')
        p.locator('#account input[name=email]').fill('test@example.invalid')
        p.locator('#account input[name=password]').fill('local-fixture-only')
        p.locator('#account button[type=submit]').click()
        if approval=='pending':
            p.get_by_text('Age review pending',exact=False).wait_for()
            assert not p.get_by_role('button',name='Save guide').is_visible()
            assert 'pathway_guide_v3' not in calls
        else:
            p.get_by_role('button',name='Save guide').wait_for()
            assert calls.index('pathway_adult_review')<calls.index('pathway_guide_v3')
            if approval=='verified':
                p.keyboard.press('Escape')
                p.evaluate("Shortlist.merge(['v1-1','nirf:IR-E-U-0237:CSE','career:embedded'])")
                p.on('dialog',lambda d:d.accept())
                click('Save guide')
                p.get_by_text('Guide saved.',exact=False).wait_for()
                assert cloud['careers']==['career:embedded']
                assert cloud['paths']==['v1-1'] and cloud['programmes']==['nirf:IR-E-U-0237:CSE']
            else:
                p.get_by_text('Guide restored.',exact=False).wait_for()
                assert p.evaluate('Shortlist.ids()')==['v1-1','nirf:IR-E-U-0237:CSE','career:embedded']
            assert p.evaluate("localStorage.getItem('pathway:guest-public-ids:v1')") is None
    assert calls.count('sdk')==1 and calls.count('pathway_store_guide_v3')==int(approval=='verified')
    print(approval,'local account fixture passed')
    p.close()
 browser.close()
