import json
from pathlib import Path

import joblib

from app.schemas import IrisInput, Prediction


class ModelService:
    def __init__(self, model_dir: Path):
        model_path = model_dir / "iris_random_forest.joblib"
        metrics_path = model_dir / "metrics.json"

        for path in (model_path, metrics_path):
            if not path.is_file():
                raise RuntimeError(f"В MODEL_DIR отсутствует {path.name}")

        metadata = json.loads(metrics_path.read_text(encoding="utf-8"))
        self.model_version = metadata["model_version"]
        self.classes = metadata["classes"]
        self.feature_names = [
            name.removesuffix(" (cm)").replace(" ", "_")
            for name in metadata["feature_names"]
        ]
        self.model = joblib.load(model_path)

        expected_features = set(IrisInput.model_fields)
        if (
            len(self.feature_names) != len(expected_features)
            or set(self.feature_names) != expected_features
        ):
            raise RuntimeError("Признаки модели не совпадают со схемой Iris")

        if list(self.model.classes_) != list(range(len(self.classes))):
            raise RuntimeError("Порядок классов модели не совпадает с metrics.json")

    def predict(self, items: list[IrisInput]) -> list[Prediction]:
        rows = []
        for item in items:
            values = item.model_dump()
            rows.append([values[name] for name in self.feature_names])

        probabilities = self.model.predict_proba(rows)
        predictions = []

        for row in probabilities:
            class_index = int(row.argmax())
            predictions.append(
                Prediction(
                    predicted_class=int(self.model.classes_[class_index]),
                    class_name=self.classes[class_index],
                    probabilities=row.tolist(),
                )
            )

        return predictions
