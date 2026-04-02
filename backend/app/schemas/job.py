from pydantic import BaseModel


class GenreResult(BaseModel):
    genre: str
    confidence: float


class JobCreateResponse(BaseModel):
    job_id: str
    status: str


class JobResponse(BaseModel):
    id: str
    filename: str
    status: str
    results: list[GenreResult] | None = None
    error: str | None = None
    created_at: str
    completed_at: str | None = None
