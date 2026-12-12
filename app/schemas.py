from pydantic import BaseModel, ConfigDict, Field


IRIS_EXAMPLE = {
    "sepal_length": 5.1,
    "sepal_width": 3.5,
    "petal_length": 1.4,
    "petal_width": 0.2,
}


class IrisInput(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
        json_schema_extra={"examples": [IRIS_EXAMPLE]},
    )

    sepal_length: float = Field(gt=0)
    sepal_width: float = Field(gt=0)
    petal_length: float = Field(gt=0)
    petal_width: float = Field(gt=0)


class BatchInput(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"items": [IRIS_EXAMPLE]}]},
    )

    items: list[IrisInput] = Field(min_length=1, max_length=64)


class HealthResponse(BaseModel):
    status: str
    model_version: str


class Prediction(BaseModel):
    predicted_class: int
    class_name: str
    probabilities: list[float]


class PredictionResponse(Prediction):
    model_version: str
    latency_ms: float


class BatchResponse(BaseModel):
    predictions: list[Prediction]
    model_version: str
    latency_ms: float
