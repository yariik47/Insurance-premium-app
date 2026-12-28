"""Расчёт динамики капитала для РСЖ, НСЖ и ССЖ."""
from demographic import simulate_population_path
from economic import calculate_investment_income, calculate_expenses


def _simulate(age, n_contracts, inflation, stocks, bonds, premium, lx, a1, a2, a3, a4,
              alpha_t, beta_t, deposit_rate, death_benefit=0, survival_benefit=0,
              initial_capital=0, ages=None):
    years = len(inflation)
    if len(stocks) < years or len(bonds) < years:
        raise ValueError("Массивы доходностей короче срока моделирования.")
    survivors, deaths = simulate_population_path(
        age, n_contracts, lx, years, ages=ages
    )
    if len(survivors) < years:
        raise ValueError("Таблица смертности не покрывает весь срок договора.")

    capital = float(initial_capital)
    for t in range(years):
        income = calculate_investment_income(
            capital, stocks[t], bonds[t], alpha_t, beta_t, deposit_rate
        )
        expenses = calculate_expenses(
            survivors[t], deaths[t], premium, a1, a2, a3, a4
        )
        capital += income + survivors[t] * premium - expenses
        capital -= death_benefit * deaths[t] * inflation[t]
        if t == years - 1 and survival_benefit:
            capital -= survival_benefit * survivors[t] * inflation[t]
        if capital < 0:
            return True, capital
    return False, capital


def simulate_RSG(age, n_contracts, inflation_factors, r_stock, r_bond, P, lx_array,
                 a1, a2, a3, a4, alpha_t, beta_t, r_deposit, s_death,
                 initial_capital=0, ages=None):
    return _simulate(age, n_contracts, inflation_factors, r_stock, r_bond, P, lx_array,
                     a1, a2, a3, a4, alpha_t, beta_t, r_deposit,
                     death_benefit=s_death, initial_capital=initial_capital, ages=ages)


def simulate_NSG(age, n_contracts, inflation_factors, r_stock, r_bond, P, lx_array,
                 a1, a2, a3, a4, alpha_t, beta_t, r_deposit, s_survival,
                 initial_capital=0, ages=None):
    return _simulate(age, n_contracts, inflation_factors, r_stock, r_bond, P, lx_array,
                     a1, a2, a3, a4, alpha_t, beta_t, r_deposit,
                     survival_benefit=s_survival, initial_capital=initial_capital, ages=ages)


def simulate_SSG(age, n_contracts, inflation_factors, r_stock, r_bond, P, lx_array,
                 a1, a2, a3, a4, alpha_t, beta_t, r_deposit, s_death, s_survival,
                 initial_capital=0, ages=None):
    return _simulate(age, n_contracts, inflation_factors, r_stock, r_bond, P, lx_array,
                     a1, a2, a3, a4, alpha_t, beta_t, r_deposit,
                     death_benefit=s_death, survival_benefit=s_survival,
                     initial_capital=initial_capital, ages=ages)


SIMULATION_FUNCTIONS = {"RSG": simulate_RSG, "NSG": simulate_NSG, "SSG": simulate_SSG}


def sim_type(ins_type, cfg, inflation, r_stock, r_bond, P, lx, ages=None):
    simulation = SIMULATION_FUNCTIONS.get(ins_type)
    if simulation is None:
        raise ValueError(f"Неизвестный тип страхования: {ins_type}")
    common = (cfg.AGE, cfg.N_CONTRACTS, inflation, r_stock, r_bond, P, lx,
              cfg.A1, cfg.A2, cfg.A3, cfg.A4, cfg.ALPHA_T, cfg.BETA_T, cfg.R_DEPOSIT)
    if ins_type == "RSG":
        return simulation(*common, cfg.S_DEATH, ages=ages)
    if ins_type == "NSG":
        return simulation(*common, cfg.S_SURVIVAL, ages=ages)
    return simulation(*common, cfg.S_DEATH, cfg.S_SURVIVAL, ages=ages)
