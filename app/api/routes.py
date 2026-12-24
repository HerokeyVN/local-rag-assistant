"""HTTP routes. Handlers stay thin: validate, call a service, shape output."""

import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from app.api.dependencies import get_current_user
from app.api.schemas import (
    ChatRequest, ChatResponse, CitationOut, DocumentOut,
    LoginRequest, LoginResponse,
)
from app.domain.errors import AuthorizationError, DomainError
from app.services.answering import answer_question
from app.services.documents import (
    delete_document_for_user, list_documents_for_user,
)
from app.services.auth import create_token, verify_password
from app.services.ingestion import ingest

logger = logging.getLogger("rag.api")
router = APIRouter()


@router.get("/health")
def health(request: Request):
    return {
        "status": "ok",
        "chunks": request.app.state.repository.count_chunks(),
        "embedder": request.app.state.embedder.name,
    }


@router.post("/auth/login", response_model=LoginResponse)
def login(payload: LoginRequest, request: Request):
    request.app.state.rate_limiter.check(request)
    repository = request.app.state.repository
    settings = request.app.state.settings
    user = repository.get_user(payload.username)
    if user is None or not verify_password(payload.password, user.password_hash):
        logger.info("login failed user=%s", payload.username)
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_token(user, settings.jwt_secret, settings.jwt_expire_minutes)
    logger.info("login ok user=%s role=%s", user.username, user.role)
    return LoginResponse(
        access_token=token, username=user.username,
        role=user.role, departments=user.departments,
    )


@router.get("/me")
def me(user=Depends(get_current_user)):
    return {"username": user.username, "role": user.role,
            "departments": user.departments}


@router.post("/documents", response_model=DocumentOut)
async def upload_document(request: Request, department: str = Form(...),
                          file: UploadFile = File(...),
                          user=Depends(get_current_user)):
    request.app.state.rate_limiter.check(request)
    if not user.can_access(department):
        raise HTTPException(
            status_code=403,
            detail="You cannot upload documents for this department",
        )
    content = await file.read()
    try:
        document = ingest(
            request.app.state.repository,
            request.app.state.embedder,
            request.app.state.settings,
            filename=file.filename or "",
            content=content,
            department=department,
            owner=user.username,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
    logger.info("document ingested file=%s department=%s by=%s",
                document.filename, document.department, user.username)
    return DocumentOut(id=document.id, filename=document.filename,
                       department=document.department, owner=document.owner)


@router.get("/documents", response_model=list)
def list_documents(request: Request, user=Depends(get_current_user)):
    documents = list_documents_for_user(request.app.state.repository, user)
    return [
        DocumentOut(id=document.id, filename=document.filename,
                    department=document.department, owner=document.owner)
        for document in documents
    ]


@router.delete("/documents/{document_id}")
def delete_document(document_id: str, request: Request,
                    user=Depends(get_current_user)):
    request.app.state.rate_limiter.check(request)
    try:
        document = delete_document_for_user(
            request.app.state.repository, user, document_id
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
    logger.info("document deleted file=%s department=%s by=%s",
                document.filename, document.department, user.username)
    return {"deleted": True, "id": document.id,
            "filename": document.filename}


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, request: Request,
         user=Depends(get_current_user)):
    request.app.state.rate_limiter.check(request)
    state = request.app.state
    result = answer_question(
        state.repository, state.embedder, state.chat_model,
        state.fallback_chat, state.settings,
        user=user, question=payload.question,
    )
    return ChatResponse(
        answer=result.text,
        citations=[
            CitationOut(filename=c.filename, section=c.section,
                        page=c.page, score=c.score)
            for c in result.citations
        ],
        refused=result.refused,
        engine=result.engine,
    )
