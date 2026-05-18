from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import onboarding
from routers.agent import router as agent_router
from routers.seed import router as seed_router          # ← add
from utils.seeder import seed_dummy_data                # ← add

app = FastAPI(
    title="Employee Onboarding Automation",
    description="LangGraph-powered onboarding checklist tracker",
    version="1.0.0"
)

app.include_router(agent_router)
app.include_router(seed_router)                         # ← add

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(onboarding.router, prefix="/onboarding", tags=["Onboarding"])

seed_dummy_data()                                       # ← add (auto-seeds on startup)

@app.get("/")
def root():
    return {"message": "Employee Onboarding API is running"}