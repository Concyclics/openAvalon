from fastapi import FastAPI

from app.api import agents, experiments, games, replay, rooms
from app.db import session as session_module
from app.ws import room_socket


def create_app() -> FastAPI:
    app = FastAPI(title="openAvalon")
    session_module.Base.metadata.create_all(bind=session_module.engine)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    app.include_router(rooms.router)
    app.include_router(games.router)
    app.include_router(replay.router)
    app.include_router(agents.router)
    app.include_router(experiments.router)
    app.include_router(room_socket.router)
    return app


app = create_app()
