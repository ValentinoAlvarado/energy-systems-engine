from abc import ABC, abstractmethod

class PhysicalModel(ABC):
    model_id: str
    @abstractmethod
    def required_variables(self) -> set[str]: ...
    @abstractmethod
    def evaluate(self, inputs: dict[str, float], parameters: dict[str, float]) -> dict[str, float]: ...