import os
from semantic_router import Route
from semantic_router.encoders import (
    OpenAIEncoder,
    HuggingFaceEncoder,
    FastEmbedEncoder,
    BM25Encoder,
)
from semantic_router.index.qdrant import QdrantIndex
from semantic_router.index.local import LocalIndex
from semantic_router.routers import SemanticRouter, HybridRouter


def create_router(config: dict, routes_data: list):
    """
    Creates a router instance based on the provided configuration.
    """
    routes = [Route(name=r["name"], utterances=r["utterances"]) for r in routes_data]

    # 1. Configure Encoder
    encoder_config = config.get("encoder", {})
    encoder_type = encoder_config.get("type", "openai")

    if encoder_type == "openai":
        api_key = encoder_config.get("api_key")
        api_base = encoder_config.get("api_base")
        if api_key:
            os.environ["OPENAI_API_KEY"] = api_key
        if api_base:
            os.environ["OPENAI_BASE_URL"] = api_base
        encoder = OpenAIEncoder()
    elif encoder_type == "huggingface":
        model_name = encoder_config.get("model_name")
        encoder = HuggingFaceEncoder(
            name=model_name,
            device=(
                encoder_config.get("device") if encoder_config.get("device") else "cpu"
            ),
        )
    elif encoder_type == "fastembed":
        model_name = encoder_config.get("model_name")
        encoder = FastEmbedEncoder(name=model_name)
    else:
        raise ValueError(f"Unsupported encoder type: {encoder_type}")

    # 2. Configure Index (Vector Store)
    index_config = config.get("index", {})
    index_type = index_config.get("type", "memory")

    index = None
    if index_type == "qdrant":
        qdrant_config = index_config.get("qdrant", {})
        index = QdrantIndex(
            client=None,  # client is now optional, will be created internally
            **qdrant_config,
        )

    # 3. Configure and Instantiate Router
    router_mode = config.get("router_mode", "semantic")

    if router_mode == "semantic":
        return SemanticRouter(
            encoder=encoder, routes=routes, index=index, auto_sync="local"
        )
    elif router_mode == "hybrid":
        if index is not None:
            raise ValueError(
                "HybridRouter currently only supports in-memory index (set index.type to 'memory')."
            )
        return HybridRouter(
            encoder=encoder,
            sparse_encoder=BM25Encoder(),
            routes=routes,
            alpha=0.3,
            auto_sync="local",
        )
    else:
        raise ValueError(f"Unsupported router_mode: {router_mode}")
