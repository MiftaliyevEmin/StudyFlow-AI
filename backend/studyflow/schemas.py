from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

class Input(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
class Credentials(Input):
    email: str=Field(min_length=5,max_length=254,pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    password: str=Field(min_length=8,max_length=128)
class Register(Credentials):
    name: str=Field(min_length=2,max_length=80)
class CourseInput(Input):
    name: str=Field(min_length=2,max_length=100)
class TaskInput(Input):
    title: str=Field(min_length=3,max_length=150)
    courseId: int=Field(gt=0,strict=True)
    description: str=Field(default='',max_length=2000)
    deadline: date
    priority: Literal['low','medium','high']='medium'
    status: Literal['open','completed']='open'
class PlanInput(Input):
    minutes: int=Field(ge=15,le=480,strict=True)
class Step(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    title: str=Field(min_length=3,max_length=160)
    minutes: int=Field(ge=5,le=480,strict=True)
class Breakdown(BaseModel):
    model_config=ConfigDict(extra='forbid')
    steps: list[Step]=Field(min_length=2,max_length=6)
class PlanItem(Step):
    taskId: int=Field(gt=0,strict=True)
class Plan(BaseModel):
    model_config=ConfigDict(extra='forbid')
    steps: list[PlanItem]=Field(min_length=1,max_length=12)
