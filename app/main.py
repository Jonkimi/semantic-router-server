import os
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse

# OpenTelemetry auto-instrumentation
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry import trace

from .config_loader import load_config, load_routes
from .router_factory import create_router
from .schemas import QueryRequest, QueryResponse

# App state to hold the router instance
app_state = {}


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

    # Setup OpenTelemetry Tracing
    setup_tracing(config)

    yield

    # Clean up resources on shutdown
    app_state.clear()


def setup_tracing(config: dict):
    otel_cfg = config.get("opentelemetry", {})
    if otel_cfg.get("enabled", False):
        endpoint = otel_cfg.get("exporter_endpoint", "http://localhost:4318/v1/traces")
        resource = Resource(attributes={SERVICE_NAME: "semantic-router-server"})
        provider = TracerProvider(resource=resource)
        processor = BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint))
        provider.add_span_processor(processor)
        trace.set_tracer_provider(provider)


app = FastAPI(title="Semantic Router Server", lifespan=lifespan)
FastAPIInstrumentor.instrument_app(app)


@app.get("/")
async def root():
    return {"message": "Semantic Router Server is running."}


@app.post("/query", response_model=QueryResponse)
async def query_endpoint(request: QueryRequest):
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
        return QueryResponse(
            route=None,
            input=request.text,
            score=None,
            processing_time=processing_time,
        )

    return QueryResponse(
        route=getattr(best_choice, "name", None),
        input=request.text,
        score=getattr(best_choice, "similarity_score", None),
        processing_time=processing_time,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app", host="0.0.0.0", port=int(os.getenv("PORT", 8000)), reload=True
    )
