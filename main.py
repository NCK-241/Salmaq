import os, secrets, jwt
from datetime import datetime, timezone
from fastapi import FastAPI, Request, Depends, HTTPException, Query, Response
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.openapi.docs import get_swagger_ui_html
import swagger_ui
swagger_ui_path=os.path.join(os.path.dirname(swagger_ui.__file__),"static")
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy import func, text
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from time import time
from threading import Lock
from db import *
from schemas import *
from demo_catalog import bind_demo_catalog

init()
app = FastAPI(title="Salmaq", docs_url=None)
app.mount("/static", StaticFiles(directory="static"))
app.mount("/swagger", StaticFiles(directory=swagger_ui_path))
templates = Jinja2Templates(directory="templates")
allowed_hosts = ["127.0.0.1", "localhost", "testserver"]
if os.getenv("RENDER_EXTERNAL_HOSTNAME"):
    allowed_hosts.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)
key = os.environ.get("SALMAQ_JWT_SECRET") or secrets.token_hex(32)
revoked = {}
guard = Lock()

def failure(request,status,detail):
    if request.method=="GET" and not request.url.path.startswith("/api/"):
        return templates.TemplateResponse(request,"page.html",
            dict(page="failure",title="Қате",error=detail,u=None),status_code=status)
    return JSONResponse({"detail":detail},status_code=status)

@app.exception_handler(HTTPException)
async def http_error(request,exc):
    return failure(request,exc.status_code,
        "Бет табылмады" if exc.detail=="Not Found" else exc.detail)

@app.exception_handler(RequestValidationError)
async def invalid(request,exc):
    errors=[]
    for e in exc.errors():
        item={k:e[k] for k in ("type","loc","msg")}
        if e["loc"]==("body","weight") and isinstance(e.get("input"),(int,float)):
            item["input"]=str(e["input"])[:30]
        errors.append(item)
    if request.method=="GET" and not request.url.path.startswith("/api/"):
        return failure(request,422,"Күнді, бағаны немесе бет нөмірін тексеріңіз")
    return JSONResponse({"detail":errors},status_code=422)

@app.exception_handler(SQLAlchemyError)
async def storage_error(request,exc):
    return failure(request,503,"Дерекқор уақытша қолжетімсіз. Қайталап көріңіз.")
oauth = OAuth2PasswordBearer(tokenUrl="/token",auto_error=False)

@app.get("/docs",include_in_schema=False)
def docs():
    return get_swagger_ui_html(openapi_url="/openapi.json",title="Salmaq API",
        swagger_js_url="/swagger/swagger-ui-bundle.js",
        swagger_css_url="/swagger/swagger-ui.css")

@app.middleware("http")
async def privacy(request: Request, call_next):
    if request.method != "GET" and request.headers.get("sec-fetch-site") == "cross-site":
        return Response(status_code=403)
    origin=request.headers.get("origin")
    expected_origin = ("https://" + os.environ["RENDER_EXTERNAL_HOSTNAME"]
                       if os.getenv("RENDER_EXTERNAL_HOSTNAME") else str(request.base_url).rstrip("/"))
    if request.method!="GET" and origin and origin!=expected_origin:
        return failure(request,403,"Сұранысқа рұқсат жоқ")
    response = await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Frame-Options"]="DENY"
    return response

def session():
    with Session() as s:
        yield s

db = Depends(session)

def save(s):
    try:
        s.commit()
    except IntegrityError:
        s.rollback()
        raise HTTPException(409,"Жазба қайталанады немесе басқа кестемен байланысқан")

def optional(request: Request, token=Depends(oauth), s=db):
    try:
        raw=token or request.cookies.get("salmaq_session","")
        data=jwt.decode(raw,key,algorithms=["HS256"],options={"require":["exp","sub","jti"]})
        with guard:
            if data["jti"] in revoked:
                return None
        request.state.claims=data
        u = s.get(User,int(data["sub"]))
        if read_only_demo(u) and not safe_demo_profile(u):
            return None
        return u
    except (jwt.InvalidTokenError,ValueError,TypeError):
        return None

def read_only_demo(u):
    return u is not None and os.getenv("SALMAQ_HOSTED") == "1" and u.login in DEMO_PROFILES


def safe_demo_profile(u):
    return (u.name, u.age, u.height, u.admin) == (
        DEMO_PROFILES.get(u.login), 26, 172, int(u.login == "admin")
    )


def current(request: Request, u=Depends(optional)):
    if not u:
        raise HTTPException(401,"Жүйеге кіріңіз")
    if read_only_demo(u) and request.method not in {"GET", "HEAD"}:
        raise HTTPException(403, "Public demo: read-only access")
    return u

