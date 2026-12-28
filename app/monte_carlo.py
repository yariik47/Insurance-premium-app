"""Адаптивное моделирование Монте-Карло и поиск страховой премии."""
import math
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
from scipy.stats import norm
from economic import simulate_inflation, simulate_stock_bond
from insurance import sim_type


def run_scenario(args):
    insurance_type, cfg, inflation, stocks, bonds, premium, lx, ages = args
    return sim_type(insurance_type, cfg, inflation, stocks, bonds, premium, lx, ages=ages)


def calculate_required_scenarios(p_hat, cfg):
    if p_hat <= 0 or p_hat >= 1:
        return cfg.MAX_SCENARIOS
    z = norm.ppf((1 + cfg.CONFIDENCE_LEVEL) / 2)
    required = z**2 * (1 - p_hat) / (cfg.REL_TOLERANCE**2 * p_hat)
    return max(cfg.MIN_SCENARIOS, min(cfg.MAX_SCENARIOS, int(required) + 1))


def monte_carlo_with_adaptive_scenarios(ins_type, cfg, stocks_data, bonds_data, lx_data,
                                        monthly_ipc_samples, P, stop_check=None,
                                        verbose=False, ages=None):
    total_scenarios = total_ruined = 0
    p_hat = 0.5
    z = norm.ppf((1 + cfg.CONFIDENCE_LEVEL) / 2)

    while total_scenarios < cfg.MAX_SCENARIOS:
        if stop_check and stop_check():
            return None, None, None
        batch = min(cfg.ADAPTIVE_BATCH_SIZE, cfg.MAX_SCENARIOS - total_scenarios)
        if verbose:
            print(f"      Пакет: +{batch} сценариев (всего {total_scenarios + batch})")
        scenarios = []
        for _ in range(batch):
            if stop_check and stop_check():
                return None, None, None
            inflation = simulate_inflation(cfg.CONTRACT_TERM, monthly_ipc_samples)
            stock_returns, bond_returns = simulate_stock_bond(
                cfg.CONTRACT_TERM, stocks_data, bonds_data
            )
            scenarios.append((ins_type, cfg, inflation, stock_returns,
                              bond_returns, P, lx_data, ages))

        batch_ruined = 0
        with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
            futures = [pool.submit(run_scenario, item) for item in scenarios]
            for future in as_completed(futures):
                if stop_check and stop_check():
                    for pending in futures:
                        pending.cancel()
                    return None, None, None
                ruined, _ = future.result()
                batch_ruined += int(ruined)

        total_ruined += batch_ruined
        total_scenarios += batch
        p_hat = total_ruined / total_scenarios
        required = calculate_required_scenarios(p_hat, cfg)
        if p_hat > 0:
            standard_error = math.sqrt(p_hat * (1 - p_hat) / total_scenarios)
            relative_error = z * standard_error / p_hat
        else:
            relative_error = float("inf")
        if verbose:
            print(f"      p̂={p_hat:.4f}; нужно {required}; относительная погрешность {relative_error:.1%}")
        if total_scenarios >= required:
            break

    return total_ruined, p_hat, total_scenarios


def find_min_premium_adaptive(ins_type, cfg, stocks_data, bonds_data, lx_data,
                              monthly_ipc_samples, stop_check=None, verbose=True, ages=None):
    cfg.validate()
    low, high = float(cfg.P_MIN), float(cfg.P_MAX)
    history = []
    print(f"\n{'=' * 52}\nРасчёт {ins_type} методом Монте-Карло")
    print(f"Целевая вероятность α={cfg.ALPHA_RUIN}; доверие={cfg.CONFIDENCE_LEVEL:.0%}")

    for iteration in range(cfg.BINARY_SEARCH_ITER):
        if stop_check and stop_check():
            raise InterruptedError("Расчёт остановлен.")
        middle = (low + high) / 2
        print(f"\nИтерация {iteration + 1}: P={middle:,.0f} руб.")
        result = monte_carlo_with_adaptive_scenarios(
            ins_type, cfg, stocks_data, bonds_data, lx_data,
            monthly_ipc_samples, middle, stop_check, verbose, ages
        )
        if result[0] is None:
            raise InterruptedError("Расчёт остановлен.")
        _, probability, count = result
        history.append((middle, probability))
        print(f"  p={probability:.4f}; сценариев={count}")
        if probability <= cfg.ALPHA_RUIN:
            high = middle
        else:
            low = middle
        # Вероятность около целевого уровня сама по себе не означает,
        # что найден ценовой порог. Продолжаем бисекцию до сужения интервала.
        if high - low < 100:
            break

    feasible = [item for item in history if item[1] <= cfg.ALPHA_RUIN]
    if not feasible:
        raise ValueError(
            f"Не удалось найти премию с вероятностью разорения не выше "
            f"{cfg.ALPHA_RUIN:.4f} в диапазоне {cfg.P_MIN:,.0f}–{cfg.P_MAX:,.0f} руб. "
            "Увеличьте P_MAX или проверьте исходные данные."
        )
    # Верхняя граница должна соответствовать реально проверенной допустимой премии.
    best_premium, final_probability = min(feasible, key=lambda item: item[0])
    high = best_premium
    print(f"\nРЕЗУЛЬТАТ {ins_type}: P*={high:,.0f} руб./год; p={final_probability:.4f}")
    return high, final_probability, history
