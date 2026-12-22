from typing import Literal
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from datetime import datetime

class Register(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    workspace: str = Field(min_length=1, max_length=100)

class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)
    environment: Literal["development", "staging", "production"] = "development"

class ProjectOut(ProjectCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
    created_at: datetime

class MemberAdd(BaseModel):
    email: EmailStr
    role: Literal["admin", "developer", "viewer"]
