import os

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

import models
from database import engine
from routers import auth, posts


def create_app(db_engine=engine):
    models.Base.metadata.create_all(bind=db_engine)
    version = os.getenv("APP_VERSION", "1.0.0")
    app = FastAPI(title="Piazza", version=version)
    app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
    app.include_router(posts.router, tags=["Discussions"])

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Keep the field and error message without echoing submitted credentials.
        errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]}
                  for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    @app.get("/health")
    def health():
        result = {"status": "ok", "version": version}
        if version == "1.1.0":
            result["service"] = "Piazza"
        return result

    return app
