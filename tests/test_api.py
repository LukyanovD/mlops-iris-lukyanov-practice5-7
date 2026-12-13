from unittest.mock import patch

import joblib
import pytest
from fastapi.testclient import TestClient

from app.main import app
from train_model import TrainingConfig, train_model

FIRST_IRIS = {
    "sepal_length": 5.1,
    "sepal_width": 3.5,
    "petal_length": 1.4,
    "petal_width": 0.2,
}

SECOND_IRIS = {
    "sepal_length": 6.3,
    "sepal_width": 3.3,
    "petal_length": 6.0,
    "petal_width": 2.5,
}


def feature_row(item):
    return [
        item["sepal_length"],
        item["sepal_width"],
        item["petal_length"],
        item["petal_width"],
    ]


@pytest.fixture(scope="module")
def trained_model(tmp_path_factory):
    model_dir = tmp_path_factory.mktemp("iris-model")
    metadata = train_model(
        TrainingConfig(
            output_dir=model_dir,
            n_estimators=10,
            model_version="test-iris",
        )
    )
    model = joblib.load(model_dir / "iris_random_forest.joblib")
    return model_dir, model, metadata


@pytest.fixture
def client(monkeypatch, trained_model):
    model_dir, _, _ = trained_model
    monkeypatch.setenv("MODEL_DIR", str(model_dir))

    with TestClient(app) as test_client:
        yield test_client


def test_health(client, trained_model):
    _, _, metadata = trained_model
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "wrong",
        "model_version": metadata["model_version"],
    }


def test_predict_matches_model(client, trained_model):
    _, model, metadata = trained_model
    rows = [feature_row(FIRST_IRIS)]
    expected_class = int(model.predict(rows)[0])
    expected_probabilities = model.predict_proba(rows)[0].tolist()

    response = client.post("/api/v1/predict", json=FIRST_IRIS)

    assert response.status_code == 200
    result = response.json()
    assert result["predicted_class"] == expected_class
    assert result["class_name"] == metadata["classes"][expected_class]
    assert len(result["probabilities"]) == len(metadata["classes"])
    assert result["probabilities"] == pytest.approx(
        expected_probabilities, abs=1e-6, rel=0
    )
    assert sum(result["probabilities"]) == pytest.approx(1.0, abs=1e-6, rel=0)
    assert result["model_version"] == metadata["model_version"]
    assert result["latency_ms"] >= 0


def test_batch_preserves_order(client, trained_model):
    _, model, metadata = trained_model
    items = [SECOND_IRIS, FIRST_IRIS]
    rows = [feature_row(item) for item in items]
    expected_classes = model.predict(rows).tolist()
    assert expected_classes[0] != expected_classes[1]

    service_model = client.app.state.model_service.model
    with patch.object(
        service_model, "predict_proba", wraps=service_model.predict_proba
    ) as predict_proba:
        response = client.post("/api/v1/predict-batch", json={"items": items})

    assert response.status_code == 200
    predict_proba.assert_called_once_with(rows)
    result = response.json()
    assert [
        item["predicted_class"] for item in result["predictions"]
    ] == expected_classes
    assert result["model_version"] == metadata["model_version"]
    assert result["latency_ms"] >= 0


@pytest.mark.parametrize("size", [0, 65])
def test_invalid_batch_size(client, size):
    response = client.post(
        "/api/v1/predict-batch",
        json={"items": [FIRST_IRIS] * size},
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {"sepal_length": 5.1, "sepal_width": 3.5, "petal_length": 1.4},
        {**FIRST_IRIS, "petal_width": -0.2},
        {**FIRST_IRIS, "color": "white"},
    ],
    ids=["missing-feature", "negative-feature", "unknown-field"],
)
def test_invalid_features(client, payload):
    response = client.post("/api/v1/predict", json=payload)
    assert response.status_code == 422


def test_documentation(client):
    assert client.get("/docs").status_code == 200

    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/health"]
    assert "post" in paths["/api/v1/predict"]
    assert "post" in paths["/api/v1/predict-batch"]
