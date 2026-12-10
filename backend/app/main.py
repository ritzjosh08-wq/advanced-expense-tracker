import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from app.currencies import InvalidAmountError
from app.exchange import RateUnavailableError
from app import market_stream
from app.config import CORS_ORIGINS
from app.timing import TimingMiddleware
from app.routers import (
    assistant,
    auth,
    banking,
    budgets,
    categories,
    currencies,
    dashboard,
    expected,
    expenses,
    insights,
    market,
    stats,
)

@asynccontextmanager
async def lifespan(_: FastAPI):
    market_stream.start()  # live US prices, only when FINNHUB_API_KEY is set
    yield
    await market_stream.stop()


app = FastAPI(
    title="Advanced Expense Tracker API",
    version="2.0.0",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    expose_headers=["Content-Disposition"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Expense lists and the dashboard compress to about a tenth of their size.
app.add_middleware(GZipMiddleware, minimum_size=1000)
# Outermost, so its Server-Timing header covers everything else.
app.add_middleware(TimingMiddleware, allowed_origins=CORS_ORIGINS)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
# httpx logs every request URL at INFO, and Finnhub and Twelve Data take the API key in the URL:
# keep those lines out of the logs.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

app.include_router(auth.router)
app.include_router(expenses.router)
app.include_router(categories.router)
app.include_router(stats.router)
app.include_router(budgets.router)
app.include_router(insights.router)
app.include_router(currencies.router)
app.include_router(assistant.router)
app.include_router(banking.router)
app.include_router(market.router)
app.include_router(dashboard.router)
app.include_router(expected.router)


@app.exception_handler(InvalidAmountError)
def invalid_amount(_: Request, error: InvalidAmountError):
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": str(error)})


@app.exception_handler(RateUnavailableError)
def rate_unavailable(_: Request, error: RateUnavailableError):
    return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={"detail": str(error)})


# HEAD too: uptime monitors and Render's probe often send HEAD instead of GET.
@app.api_route("/", methods=["GET", "HEAD"], tags=["Health"])
def health_check():
    return {"status": "ok"}
