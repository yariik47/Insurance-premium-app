"""QThread-обёртка для расчётов, чтобы интерфейс не зависал."""
from PyQt6.QtCore import QThread, pyqtSignal
from monte_carlo import find_min_premium_adaptive


class CalculationWorker(QThread):
    progress = pyqtSignal(str)
    completed = pyqtSignal(list, dict, bool)
    failed = pyqtSignal(str)

    def __init__(self, cfg, stocks, bonds, lx, ages, monthly_ipc_samples):
        super().__init__()
        self.cfg, self.stocks, self.bonds = cfg, stocks, bonds
        self.lx, self.ages = lx, ages
        self.monthly_ipc_samples = monthly_ipc_samples
        self._stop_requested = False

    def stop(self):
        self._stop_requested = True

    def _is_stopped(self):
        return self._stop_requested

    def run(self):
        results, histories, stopped = [], {}, False
        try:
            for insurance_type in ("RSG", "NSG", "SSG"):
                if self._stop_requested:
                    stopped = True
                    break
                self.progress.emit(f"Расчёт {insurance_type}: поиск минимальной премии...")
                premium, probability, history = find_min_premium_adaptive(
                    insurance_type, self.cfg, self.stocks, self.bonds, self.lx,
                    self.monthly_ipc_samples, stop_check=self._is_stopped,
                    verbose=True, ages=self.ages,
                )
                if self._stop_requested:
                    stopped = True
                    break
                histories[insurance_type] = history
                results.append([insurance_type, f"{premium:,.0f}", f"{probability:.4f}"])
                self.progress.emit(f"{insurance_type}: P*={premium:,.0f} руб.; p={probability:.4f}")
        except InterruptedError:
            stopped = True
        except Exception as exc:
            self.failed.emit(str(exc))
            stopped = True
        self.completed.emit(results, histories, stopped)
