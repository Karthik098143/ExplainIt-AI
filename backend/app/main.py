from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import init_db
from app.routes.chat import router as chat_router
from app.routes.documents import router as documents_router

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="ExplainIt AI – Intelligent OpenAI-Powered Conversational Explanation Assistant",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def enforce_request_size_limit(request: Request, call_next):
    is_upload = request.url.path.startswith("/api/documents/upload")
    limit = (
        settings.max_pdf_bytes + 524_288  # Allow multipart form overhead
        if is_upload
        else settings.max_request_bytes
    )

    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > limit:
                return JSONResponse(
                    status_code=413,
                    content={
                        "detail": {
                            "code": "payload_too_large",
                            "message": f"Request body exceeds maximum allowed size of {limit} bytes.",
                        }
                    },
                )
        except ValueError:
            pass

    if not is_upload:
        body = await request.body()
        if len(body) > limit:
            return JSONResponse(
                status_code=413,
                content={
                    "detail": {
                        "code": "payload_too_large",
                        "message": f"Request body exceeds maximum allowed size of {limit} bytes.",
                    }
                },
            )
    return await call_next(request)


app.include_router(chat_router)
app.include_router(documents_router)


@app.get("/")
def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "tagline": "Understand Anything. Learn Everything. In Simple Words.",
        "docs": "/docs",
        "health": "/api/health",
    }
