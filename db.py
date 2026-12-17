import os
from datetime import date, timedelta
from sqlalchemy import (JSON, create_engine, event, Column, Integer, String,
                        Float, ForeignKey, UniqueConstraint, select)
from sqlalchemy.orm import declarative_base, sessionmaker
from passlib.hash import bcrypt

LOCAL_DEMO_PASSWORD = "Salmaq23!"

DEMO_PROFILES = {'demo': 'Айдана', 'admin': 'Әкімші'}
DEMO_WEIGHTS = (69,68.7,68.9,68.4,68.1,68.5,68.2,67.9,68.2,67.8,67.6,67.8,67.4)

engine = create_engine(os.getenv("DATABASE_URL","sqlite:///salmaq.db"),
                       connect_args={"check_same_thread": False})
Base = declarative_base()
Session = sessionmaker(engine, expire_on_commit=False)

@event.listens_for(engine, "connect")
def foreign_keys(conn, _):
    conn.execute("PRAGMA foreign_keys=ON")

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    login = Column(String, unique=True, nullable=False)
    password = Column(String, nullable=False)
    name = Column(String, nullable=False)
    height = Column(Float, nullable=False)
    age = Column(Integer, nullable=False)
    admin = Column(Integer, default=0, nullable=False)

def owner():
    return Column(Integer, ForeignKey("users.id"), nullable=False)

class Reading(Base):
    __tablename__ = "readings"
    __table_args__ = (UniqueConstraint("user_id", "day"),)
    id = Column(Integer, primary_key=True)
    user_id = owner()
    day = Column(String, nullable=False)
    weight = Column(Float, nullable=False)
    height = Column(Float, nullable=False)
    high = Column(Integer, nullable=False)
    low = Column(Integer, nullable=False)
    pulse = Column(Integer, nullable=False)

    @property
    def bmi(self):
        return round(self.weight / (self.height / 100) ** 2, 1)

class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)

class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    name = Column(String, nullable=False)
    price = Column(Integer, nullable=False)
    description = Column(String, nullable=False)

class Cart(Base):
    __tablename__ = "cart"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"), primary_key=True)
    qty = Column(Integer, nullable=False)

class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True)
    user_id = owner()
    day = Column(String, nullable=False)
    items = Column(String, nullable=False)
    total = Column(Integer, nullable=False)
    delivery = Column(JSON, nullable=False, default=dict, server_default="{}")

def init():
    Base.metadata.create_all(engine)
    # Retain pre-delivery orders. An empty object denotes a legacy order.
    with engine.begin() as conn:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        fields = conn.exec_driver_sql("PRAGMA table_info(orders)")
        if "delivery" not in {row[1] for row in fields}:
            conn.exec_driver_sql("ALTER TABLE orders ADD COLUMN delivery JSON NOT NULL DEFAULT '{}'")
    with Session.begin() as s:
        if any(s.scalar(select(t).limit(1)) is not None for t in Base.metadata.sorted_tables):
            return
        for login,name in DEMO_PROFILES.items():
            u = User(login=login, name=name, age=26, height=172,
                     password=bcrypt.hash(LOCAL_DEMO_PASSWORD),admin=int(login=='admin'))
            s.add(u)
            s.flush()
            if not u.admin:
                demo_user_id = u.id
                for i,w in enumerate(DEMO_WEIGHTS):
                    s.add(Reading(user_id=u.id, day=str(date.today()-timedelta(days=24-2*i)),
                                  weight=w,height=172,high=118+i%5,low=76+i%3,pulse=72-i%7))
        for name,products in [('Таразы',['Электронды таразы','Механикалық таразы']),
                              ('Қан қысымы',['Иық тонометрі','Білек тонометрі']),
                              ('Пульс',['Пульсометр','Спорт білезігі'])]:
            c=Category(name=name)
            s.add(c)
            s.flush()
            for i,title in enumerate(products):
                s.add(Product(category_id=c.id,name=title,price=5000*c.id+2500*i,
                    description=['Салмақты килограммен көрсетеді. Тегіс еденге қойылады.',
                    'Қысымның екі мәнін дисплейде көрсетеді. Манжет жиынтыққа кіреді.',
                    'Жүрек соғысының минуттық жиілігін көрсетеді. Бауы реттеледі.'][c.id-1]))

        # Fictional order on a clean installation; existing databases are left intact.
        demo_product=s.scalar(select(Product).order_by(Product.id).limit(1))
        s.add(Order(user_id=demo_user_id, day=str(date.today()),
                    items=f"{demo_product.name} × 1", total=demo_product.price,
                    delivery={"recipient":"Оқу клиенті","phone":"+70000000000",
                              "city":"Үлгі қала","street":"Үлгі көшесі","house":"12",
                              "apartment":"","slot":"13-17","note":"Оқу тапсырысы"}))


if __name__ == "__main__":
    init()
