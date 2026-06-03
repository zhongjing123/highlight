from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import result, task, upload
from app.config import settings
from app.database import init_db
from app.utils.file_utils import ensure_dir


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(upload.router, prefix=settings.api_prefix)
    app.include_router(task.router, prefix=settings.api_prefix)
    app.include_router(result.router, prefix=settings.api_prefix)

    @app.on_event("startup")
    def on_startup() -> None:
        init_db()
        for path in [
            settings.upload_dir,
            settings.audio_dir,
            settings.clip_dir,
            settings.voice_dir,
            settings.subtitle_dir,
            settings.output_dir,
        ]:
            ensure_dir(path)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
