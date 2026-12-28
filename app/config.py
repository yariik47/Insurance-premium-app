"""Параметры модели страхования."""
from dataclasses import dataclass, field


@dataclass
class SimConfig:
    ALPHA_RUIN: float = 0.05
    S_DEATH: float = 350_000
    S_SURVIVAL: float = 350_000
    N_CONTRACTS: int = 1_000
    CONTRACT_TERM: int = 10
    AGE: int = 40
    ALPHA_T: float = 0.25
    BETA_T: float = 0.20
    R_DEPOSIT: float = 0.07
    A1: float = 0.025
    A2: float = 1_000
    A3: float = 350
    A4: float = 50_000
    P_MIN: float = 0
    P_MAX: float = 250_000
    BINARY_SEARCH_ITER: int = 20
    PROB_TOLERANCE: float = 0.001
    REL_TOLERANCE: float = 0.05
    CONFIDENCE_LEVEL: float = 0.95
    MIN_SCENARIOS: int = 500
    MAX_SCENARIOS: int = 20_000
    ADAPTIVE_BATCH_SIZE: int = 250
    files: dict = field(default_factory=lambda: {
        "mortality": "", "ipc": "", "stocks": "", "bonds": ""
    })

    def validate(self):
        if not 0 < self.ALPHA_RUIN < 1:
            raise ValueError("Целевая вероятность должна находиться между 0 и 1.")
        if self.N_CONTRACTS <= 0 or self.CONTRACT_TERM <= 0:
            raise ValueError("Число договоров и срок должны быть положительными.")
        if self.ALPHA_T < 0 or self.BETA_T < 0 or self.ALPHA_T + self.BETA_T > 1:
            raise ValueError("Некорректные доли инвестиционного портфеля.")
        if self.P_MIN < 0 or self.P_MAX <= self.P_MIN:
            raise ValueError("Некорректный диапазон поиска премии.")
        if not 0 < self.CONFIDENCE_LEVEL < 1:
            raise ValueError("Уровень доверия должен находиться между 0 и 1.")
        if self.MIN_SCENARIOS <= 0 or self.MAX_SCENARIOS < self.MIN_SCENARIOS:
            raise ValueError("Некорректные ограничения числа сценариев.")
        if self.ADAPTIVE_BATCH_SIZE <= 0 or self.BINARY_SEARCH_ITER <= 0:
            raise ValueError("Размер пакета и число итераций должны быть положительными.")

    def set_file(self, key, path):
        if key not in self.files:
            raise KeyError(f"Неизвестный тип файла: {key}")
        self.files[key] = str(path)
