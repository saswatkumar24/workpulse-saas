from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import AsyncSessionLocal, init_db
from app.routes import router
from app.seed import seed_demo_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_demo_data(db)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0",
    description="Multi-Tenant Privacy-First Workforce Productivity & 8-Hour Compliance SaaS",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok", "service": settings.APP_NAME}


app.include_router(router)
