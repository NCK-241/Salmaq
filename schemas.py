from datetime import date
from typing import Annotated
from pydantic import BeforeValidator, field_validator
import re

def iso_day(value):
    if isinstance(value,date) or isinstance(value,str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",value):
        return value
    raise ValueError("Күнді ЖЖЖЖ-АА-КК пішімінде енгізіңіз")

Day = Annotated[date, BeforeValidator(iso_day)]
from pydantic import BaseModel, Field, ConfigDict, model_validator

class Data(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True,extra="forbid",from_attributes=True)

    @field_validator("*",mode="before")
    @classmethod
    def clean(cls,v,info):
        if isinstance(v,bool) or isinstance(v,str) and "\x00" in v:
            raise ValueError("Өріс мәні жарамсыз")
        if info.field_name=="name" and isinstance(v,str):
            return v.strip()
        return v

class Profile(Data):
    name: str = Field(min_length=1,max_length=32)
    age: int = Field(ge=18,le=120)
    height: float = Field(ge=80,le=250,multiple_of=0.1)

class Register(Profile):
    model_config = ConfigDict(str_strip_whitespace=False)
    login: str = Field(pattern=r'^[a-zA-Z0-9_]{3,30}$')
    password: str = Field(min_length=8,max_length=64)

class ReadingCreate(Data):
    day: Day
    weight: float = Field(ge=10,le=500,multiple_of=0.1)
    high: int = Field(ge=30,le=350)
    low: int = Field(ge=10,le=250)
    pulse: int = Field(ge=10,le=300)

    @model_validator(mode="after")
    def check(self):
        if self.day > date.today():
            raise ValueError("Болашақ күнді таңдауға болмайды")
        if self.high <= self.low:
            raise ValueError("Жоғарғы қысым төменгі қысымнан үлкен болуы керек")
        return self

class ReadingRead(ReadingCreate):
    id: int
    height: float
    bmi: float

class CategoryData(Data):
    name: str = Field(min_length=1,max_length=55)

class ProductData(CategoryData):
    category_id: int = Field(gt=0,le=10**9)
    price: int = Field(gt=0,le=10**9)
    description: str = Field(min_length=1,max_length=500)

class Quantity(Data):
    qty: int = Field(ge=0,le=99)
