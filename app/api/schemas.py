"""Request and response shapes. Extra fields are rejected, and response
models expose only intended fields (never password hashes)."""

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: str
    departments: list


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=2000)


class CitationOut(BaseModel):
    filename: str
    section: str
    page: int | None
    score: float


class ChatResponse(BaseModel):
    answer: str
    citations: list
    refused: bool
    engine: str


class DocumentOut(BaseModel):
    id: str
    filename: str
    department: str
    owner: str
