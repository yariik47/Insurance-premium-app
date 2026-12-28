"""Моделирование численности доживших и умерших застрахованных."""
import numpy as np


def simulate_population_path(age, n_contracts, lx_array, n_years, ages=None, rng=None):
    lx = np.asarray(lx_array, dtype=float)
    if n_contracts <= 0 or n_years < 0:
        raise ValueError("Число договоров должно быть положительным, срок — неотрицательным.")
    if len(lx) < 2:
        raise ValueError("Таблица смертности должна содержать минимум две строки.")
    if ages is None:
        start = int(age)  # Совместимость с прежним форматом: индекс массива равен возрасту.
    else:
        age_values = np.asarray(ages, dtype=int)
        if len(age_values) != len(lx):
            raise ValueError("Массивы ages и lx имеют разную длину.")
        matches = np.flatnonzero(age_values == int(age))
        if not len(matches):
            raise ValueError(f"Возраст {age} отсутствует в таблице смертности.")
        start = int(matches[0])
    years = min(int(n_years), len(lx) - start - 1)
    if years <= 0:
        return np.zeros(0, dtype=int), np.zeros(0, dtype=int)
    if np.any(lx < 0):
        raise ValueError("Значения lx не могут быть отрицательными.")

    q = np.zeros(years)
    for t in range(years):
        current, following = lx[start + t], lx[start + t + 1]
        q[t] = np.clip((current - following) / current, 0, 1) if current > 0 else 0

    generator = rng if rng is not None else np.random.default_rng()
    alive = np.ones(n_contracts, dtype=bool)
    survivors = np.zeros(years, dtype=int)
    deaths = np.zeros(years, dtype=int)
    for t, probability in enumerate(q):
        died = alive & (generator.random(n_contracts) < probability)
        survived = alive & ~died
        survivors[t], deaths[t] = survived.sum(), died.sum()
        alive = survived
    return survivors, deaths
