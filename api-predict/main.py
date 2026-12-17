import json
from importlib import resources

import polars as pl
from fastapi import Depends, FastAPI, HTTPException, Request
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from src.api_tools.api_key_auth import verify_api_key
from src.api_tools.api_rate_limiter import limiter, rate_limit_exceeded_handler
from src.api_tools.metrics import LATENCY_BUCKETS
from src.reference_data.airport_references_location import airport_references_path

# API init   ================================================
app = FastAPI()

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

Instrumentator().instrument(app, latency_lowr_buckets=LATENCY_BUCKETS).expose(app)

iata_path = resources.files("src.reference_data").joinpath("study_airport.json")

with iata_path.open("r", encoding="utf-8") as f:
    iata_list = json.load(f)


@app.get("/available_airports")
def get_items(request: Request, api_key: str = Depends(verify_api_key)):
    # Read per request: the file lives outside the image and is created by the first refresh.
    try:
        df_airports = pl.read_parquet(airport_references_path())
    except FileNotFoundError as error:
        raise HTTPException(
            status_code=503, detail="Airport references not available yet"
        ) from error
    return df_airports.filter(pl.col("Airport_IATA").is_in(iata_list)).to_dicts()
