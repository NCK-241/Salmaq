import os,sys,tempfile,subprocess,time,socket
import httpx

delivery=dict(recipient='Тест Адам',phone='+7 000 000 00 00',city='Көкшетау',
              street='Үлгі көшесі',house='10',apartment='3',slot='13–17',note='Сынақ',expected_total=10000)

with tempfile.TemporaryDirectory() as root:
    os.environ['PYTHONPATH']=os.path.abspath('.venv/Lib/site-packages')
    os.environ['DATABASE_URL']='sqlite:///'+root+'/test.db'
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    c=httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False)
    def start():
        global proc
        proc=subprocess.Popen([sys._base_executable,'-m','uvicorn','main:app','--port',
                               str(port),'--log-level','error'])
        for _ in range(100):
            try:
                if c.get('/').is_success:return
            except httpx.ConnectError:time.sleep(.1)
        raise RuntimeError()
    def stop():
        proc.terminate()
        proc.wait()
    def login(user):
        assert c.post('/token',data=dict(username=user,password='Salmaq23!')).status_code==200
    path='/api/readings'
    try:
        start()
        assert c.get(path).status_code==401
        profile=dict(age=22,name='Test',height=175)
        data=dict(**profile,login='tester',password='Salmaq23!')
        assert c.post('/api/register',json=data).status_code==201
        assert c.post('/api/register',json=data).status_code==409
        login('tester')
        assert c.put('/api/profile',json=dict(profile,height=180)).is_success
        r=dict(day='2025-01-05',weight=81,high=120,low=80,pulse=66)
        a=c.post(path,json=r).json()
        assert a['bmi']==25
        url=path+'/'+str(a['id'])
        assert c.post(path,json=r).status_code==409
        assert c.post(path,json=dict(r,weight=0)).status_code==422
        assert c.post(path,json=dict(r,low=130)).status_code==422
        assert not c.get(path+'?end=2025-01-04').json()
        assert c.get(path+'?start=2025-01-05&end=2025-01-05').json()==[a]
        assert c.put(url,json=dict(r,pulse=77)).json()['pulse']==77
        assert c.put('/api/profile',json=profile).is_success
        assert c.post('/api/categories',json={'name':'test'}).status_code==403
        assert c.put('/api/cart/1',json={'qty':2}).is_success
        assert c.post('/api/orders',json=delivery).json()['total']==10000
        assert c.post('/api/orders',json=delivery).status_code==409
        login('admin')
        assert c.get('/admin').is_success
        assert c.get(path).json()==[]
        assert c.put(url,json=r).status_code==404
        assert c.delete(url).status_code==404
        assert c.get('/measure?rid='+str(a['id'])).status_code==404
        cat='/api/categories'
        pk=c.post(cat,json={'name':'new'}).json()['id']
        assert c.put(cat+'/'+str(pk),json={'name':'edit'}).is_success
        prod='/api/products'
        item=dict(category_id=pk,name='P',price=90,description='sample')
        link=prod+'/'+str(c.post(prod,json=item).json()['id'])
        assert c.put(link,json=dict(item,price=110)).is_success
        assert c.delete(cat+'/'+str(pk)).status_code==409
        assert c.delete(link).is_success
        assert c.delete(cat+'/'+str(pk)).is_success
        stop()
        start()
        login('tester')
        assert c.get(path).json()==[dict(a,pulse=77)]
        assert '10000' in c.get('/cart').text and 'Үлгі көшесі' in c.get('/cart').text
        assert c.delete(url).is_success and c.get(path).json()==[]
        assert c.post('/logout').is_success and c.get(path).status_code==401
        print('PASS')
    finally:
        stop()
        c.close()