auth = Depends(current)

def admin(u=auth):
    if not u.admin:
        raise HTTPException(403,"Әкімші құқығы қажет")
    return u

def public_demo_password(password):
    # This password is published in the source and cannot protect hosted data.
    return os.getenv("SALMAQ_HOSTED") == "1" and password == LOCAL_DEMO_PASSWORD


@app.post("/api/register",status_code=201)
def register(data:Register,s=db):
    if not data.name.strip() or not data.password.strip():
        raise HTTPException(422,"Бос жолға рұқсат жоқ")
    if public_demo_password(data.password):
        raise HTTPException(422, "Choose a password other than the public demo password")
    if len(data.password.encode())>72:
        raise HTTPException(422,"Құпиясөз 72 байттан аспауы керек")
    if s.scalar(select(User.id).where(User.login==data.login.lower())):
        raise HTTPException(409,"Бұл логин тіркелген")
    s.add(User(**data.model_dump(exclude={"password","login"}),
               login=data.login.lower(),password=bcrypt.hash(data.password)))
    save(s)
    return {"ok":True}

@app.post("/token")
def login(response:Response, form=Depends(OAuth2PasswordRequestForm),s=db):
    u=s.scalar(select(User).where(User.login==form.username.strip().lower()))
    if not u or (public_demo_password(form.password) and not read_only_demo(u)) or "\x00" in form.password or len(form.password.encode())>72 or not bcrypt.verify(form.password,u.password):
        raise HTTPException(401,"Логин немесе құпиясөз қате")
    if read_only_demo(u) and not safe_demo_profile(u):
        raise HTTPException(401, "Public demo is unavailable")
    expiry=datetime.now(timezone.utc)+timedelta(hours=2)
    token=jwt.encode({"sub":str(u.id),"exp":expiry,"jti":secrets.token_hex(16)},key,algorithm="HS256")
    response.set_cookie("salmaq_session",token,httponly=True,secure=bool(os.getenv("RENDER_EXTERNAL_HOSTNAME")),samesite="strict",max_age=7200)
    return {"access_token":token,"token_type":"bearer"}

@app.post("/logout")
def logout(request:Request,response:Response,u=Depends(optional)):
    if u:
        data=request.state.claims
        with guard:
            for k in [k for k,v in revoked.items() if v<=time()]:
                del revoked[k]
            revoked[data["jti"]]=data["exp"]
    response.delete_cookie("salmaq_session")
    return {"ok":True}

@app.put("/api/profile")
def profile(data:Profile,u=auth,s=db):
    u.name,u.age,u.height=data.name,data.age,data.height
    save(s)
    return data

def readings(s,u,start=None,end=None):
    q=select(Reading).where(Reading.user_id==u.id)
    if start and end and start>end:
        raise HTTPException(422,"Күндер реті қате")
    if read_only_demo(u):
        if u.login != "demo":
            return []
        samples = [Reading(id=-i-1, day=str(date.today()-timedelta(days=24-2*i)),
                           weight=w,height=172,high=118+i%5,low=76+i%3,pulse=72-i%7)
                   for i,w in enumerate(DEMO_WEIGHTS)]
        return [r for r in reversed(samples)
                if (not start or str(start)<=r.day) and (not end or r.day<=str(end))]
    if start:
        q=q.where(Reading.day>=str(start))
    if end:
        q=q.where(Reading.day<=str(end))
    return s.scalars(q.order_by(Reading.day.desc())).all()

@app.get("/api/readings",response_model=list[ReadingRead])
def history(start:Day|None=None,end:Day|None=None,u=auth,s=db):
    return readings(s,u,start,end)

def check_id(value):
    if not 1<=value<=2**63-1:
        raise HTTPException(404,"Жазба табылмады")

def owned(s,u,rid):
    check_id(rid)
    row=s.scalar(select(Reading).where(
        Reading.id==rid, Reading.user_id==u.id))
    if not row:
        raise HTTPException(404,"Өлшем табылмады")
    return row

def write(s,row,data):
    for field,value in data.model_dump(mode="json").items():
        setattr(row,field,value)
    if isinstance(row,Reading):
        with s.no_autoflush:
            duplicate=s.scalar(select(Reading.id).where(
                Reading.user_id==row.user_id,Reading.day==row.day,Reading.id!=row.id))
        if duplicate:
            raise HTTPException(409,"Бұл күнге өлшем енгізілген. Тарихтан өзгертіңіз.")
    s.add(row)
    save(s)
    return row

@app.post("/api/readings",response_model=ReadingRead,status_code=201)
def create(data:ReadingCreate,u=auth,s=db):
    return write(s,Reading(user_id=u.id,height=u.height),data)

