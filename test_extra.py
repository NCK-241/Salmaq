"""Run as a separate process, exclusively against a temporary database."""
import os, tempfile, sqlite3, time
from datetime import date,timedelta
from concurrent.futures import ThreadPoolExecutor

delivery=dict(recipient='Тест Адам',phone='+7 000 000 00 00',city='Көкшетау',
              street='Үлгі көшесі',house='10',apartment='3',slot='13–17',note='Сынақ',expected_total=15000)

with tempfile.TemporaryDirectory() as folder:
    os.environ['DATABASE_URL']='sqlite:///'+folder+'/validation.db'
    from main import app,engine,key,jwt
    from fastapi.testclient import TestClient
    from db import Base
    count=0
    with TestClient(app) as c:
        def check(method,path,status,**kwargs):
            global count
            r=c.request(method,path,**kwargs)
            assert r.status_code==status,(path,r.status_code,status)
            assert not any(token in r.text for token in ['Traceback','sqlite3.','SQLAlchemyError'])
            count+=1
            return r
        readings='/api/readings'
        check('GET','/shop',200,follow_redirects=False)
        for page in ('dashboard','profile','history','charts','cart','checkout','measure','admin'):
            response=check('GET','/'+page,307,follow_redirects=False)
            assert response.headers['location']=='/login'
        for method,path in [('GET',readings),('POST',readings),('PUT',readings+'/1'),('DELETE',readings+'/1'),('POST','/api/orders')]:
            check(method,path,401)
        reg=dict(name='Сынақ',height=172,age=23,login='test2',password='Example99!')
        for field,values in dict(name=['','   ','a'*33],login=['','a b','x'*31],
            height=[0,-10,251,175.123],age=[17,121,20.5,True],password=[' '*10,'abc','x'*65,'қ'*40],admin=[1]).items():
            for val in values:
                r=check('POST','/api/register',422,json={**reg,field:val})
                assert reg['password'] not in r.text
        check('POST','/api/register',201,json=reg)
        check('POST','/api/register',409,json=dict(reg,login='TEST2'))
        cred=dict(username='test2',password=reg['password'])
        check('POST','/token',401,data=dict(cred,password='wrong'))
        token=check('POST','/token',200,data=cred)
        assert 'HttpOnly' in token.headers['set-cookie'] and 'samesite=strict' in token.headers['set-cookie'].lower()
        raw=token.json()['access_token']
        claims=jwt.decode(raw,key,algorithms=['HS256'])
        expired=jwt.encode(dict(claims,exp=int(time.time())-1),key,algorithm='HS256')
        for bad in [expired,raw+'x','invalid']:
            check('GET',readings,401,headers={'Authorization':'Bearer '+bad})
        check('GET','/admin',403)
        check('POST','/api/orders',403,headers={'origin':'https://example.org'})
        body=dict(day='2025-02-22',weight=75.5,high=120,low=80,pulse=68)
        for k,values in dict(day=['',' ','2025-02-29','2025-13-01',0,'0','20250101',str(date.today()+timedelta(days=1))],
                weight=[0,-1,501,75.25,None,'   ','nan'],high=[79,80,351,120.3],low=[-10,0,125],pulse=[False,60.5,301,0],
                user_id=[12],height=[120]).items():
            for val in values:
                check('POST',readings,422,json={**body,k:val})
        for query in ['?start=0','?end=2026-02-30','?start=2025-02-01&end=2025-01-01']:
            check('GET',readings+query,422)
        for page in ['/history?start=0','/measure?rid=-5','/measure?rid=9999999999999999999999','/shop?pid=900000','/shop?minimum=-1','/shop?n=0']:
            check('GET',page,404 if 'rid=' in page or 'pid=' in page else 422)
        a=check('POST',readings,201,json=body).json()
        b=check('POST',readings,201,json=dict(body,day='2025-02-23')).json()
        check('PUT',readings+'/'+str(b['id']),409,json=body)
        assert check('GET',readings,200).json()==[b,a]
        for qty in [-1,100,False,1.2]:
            check('PUT','/api/cart/1',422,json={'qty':qty})
        check('PUT','/api/cart/1',200,json={'qty':3})
        for field,value in [('city','  '),('house',''),('recipient',''),('phone','12345invalid'),('slot','any'),('note','x'*241)]:
            check('POST','/api/orders',422,json={**delivery,field:value})
        check('POST','/api/orders',409,json=dict(delivery,expected_total=1))
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda _:c.post('/api/orders',json=delivery).status_code,range(2)))
            assert sorted(results)==[201,409],results
        assert 'Үлгі көшесі' in check('GET','/cart',200).text
        check('POST','/logout',200)
        check('GET',readings,401,headers={'Authorization':'Bearer '+raw})
        check('POST','/token',200,data=cred)
        check('GET',readings,200)
        check('POST','/token',200,data=dict(username='admin',password='Salmaq23!'))
        assert 'Үлгі көшесі' not in check('GET','/cart',200).text
        with engine.connect() as db:
            assert db.exec_driver_sql('PRAGMA foreign_keys').scalar()==1
            assert db.exec_driver_sql('PRAGMA integrity_check').scalar()=='ok'
            assert not db.exec_driver_sql('PRAGMA foreign_key_check').all()
            assert db.exec_driver_sql('SELECT password FROM users WHERE login=?',('test2',)).scalar().startswith('$2')
            # The fixture already contains a sample order for a different account.
            assert db.exec_driver_sql('SELECT count(*) FROM orders JOIN users ON users.id=orders.user_id WHERE users.login=?',('test2',)).scalar()==1
    engine.dispose()
    print('PASS:',count,'HTTP checks, concurrent checkout, password hash and SQLite integrity')

