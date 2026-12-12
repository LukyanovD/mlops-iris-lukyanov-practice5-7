import logging
from time import perf_counter

from fastapi import APIRouter, HTTPException, Request

from app.schemas import (
    BatchInput,
    BatchResponse,
    HealthResponse,
    IrisInput,
    PredictionResponse,
)


router = APIRouter()
logger = logging.getLogger(__name__)

prediction_errors = {
    422: {"description": "Некорректные входные данные"},
    500: {"description": "Ошибка инференса"},
}


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Проверить готовность модели",
)
def health(request: Request):
    service = request.app.state.model_service
    return HealthResponse(status="ok", model_version=service.model_version)


def predict_items(request: Request, items: list[IrisInput]):
    service = request.app.state.model_service
    start = perf_counter()

    try:
        predictions = service.predict(items)
    except Exception as error:
        logger.exception("Ошибка инференса Iris")
        raise HTTPException(status_code=500, detail="Inference failed") from error

    latency_ms = (perf_counter() - start) * 1000
    return predictions, service.model_version, latency_ms


@router.post(
    "/api/v1/predict",
    response_model=PredictionResponse,
    summary="Предсказать класс одного объекта Iris",
    responses=prediction_errors,
)
def predict(item: IrisInput, request: Request):
    predictions, version, latency_ms = predict_items(request, [item])
    return PredictionResponse(
        **predictions[0].model_dump(),
        model_version=version,
        latency_ms=latency_ms,
    )


@router.post(
    "/api/v1/predict-batch",
    response_model=BatchResponse,
    summary="Предсказать классы нескольких объектов Iris",
    responses=prediction_errors,
)
def predict_batch(batch: BatchInput, request: Request):
    predictions, version, latency_ms = predict_items(request, batch.items)
    return BatchResponse(
        predictions=predictions,
        model_version=version,
        latency_ms=latency_ms,
    )
