import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import settings
from app.db import Base, engine

from app.routes.auth import router as auth_router
from app.routes.access_examples import router as access_router
from app.routes.admin import router as admin_router
from app.routes.cases import router as cases_router
from app.routes.folders import router as folders_router
from app.routes.evidence import router as evidence_router
from app.routes.cdr import router as cdr_router
from app.routes.analysis import router as analysis_router
from app.routes.ipdr import router as ipdr_router
from app.routes.caf import router as caf_router
from app.routes.bank import router as bank_router
from app.routes.unified import router as unified_router
from app.routes.reports import router as reports_router


def create_app(database_url: str | None = None, create_tables: bool = False):
    app = FastAPI(
        title="AI Investigation System API",
        version="1.0.0-phase2",
        docs_url="/docs" if settings.app_env == "development" else None,
        redoc_url=None,
    )

    if settings.app_env == "development":
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[
                "http://localhost:5173",
                "http://127.0.0.1:5173",
            ],
            allow_credentials=False,
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
        )

    if create_tables:
        if database_url:
            from app.db import build_engine
            Base.metadata.create_all(bind=build_engine(database_url))
        else:
            Base.metadata.create_all(bind=engine)

    app.include_router(auth_router)
    app.include_router(access_router)
    app.include_router(admin_router)
    app.include_router(cases_router)
    app.include_router(folders_router)
    app.include_router(evidence_router)
    app.include_router(cdr_router)
    app.include_router(analysis_router)
    app.include_router(ipdr_router)
    app.include_router(caf_router)
    app.include_router(bank_router)
    app.include_router(unified_router)
    app.include_router(reports_router)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    frontend_setting = os.environ.get("AI_INVESTIGATION_FRONTEND_DIR")

    if frontend_setting:
        frontend_dir = Path(frontend_setting).resolve()
        index_file = frontend_dir / "index.html"
        assets_dir = frontend_dir / "assets"

        if not index_file.is_file():
            raise RuntimeError(
                f"Frontend index.html was not found in: {frontend_dir}"
            )

        if assets_dir.is_dir():
            app.mount(
                "/assets",
                StaticFiles(directory=str(assets_dir)),
                name="frontend-assets",
            )

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_frontend(full_path: str):
            requested_file = (frontend_dir / full_path).resolve()

            if (
                requested_file.is_relative_to(frontend_dir)
                and requested_file.is_file()
            ):
                return FileResponse(requested_file)

            return FileResponse(index_file)

    return app


app = create_app()
