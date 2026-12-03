class CalibrationRecord:
    def __init__(self, parameter: str, value: float, unit: str, method: str, dataset_id: str):
        self.parameter = parameter
        self.value = value
        self.unit = unit
        self.method = method
        self.dataset_id = dataset_id