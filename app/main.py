import os
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from opentelemetry.trace import Span
import json

# from langfuse.fastapi import LangfuseMiddleware
from langfuse import observe, get_client, Langfuse

from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

from .config_loader import load_config, load_routes
from .router_factory import create_router
from .schemas import QueryRequest, QueryResponse

# App state to hold the router instance
app_state = {}

langfuse = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load configuration and create router on startup
    config = load_config()
    routes_config = load_routes()
    # Ensure routes_data is a list
    routes_data = (
        routes_config
        if isinstance(routes_config, list)
        else routes_config.get("routes", [])
    )
    app_state["router"] = create_router(config, routes_data)

    # Flush events in short-lived applications
    langfuse_config = config.get("langfuse", {})
    langfuse = Langfuse(
        secret_key=langfuse_config.get("secret_key"),
        public_key=langfuse_config.get("public_key"),
        host=langfuse_config.get("host"),
    )
    app_state["langfuse"] = langfuse
    yield

    # Clean up resources on shutdown
    app_state.clear()


app = FastAPI(title="Semantic Router Server", lifespan=lifespan)
FastAPIInstrumentor.instrument_app(app)


@app.get("/")
async def root():
    return {"message": "Semantic Router Server is running."}


@app.post("/query", response_model=QueryResponse)
async def query_endpoint(request: QueryRequest):

    get_client().update_current_trace(input=request.model_dump_json())
    get_client().update_current_span(input=request.model_dump_json())

    start_time = time.time()
    router = app_state.get("router")
    if not router:
        raise HTTPException(status_code=503, detail="Router is not available.")

    result = router(request.text, limit=2)
    print(result)
    # Handle both single and multiple route choices
    if isinstance(result, list):
        best_choice = (
            max(result, key=lambda r: getattr(r, "score", 0)) if result else None
        )
    else:
        best_choice = result

    processing_time = time.time() - start_time

    if not best_choice:
        response = QueryResponse(
            route=None,
            input=request.text,
            score=None,
            processing_time=processing_time,
        )
    else:
        response = QueryResponse(
            route=getattr(best_choice, "name", None),
            input=request.text,
            score=getattr(best_choice, "similarity_score", None),
            processing_time=processing_time,
        )
    get_client().update_current_trace(output=response.model_dump_json())
    get_client().update_current_span(output=response.model_dump_json())
    return response


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app", host="0.0.0.0", port=int(os.getenv("PORT", 8000)), reload=True
    )