@app.put("/api/readings/{rid}",response_model=ReadingRead)
def edit(rid:int,data:ReadingCreate,u=auth,s=db):
    return write(s,owned(s,u,rid),data)

@app.delete("/api/readings/{rid}")
def remove(rid:int,u=auth,s=db):
    s.delete(owned(s,u,rid))
    save(s)
    return {"ok":True}

def find(s,model,pk):
    check_id(pk)
    row=s.get(model,pk)
    if not row:
        raise HTTPException(404,"Табылмады")
    return row

def shop_user(request: Request, u=Depends(optional), s=db):
    if not u:
        raise HTTPException(401, "Sign in")
    if read_only_demo(u):
        bind_demo_catalog(s, request.state.claims, u.id)
    return u


@app.put("/api/cart/{pid}")
def cart(pid:int,data:Quantity,u=Depends(shop_user),s=db):
    s.connection(bind_arguments={"mapper": Cart}).exec_driver_sql("BEGIN IMMEDIATE")
    find(s,Product,pid)
    row=s.get(Cart,(u.id,pid))
    if data.qty:
        s.merge(Cart(user_id=u.id,product_id=pid,qty=data.qty))
    elif row:
        s.delete(row)
    save(s)
    return data

def basket(s,u):
    return s.execute(select(Cart,Product).join(Product).where(Cart.user_id==u.id)).all()

@app.post("/api/orders",status_code=201)
def checkout(data:Delivery,u=Depends(shop_user),s=db):
    conn=s.connection(bind_arguments={"mapper": Order})
    conn.exec_driver_sql("BEGIN IMMEDIATE")
    if read_only_demo(u) and conn.execute(select(func.count()).select_from(Order)).scalar_one()>=40:
        raise HTTPException(409, "Demo order limit reached. Sign in again for a new demo session.")
    rows=basket(s,u)
    if not rows:
        raise HTTPException(409,"Себет бос")
    total=sum(c.qty*p.price for c,p in rows)
    items=", ".join(f"{p.name} × {c.qty}" for c,p in rows)
    if data.expected_total!=total:
        raise HTTPException(409,"Сома өзгерді. Себетті қайта тексеріңіз.")
    delivery=data.model_dump(exclude={"expected_total"})
    order=Order(user_id=u.id,day=str(date.today()),items=items,
                total=total,delivery=delivery)
    s.add(order)
    for c,p in rows:
        s.delete(c)
    save(s)
    return {"total":total,"order_id":order.id}

# The shared demo administrator can write only to a catalog sandbox.
def catalog_admin(request: Request, u=Depends(optional), s=db):
    if not u:
        raise HTTPException(401, "Sign in")
    admin(u)
    if read_only_demo(u):
        bind_demo_catalog(s, request.state.claims, u.id)
    return u


def cap_demo_catalog(s, u, model):
    if read_only_demo(u):
        conn = s.connection(bind_arguments={"mapper": model})
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        count = conn.execute(select(func.count()).select_from(model)).scalar_one()
        if count >= 100:
            raise HTTPException(409, "Demo catalog limit reached")


@app.post("/api/categories")
def category(data:CategoryData,s=db,u=Depends(catalog_admin)):
    cap_demo_catalog(s,u,Category)
    return write(s,Category(),data)

@app.put("/api/categories/{pk}")
def change_category(pk:int,data:CategoryData,s=db,u=Depends(catalog_admin)):
    return write(s,find(s,Category,pk),data)

@app.post("/api/products")
def product(data:ProductData,s=db,u=Depends(catalog_admin)):
    cap_demo_catalog(s,u,Product)
    return write(s,Product(),data)

@app.put("/api/products/{pk}")
def change_product(pk:int,data:ProductData,s=db,u=Depends(catalog_admin)):
    return write(s,find(s,Product,pk),data)

@app.delete("/api/products/{pk}")
def delete_product(pk:int,s=db,u=Depends(catalog_admin)):
    product=find(s,Product,pk)
    if read_only_demo(u):
        s.query(Cart).filter(Cart.product_id==pk).delete(synchronize_session=False)
    s.delete(product)
    save(s)
    return {"ok":True}

@app.delete("/api/categories/{pk}")
def delete_category(pk:int,s=db,u=Depends(catalog_admin)):
    s.delete(find(s,Category,pk))
    save(s)
    return {"ok":True}

pages={"":"Басты бет","login":"Кіру","register":"Тіркелу","dashboard":"Жеке кабинет",
       "profile":"Жеке деректер","measure":"Өлшем енгізу","history":"Өлшемдер тарихы",
       "charts":"Графиктер","shop":"Құралдар","cart":"Себет пен тапсырыстар","checkout":"Тапсырысты рәсімдеу","admin":"Басқару"}

