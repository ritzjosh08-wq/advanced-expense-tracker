import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auth, budgets, categories, expenses, insights, stats

app = FastAPI(
    title="Advanced Expense Tracker API",
    version="2.0.0",
)

# Comma-separated list of allowed frontend origins, e.g. "http://localhost:5173,https://app.example.com"
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    expose_headers=["Content-Disposition"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(expenses.router)
app.include_router(categories.router)
app.include_router(stats.router)
app.include_router(budgets.router)
app.include_router(insights.router)


# HEAD too: uptime monitors and Render's probe often send HEAD instead of GET.
@app.api_route("/", methods=["GET", "HEAD"], tags=["Health"])
def health_check():
    return {"status": "ok"}
