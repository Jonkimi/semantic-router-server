from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    text: str = Field(
        ..., min_length=1, description="The user query text to be classified."
    )


class QueryResponse(BaseModel):
    route: str | None
    input: str
    score: float | None
    processing_time: float | None = Field(
        None, description="Time taken to process the query in seconds."
    )
