"""Local HTTP candidate, Android-sized touch screens and throttled mobile data."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from pathlib import Path
from tempfile import TemporaryDirectory
from functools import partial
from playwright.sync_api import sync_playwright
import subprocess, os, shutil

root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp, sync_playwright() as pw:
    if os.getenv('ENTRY') or not (root/'preview.py').exists():
        shutil.copyfile(os.getenv('ENTRY',root/'index.html'),tmp+'/index.html')
    else:
        subprocess.run(['python',str(root/'preview.py'),tmp+'/index.html'],check=True)
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=tmp))
    Thread(target=server.serve_forever,daemon=True).start()
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
    for width in (360,390):
        page=browser.new_page(viewport={'width':width,'height':800},has_touch=True,is_mobile=True,device_scale_factor=2)
        page.route('https://**/*',lambda r:r.abort())
        page.set_default_timeout(20000)
        client=page.context.new_cdp_session(page)
        client.send('Network.enable')
        client.send('Network.emulateNetworkConditions',dict(offline=False,latency=300,downloadThroughput=125000,uploadThroughput=62500,connectionType='cellular4g'))
        client.send('Emulation.setCPUThrottlingRate',{'rate':4})
        page.goto('http://127.0.0.1:'+str(server.server_port))
        def tap(k):page.locator('[data-career="'+k+'"]:visible').first.tap()
        def fit():assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert 'Find your next course' in page.locator('.intro').inner_text()
        page.locator('.tile').nth(1).tap()
        page.locator('[data-csel=focus]').select_option('Commerce')
        assert page.locator('#list article:visible').count()==1
        assert page.locator('#list details:not([open])').count()
        tap('browse-branch')
        assert 'Shri Ram' in page.locator('#campuses').inner_text()
        page.get_by_role('button',name='Careers',exact=True).tap()
        page.locator('[data-csel=field]').select_option('Business')
        tap('save')
        tap('compare')
        for name in ['Accounts Assistant','Market Research Analyst']:
            page.locator('#compare-search').fill(name)
            tap('add-role')
        fit()
        assert page.locator('.career-pair').first.is_visible()
        page.reload()
        page.get_by_role('button',name='Shortlist 1').tap()
        assert 'Accounts Assistant' in page.locator('main').inner_text()
        fit()
        print(width,'touch and throttled network passed')
        page.close()
    browser.close()
    server.shutdown()
