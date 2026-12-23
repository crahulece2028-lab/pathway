"""Offline regression: no Supabase requests, no account actions."""
import os, shutil, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
out=Path(os.getenv('CAPTURES',tempfile.mkdtemp()))
out.mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
    for width in (390,1280):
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
        for q,n in [('medchal malkajgiri',6),('Gandipet',2),('Rangareddy',6),('kandlakoya',4),('BVRW',1),('NoSuchCollege',0),('mgit',1)]:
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
            if width==390:
                assert b['y']>=a['y']+a['height']-1
                assert a['width']>300 and abs(a['x']-b['x'])<1
            else:
                assert b['x']>a['x']+a['width']-1
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth && [...document.querySelectorAll(".pair>div")].every(x=>x.scrollWidth<=x.clientWidth)')
        fee=page.locator('#comparison .cf').filter(has=page.get_by_text('Tuition',exact=True))
        assert '1,67,000' in fee.inner_text() and '5,00,000' in fee.inner_text()
        fee.evaluate("x=>x.scrollIntoView()")
        page.screenshot(path=out/f'compare-{width}.png')
        click('Remove ECE')
        assert page.locator('#comparison').count()==0
        click('Explore paths')
        assert page.locator('#list article').count()>0
        page.get_by_label('Search',exact=True).fill('MGIT')
        page.locator('#list article').first.get_by_text('Details',exact=False).first.click()
        click('View engineering campus')
        assert 'Mahatma Gandhi' in page.locator('.cc h1').inner_text()
        page.get_by_role('button',name='Dark theme').click()
        assert page.locator('html').get_attribute('data-theme')=='dark'
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.get_by_role('button',name='Dark theme').click()
        click('My guide')
        page.reload()
        assert not page.locator('#account').is_visible()
        click('Colleges')
        assert page.get_by_text('College shortlist (0)',exact=True).is_visible()
        assert not errors,errors
        print(width,'px guest flow passed')
        page.close()
    browser.close()
