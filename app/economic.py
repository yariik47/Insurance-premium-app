"""Экономические сценарии: инфляция, инвестиционная доходность и расходы."""
import random
import numpy as np


def simulate_inflation(years, monthly_samples):
    if years < 0 or not monthly_samples:
        raise ValueError("Некорректный срок или отсутствуют выборки инфляции.")
    factors = np.ones(years, dtype=float)
    for year in range(years):
        annual = 1.0
        for samples in monthly_samples[:12]:
            if len(samples):
                value = float(np.random.choice(samples))
                if value <= 0:
                    raise ValueError("Коэффициент инфляции должен быть положительным.")
                annual *= value
        factors[year] = annual
    return factors


def simulate_stock_bond(years, stock_historical, bond_historical):
    stocks, bonds = np.asarray(stock_historical), np.asarray(bond_historical)
    count = min(len(stocks), len(bonds))
    if count == 0:
        raise ValueError("Недостаточно совместных исторических данных по акциям и облигациям.")
    pairs = list(zip(stocks[:count], bonds[:count]))
    monthly = [[] for _ in range(12)]
    for index, pair in enumerate(pairs):
        monthly[index % 12].append(pair)
    for month in range(12):
        if not monthly[month]:
            monthly[month] = pairs

    stock_result, bond_result = np.zeros(years), np.zeros(years)
    for year in range(years):
        stock_factor = bond_factor = 1.0
        for month in range(12):
            stock_return, bond_return = random.choice(monthly[month])
            stock_factor *= 1 + stock_return
            bond_factor *= 1 + bond_return
        stock_result[year], bond_result[year] = stock_factor - 1, bond_factor - 1
    return stock_result, bond_result


def calculate_investment_income(U_prev, r_stock, r_bond, alpha_t, beta_t, r_deposit):
    portfolio_return = alpha_t * r_stock + beta_t * r_bond + (1 - alpha_t - beta_t) * r_deposit
    return U_prev * portfolio_return


def calculate_expenses(Nt_p, Nt_q, P, a1, a2, a3, a4):
    return a1 * Nt_p * P + a2 + a3 * Nt_q + a4
