import numpy as np
from demographic import simulate_population_path
from economic import calculate_expenses, calculate_investment_income
from insurance import simulate_RSG


def test_population_path_lengths():
    ages = np.arange(18, 101)
    lx = np.linspace(100000, 100, len(ages))
    survivors, deaths = simulate_population_path(30, 100, lx, 10, ages=ages)
    assert len(survivors) == len(deaths) == 10
    assert np.all(survivors + deaths <= 100)


def test_expenses_formula():
    assert calculate_expenses(100, 2, 1000, 0.1, 50, 20, 30) == 10120


def test_investment_income_formula():
    result = calculate_investment_income(1000, 0.1, 0.05, 0.4, 0.2, 0.03)
    assert abs(result - 62) < 1e-9


def test_rsg_full_term():
    ages = np.arange(18, 101)
    lx = np.linspace(100000, 100, len(ages))
    result = simulate_RSG(30, 100, np.ones(5), np.zeros(5), np.zeros(5), 1000,
                          lx, 0.01, 10, 5, 20, 0.3, 0.2, 0.05, 10000,
                          ages=ages)
    assert isinstance(result[0], bool)
