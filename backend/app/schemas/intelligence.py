from pydantic import BaseModel, Field
from typing import Literal

class LogUpload(BaseModel):
    name: str = Field(min_length=1,max_length=120)
    format: Literal["auto","json","jsonl","csv","text"]="auto"
    content: str = Field(min_length=1,max_length=1_000_000)

class SourceFile(BaseModel):
    path: str=Field(min_length=1,max_length=240)
    content: str=Field(max_length=100_000)

class SourceUpload(BaseModel):
    label: str=Field(min_length=1,max_length=180)
    files: list[SourceFile]=Field(min_length=1,max_length=30)

class GitHubImport(BaseModel):
    repository: str=Field(min_length=3,max_length=140)

class Investigate(BaseModel):
    batch_id: str=Field(min_length=36,max_length=36)
    snapshot_id: str|None=Field(default=None,min_length=36,max_length=36)
    use_llm: bool=False

class DemoInput(BaseModel):
    scenario: Literal["pool","network","memory","dependency","database","auth"]="pool"