@app.get("/",include_in_schema=False)
@app.get("/{page}",include_in_schema=False)
def view(request:Request,page:str="",rid:int=0,start:Day|None=None,end:Day|None=None,
         q:str=Query("",max_length=55),cat:int=Query(0,ge=0),minimum:int=Query(0,ge=0),maximum:int=Query(10**9,ge=0),n:int=Query(1,ge=1),pid:int=0,profile_id:int=Query(0,ge=0),order:int=Query(0,ge=0,le=2**63-1),
         u=Depends(optional),s=db):
    if page not in pages:
        raise HTTPException(404)
    if page not in ("","login","register","shop") and not u:
        return RedirectResponse("/login")
    if page=="admin":
        admin(u)
    sample_mode = read_only_demo(u)
    demo_catalog = bool(sample_mode and u.admin)
    if sample_mode and page in ("admin", "shop", "cart", "checkout"):
        bind_demo_catalog(s, request.state.claims, u.id)
    ctx=dict(page=page,title=pages[page],u=u,today=str(date.today()),error="",
             public_demo=sample_mode,demo_catalog=demo_catalog)
    if page == "admin":
        if os.getenv("SALMAQ_HOSTED") == "1":
            profiles = [
                {"id": 1, "name": "Айдана (үлгі)", "login": "aidana_example", "role": "Пайдаланушы"},
                {"id": 2, "name": "Арман (үлгі)", "login": "arman_example", "role": "Пайдаланушы"},
                {"id": 3, "name": "Әкімші (үлгі)", "login": "admin_example", "role": "Әкімші"},
            ]
        else:
            rows = s.execute(select(User.id, User.name, User.login, User.admin).order_by(User.id))
            profiles = [{"id": row.id, "name": row.name, "login": row.login,
                         "role": "Әкімші" if row.admin else "Пайдаланушы"} for row in rows]
        selected=next((p for p in profiles if p["id"] == profile_id), None)
        profile_orders=[]
        if selected and os.getenv("SALMAQ_HOSTED") != "1":
            profile_orders=s.scalars(select(Order).where(Order.user_id==selected["id"]).order_by(Order.id.desc())).all()
        elif selected and profile_id in (1, 2):
            # Display example purchases only; never load hosted customers' details.
            profile_orders=[{
                "id":100+profile_id,"day":date.today().isoformat(),
                "items":"Электронды таразы × 1" if profile_id==1 else "Тонометр × 1",
                "total":7500 if profile_id==1 else 12500,
                "delivery":{
                    "recipient":selected["name"],"phone":"+7 000 000 00 00",
                    "city":"Үлгі қала","street":"Үлгі көшесі","house":str(profile_id+10),
                    "apartment":"","slot":"13–17","note":"Оқу тапсырысы",
                }
            }]
        ctx.update(admin_profiles=profiles,selected_profile=selected,profile_orders=profile_orders)
    if page in ("dashboard","charts","history"):
        if start and end and start>end:
            ctx.update(error="Күндер реті қате",rows=[])
        else:
            ctx["rows"]=readings(s,u,start,end)
    if page=="measure":
        if sample_mode:
            return RedirectResponse("/history")
        ctx["row"]=owned(s,u,rid) if rid else None
    if page in ("shop","admin"):
        if minimum>maximum:
            ctx["error"]="Ең төмен баға ең жоғары бағадан аспауы керек"
        q=q.strip()
        products=s.scalars(select(Product).order_by(Product.id)).all()
        result=[p for p in products if q.casefold() in p.name.casefold()
                and (not cat or p.category_id==cat) and minimum<=p.price<=maximum]
        ctx.update(cats=s.scalars(select(Category)).all(),products=products if page=="admin"
                   else result[(n-1)*4:n*4],n=n,more=len(result)>4*n,
                   item=find(s,Product,pid) if pid else None)
        if pid and u:
            current_item=s.get(Cart,(u.id,pid))
            ctx["quantity"]=current_item.qty if current_item else 1
    if page in ("cart","checkout"):
        rows=basket(s,u)
        if page=="checkout" and not rows:
            return RedirectResponse("/cart")
        ctx.update(cart=rows,total=sum(c.qty*p.price for c,p in rows),
            orders=s.scalars(select(Order).where(Order.user_id==u.id).order_by(Order.id.desc())).all())
        ctx["placed_order"]=next((o for o in ctx["orders"] if o.id==order),None) if page=="cart" else None
    return templates.TemplateResponse(request,"page.html",ctx)
