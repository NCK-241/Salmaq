"""Isolated end-to-end test. Run using Python with Playwright and installed Chrome."""
import tempfile,os,subprocess,sys,time,socket,json
from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.request import urlopen
os.chdir(Path(__file__).parent)
out=Path(os.getenv('SALMAQ_SHOTS','../screenshots'))
out.mkdir(exist_ok=True)
def run(base):
 with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome')
    p=browser.new_page(viewport={'width':1140,'height':780},device_scale_factor=1.5)
    p.set_default_timeout(6000)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('dialog',lambda d:d.accept())
    def width():
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),p.url
    def go(url):
        r=p.goto(base+'/'+url)
        assert r.ok,(url,r.status)
        width()
    def shot(name,loc=None):
        p.locator('aside').wait_for(state='hidden')
        path=out/(name+'.png')
        if name in ['login','register','profile','measure','edit']:
            p.locator('form.panel').screenshot(path=out/(name+'_form.png'))
        if loc:loc.screenshot(path=path)
        else:p.screenshot(path=path,full_page=True)
    def fill(**values):
        for k,v in values.items():p.fill('[name='+k+']',str(v))
    def click(selector):
        with p.expect_navigation():p.locator(selector).first.click()
        width()
    def send(form='form',status=200):
        with p.expect_response(lambda r:r.request.method in ['PUT','POST','DELETE']) as res:
            if status<300:click(form+' button')
            else:p.locator(form+' button').first.click()
        assert res.value.status==status,(form,res.value.status,p.url)
        if status>=400:p.wait_for_selector('aside:not([hidden])')
    def login(name):
        go('login')
        fill(username=name,password='Salmaq23!')
        send()
        assert p.url.endswith('/dashboard')
    def nav(page):click('nav a[href="/'+page+'"]')
    for page in ['','register','login']:
        go(page);shot(page or 'home')
    login('demo')
    for page in ['dashboard','profile','history','charts','shop','cart']:
        nav(page)
        if page in ['dashboard','charts']:p.wait_for_function("document.querySelector('canvas').width>300")
        shot(page)
        if page=='history':
            click('td a');shot('edit')
            click('.logo');click('.hero .btn');click('a[href="/measure"]');shot('measure')
        if page=='charts':
            for metric in ['high','low','bmi','weight','pulse']:p.select_option('#metric',metric)
            shot('pulse')
            p.select_option('#metric','pressure')
            assert 'жоғарғы' in p.inner_text('output')
            p.locator('canvas').press('ArrowLeft')
            assert p.locator('#legend').is_visible()
            p.locator('h1').click()
            shot('pressure')
        if page=='shop':
            click('a[href*="n=2"]');click('a[href*="n=1"]')
            fill(q='таразы',minimum=4000,maximum=6000)
            p.select_option('[name=cat]','1')
            click('#filter button')
            assert p.locator('.grid a').count()==1
            click('.grid a');shot('product')
            click('main a[href="/shop"]')
            fill(minimum=9000,maximum=1000);click('#filter button')
            assert 'аспауы' in p.inner_text('main')
            click('main a[href="/shop"]')
    for w in [390,320,768]:
        p.set_viewport_size({'width':w,'height':844})
        for url in ['','dashboard','profile','measure','measure?rid=1','history','charts','shop','shop?pid=1','cart','login','register']:
            go(url)
            if url=='dashboard' and w==390:shot('mobile')
    p.set_viewport_size({'width':1140,'height':780})
    go('docs')
    p.set_viewport_size({'width':390,'height':844})
    width()
    p.set_viewport_size({'width':740,'height':850})
    for method in ['get','post']:
        el=p.locator('.opblock-'+method).filter(has_text='/api/readings').first
        el.locator('.opblock-summary').click()
        el.locator('.try-out__btn').click()
        if method=='get':
            from datetime import date
            el.locator('input[placeholder*="start"]').first.fill(date.today().isoformat())
        if method=='post':
            el.locator('textarea').first.fill(json.dumps(dict(day='2025-01-01',weight=0,high=120,low=80,pulse=70)))
        el.locator('button.execute').click()
        resp=el.locator('.live-responses-table')
        assert ('200' if method=='get' else '422') in resp.inner_text()
        shot(method,resp)
    p.set_viewport_size({'width':1140,'height':780})
    go('redoc')
    p.get_by_text('Register',exact=True).first.wait_for(state='attached')
    go('dashboard');click('nav button')
    click('.hero a')
    p.click('form button')
    assert p.locator('[name=login]').evaluate('e=>e.validationMessage')
    fill(login='student',name='Сынақ',height=180,age=21,password='Salmaq23!')
    send(status=201)
    fill(username='student',password='wrongword');send(status=401)
    fill(password='Salmaq23!');send()
    assert 'табылмады' in p.inner_text('main')
    nav('profile');fill(name='Аян');send()
    click('a[href="/measure"]')
    fill(day='2025-01-01',weight=81,high=80,low=110,pulse=70);send(status=422)
    fill(high=120,low=80);send(status=201)
    assert '25.0' in p.inner_text('table')
    nav('profile');fill(height=175);send()
    nav('history');assert '25.0' in p.inner_text('table')
    click('a[href="/measure"]');fill(day='2025-01-01',weight=75,high=120,low=85,pulse=70);send(status=409)
    nav('history');click('td a');fill(pulse=78);send()
    p.reload();assert '78' in p.inner_text('table')
    fill(start='2025-01-02',end='2025-01-01');click('#dates button');assert 'реті қате' in p.inner_text('main')
    click('#dates a');fill(start='2025-01-02');click('#dates button');assert 'табылмады' in p.inner_text('main')
    click('#dates a');click('td button');assert 'табылмады' in p.inner_text('main')
    nav('shop');click('.grid a');fill(qty=2);send()
    fill(qty=3);send()
    nav('shop');click('.grid a');assert p.input_value('[name=qty]')=='3'
    nav('cart');click('button[data-zero]');assert 'Себет бос' in p.inner_text('main')
    nav('shop');click('.grid a');fill(qty=2);send();shot('basket')
    click('a[href="/checkout"]')
    fill(recipient='Аян Үлгі',phone='+7 000 000 00 00',city='Көкшетау',street='Үлгі көшесі',house=10,apartment=3,note='Екінші кіреберіс')
    p.select_option('[name=slot]','13–17')
    p.locator('#delivery h2').first.click()
    shot('delivery')
    p.set_viewport_size({'width':320,'height':780});width()
    p.set_viewport_size({'width':1140,'height':780})
    p.click('#entry button')
    assert 'Үлгі көшесі' in p.inner_text('#review')
    p.click('#changeOrder');fill(house=15);p.click('#entry button')
    shot('review')
    p.set_viewport_size({'width':390,'height':844});width()
    click('#review button:last-child')
    p.reload();assert '10000' in p.inner_text('main')
    p.click('summary');assert 'Үлгі көшесі, 15' in p.inner_text('main')
    p.set_viewport_size({'width':1140,'height':780});shot('orders')
    click('nav button');login('admin');nav('admin');shot('admin')
    for w in [390,320,1140]:
        p.set_viewport_size({'width':w,'height':780});width()
    for kind in ['categories','products']:
        form='form[data-url="/api/'+kind+'"]'
        p.locator(form+' [name=name]').fill('Жаңа')
        if kind=='products':
            p.locator(form+' [name=price]').fill('1000')
            p.locator(form+' [name=description]').fill('Сипаттама')
        send(form)
        row='form[data-url="/api/'+kind+('/4"]' if kind=='categories' else '/7"]')
        p.locator(row+' [name=name]').fill('Өзгеріс')
        send(row);assert p.locator(row+' [name=name]').input_value()=='Өзгеріс'
        click(row+' .danger');assert not p.locator(row).count()
    assert not errors,errors
    print('PASS Chrome desktop/mobile, Swagger, account, entries, filters, cart, orders and admin')
    browser.close()

with tempfile.TemporaryDirectory() as root:
 with socket.socket() as sock:
    sock.bind(('127.0.0.1',0))
    port=sock.getsockname()[1]
 base='http://127.0.0.1:'+str(port)
 env=dict(os.environ,DATABASE_URL='sqlite:///'+root+'/ui.db',PYTHONPATH=str(Path('.venv/Lib/site-packages').resolve()))
 proc=subprocess.Popen([sys._base_executable,'-m','uvicorn','main:app','--port',str(port),'--log-level','error'],env=env)
 try:
    for _ in range(100):
        try:
            with urlopen(base,timeout=.5):break
        except OSError:time.sleep(.1)
    run(base)
 finally:
    proc.terminate()
    proc.wait()
