from .base import PhysicalModel

class ModelRegistry:
    def __init__(self) -> None:
        self._models: dict[str, PhysicalModel] = {}
    def register(self, model: PhysicalModel) -> None:
        if model.model_id in self._models:
            raise ValueError(f"Modelo duplicado: {model.model_id}")
        self._models[model.model_id] = model
    def get(self, model_id: str) -> PhysicalModel:
        return self._models[model_id]