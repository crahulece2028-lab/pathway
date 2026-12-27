"""Offline career regression against local source or a release bundle."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

url=Path(os.environ.get("ENTRY","index.html")).resolve().as_uri()
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
    for width in (360,390,768,1366):
        page=browser.new_page(viewport={'width':width,'height':820})
        page.set_default_timeout(3000)
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.route('https://**/*',lambda r:r.abort())
        page.clock.set_fixed_time('2026-12-27T12:00:00Z')
        page.goto(url)
        def action(k):return page.locator('[data-career="'+k+'"]')
        def select(k,v):page.locator('[data-csel="'+k+'"]').select_option(v)
        def click(name):page.get_by_role('button',name=name,exact=True).click()
        def fit():
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth && [...document.querySelectorAll('.career-pair>div,nav button')].every(e=>e.scrollWidth<=e.clientWidth+1)"),width
        assert page.evaluate("""()=>careers.length===new Set(careers.map(r=>r.id)).size&&careers.every(r=>careerSources[r.occupation]&&learning[r.resource]&&r.related.every(id=>careers.some(c=>c.id===id)))&&openings.every(j=>j.roles.every(id=>careers.some(r=>r.id===id)))""")
        assert page.evaluate("""()=>{const j=openings[0];return available(j)&&!available({...j,closed:true})&&!available({...j,deadline:'2026-12-25T12:00:00Z'})&&!available({...j,deadline:'invalid'})&&!available(j,Date.parse('2027-01-03'))}""")
        fit()
        for i in [0,1]:
            page.locator('.tile').nth(i).click()
            if i==1:
                select('focus','Commerce')
                assert 'Bachelor of Commerce' in page.locator('#list .grid').first.inner_text()
            action('explore').click()
            assert not action('jobs').count()
            action('open').first.click()
            assert not action('jobs').count()
            click('Home')
        page.locator('.tile').nth(2).click()
        select('focus','ECE')
        select('aim','Jobs')
        action('explore').click()
        assert page.locator('.career-grid').first.locator('article').count()==6
        fit()
        action('jobs').click()
        assert page.locator('#openings article:visible').count()==1
        assert 'IIT or NIT' in page.locator('#openings article').first.inner_text()
        select('jobs-year','2027')
        assert 'No verified openings' in page.locator('#openings').inner_text()
        select('jobs-year','All')
        select('jobs-mode','Remote')
        assert 'No verified openings' in page.locator('#openings').inner_text()
        action('jobs-clear').click()
        select('jobs-type','Internship')
        select('jobs-city','Hyderabad')
        select('jobs-level','Fresher')
        select('jobs-sector','Technology')
        select('jobs-year','2027')
        assert page.locator('#openings article a').get_attribute('href').startswith('https://www.amazon.jobs/')
        fit()
        action('back').click()
        action('study').click()
        select('work','pcb')
        fit()
        action('back').click()
        page.locator('#role-query').fill('KiCad')
        assert page.locator('.career-card').count()==1
        action('open').click()
        assert 'Learning roadmap' in page.locator('main').inner_text()
        assert page.locator('main a[href*="onetonline"]').count()
        action('save').click()
        action('compare').click()
        def add_role(name):
            page.locator('#compare-search').fill(name)
            action('add-role').first.click()
        add_role('Accounts Assistant')
        add_role('Market Research Analyst')
        assert page.locator('#compare-picked button').count()==2
        assert not page.locator('.cpick').count()
        assert page.locator('#career-compare').is_visible()
        fit()
        action('remove-role').first.click()
        action('remove-role').first.click()
        for role in ['Embedded Systems','VLSI','Telecom']:add_role(role)
        assert page.locator('#compare-search').is_hidden()
        assert page.locator('#compare-picked button').count()==3
        if width<768:
            x,y=page.locator('.career-pair').first.locator('> div').evaluate_all('els=>els.slice(0,2).map(e=>e.getBoundingClientRect().y)')
            assert y>x
        fit()
        click('Dark theme')
        fit()
        action('share').click()
        link=page.get_by_label('Shortlist link').input_value()
        assert link.endswith('#list=career%3Aembedded,career%3Avlsi,career%3Atelecom')
        page.keyboard.press('Escape')
        with page.expect_download() as d:action('pdf').click()
        assert d.value.path().read_bytes().startswith(b'%PDF')
        page.reload()
        click('Shortlist 1')
        assert 'PCB Design Engineer' in page.locator('main').inner_text()
        page.goto(url+link[link.index('#'):])
        click('Compare these careers')
        fit()
        click('Colleges')
        page.get_by_label('Search campuses').fill('MGIT')
        click('View campus')
        action('programme').first.click()
        assert page.locator('.career-grid').first.locator('article').count() in (4,6)
        click('Courses')
        page.get_by_label('Search',exact=True).fill('MGIT')
        page.locator('#list article').first.get_by_text('Details',exact=False).click()
        action('course').click()
        assert page.locator('.career-grid').count()
        click('Home')
        page.locator('.tile').nth(1).click()
        assert page.evaluate("()=>{prefs.marks=1;return assess(paths[5]).caution}")
        assert page.evaluate("""()=>{
          const job=openings.find(j=>j.id.startsWith('bosch-'))
          const status={checked:'2026-12-27',states:Object.fromEntries([...monitored].map(k=>[k,'confirmed']))}
          status.states[job.id]='hidden'
          updateStatus(status)
          if(available(job))return false
          status.states[job.id]='confirmed'
          updateStatus(status)
          if(!available(job))return false
          try{updateStatus({...status,checked:'2030-01-01'});return false}catch{return true}
        }""")
        assert not errors,errors
        print(width,'career checks passed')
        page.close()
    browser.close()
