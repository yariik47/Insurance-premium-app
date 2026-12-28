"""Главное окно приложения оценки страховых премий."""
import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QMainWindow, QMessageBox, QPushButton, QSpinBox, QDoubleSpinBox,
    QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
    QHeaderView,
)
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavigationToolbar

from config import SimConfig
from data_loader import (
    load_mortality_table, load_inflation_data, load_stock_returns,
    load_bond_returns, prepare_monthly_ipc_samples,
)
from workers import CalculationWorker


DARK_THEME = """
QMainWindow, QWidget { background-color: #1e1e2f; color: #eeeeee; }
QWidget { font-family: 'Segoe UI', sans-serif; font-size: 10pt; }
QGroupBox { font-weight: bold; border: 1px solid #3a3a5c; border-radius: 8px; margin-top: 10px; padding: 12px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }
QPushButton { background-color: #3f51b5; color: white; border: none; padding: 9px 14px; border-radius: 6px; font-weight: bold; }
QPushButton:hover { background-color: #5c6bc0; }
QPushButton:disabled { background-color: #555555; color: #999999; }
QLineEdit, QDoubleSpinBox, QComboBox, QSpinBox { background-color: #2d2d44; color: white; border: 1px solid #4a4a6b; border-radius: 5px; padding: 5px; }
QLabel { color: #c4c4d8; }
QTableWidget { background-color: #25253a; color: white; gridline-color: #3a3a5c; alternate-background-color: #2d2d44; }
QHeaderView::section { background-color: #2d2d44; color: white; padding: 7px; border: none; }
QTabWidget::pane { border: 1px solid #3a3a5c; border-radius: 6px; }
QTabBar::tab { background: #2d2d44; color: #aaaaaa; padding: 9px 16px; }
QTabBar::tab:selected { background: #3f51b5; color: white; }
"""


class ChartWindow(QMainWindow):
    def __init__(self, insurance_type, history, premium, target_probability):
        super().__init__()
        self.setWindowTitle(f"График — {insurance_type}")
        self.resize(850, 620)
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        figure = Figure(figsize=(8, 5), dpi=100)
        canvas = FigureCanvas(figure)
        layout.addWidget(NavigationToolbar(canvas, self))
        axis = figure.subplots()
        figure.patch.set_facecolor("#1e1e2f")
        axis.set_facecolor("#1e1e2f")
        axis.tick_params(colors="#dddddd")
        axis.xaxis.label.set_color("#dddddd")
        axis.yaxis.label.set_color("#dddddd")
        axis.title.set_color("#ffffff")
        axis.grid(True, alpha=0.25)

        if history:
            ordered = sorted(history, key=lambda item: item[0])
            premiums = [item[0] for item in ordered]
            probabilities = [item[1] for item in ordered]
            axis.plot(premiums, probabilities, marker="o", linewidth=2,
                      markersize=4, label="Вероятность разорения")
            axis.axvline(premium, linestyle="--", linewidth=1.8,
                         label=f"P* = {premium:,.0f} руб.")
            axis.axhline(target_probability, linestyle=":", linewidth=1.5,
                         label=f"Целевой уровень α = {target_probability:.3f}")
            axis.set_xlim(left=0)
            axis.set_ylim(bottom=0)
            axis.legend(facecolor="#2d2d44", labelcolor="white")

        axis.set_xlabel("Страховая премия, руб./год")
        axis.set_ylabel("Вероятность разорения")
        axis.set_title(f"{insurance_type}: минимальная премия {premium:,.0f} руб./год")
        layout.addWidget(canvas)
        close_button = QPushButton("Закрыть")
        close_button.clicked.connect(self.close)
        layout.addWidget(close_button, alignment=Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(DARK_THEME)


class MainWindow(QMainWindow):
    FILE_FIELDS = (
        ("Таблица смертности", "mortality"),
        ("Индекс потребительских цен", "ipc"),
        ("Доходности акций", "stocks"),
        ("Доходности облигаций", "bonds"),
    )

    def __init__(self):
        super().__init__()
        self.cfg = SimConfig()
        self.file_loaded = {key: False for _, key in self.FILE_FIELDS}
        self.file_labels = {}
        self.history_map = {}
        self.results_data = []
        self.worker = None
        self.chart_windows = []
        self.setWindowTitle("Оценка страховых премий")
        self.resize(1100, 820)
        self._build_ui()
        self.setStyleSheet(DARK_THEME)

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)
        self._build_data_tab()
        self._build_parameters_tab()
        self._build_results_tab()
        self._build_charts_tab()

        controls = QHBoxLayout()
        self.start_button = QPushButton("НАЧАТЬ ОЦЕНКУ")
        self.start_button.setMinimumHeight(46)
        self.start_button.clicked.connect(self.start_calculation)
        self.stop_button = QPushButton("ОСТАНОВИТЬ ОЦЕНКУ")
        self.stop_button.setMinimumHeight(46)
        self.stop_button.setEnabled(False)
        self.stop_button.setStyleSheet("QPushButton { background-color: #c0392b; }")
        self.stop_button.clicked.connect(self.stop_calculation)
        controls.addWidget(self.start_button)
        controls.addWidget(self.stop_button)
        root.addLayout(controls)

        self.status_label = QLabel("Готово к работе. Загрузите данные и настройте параметры.")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("padding: 9px; background-color: #2d2d44; border-radius: 6px;")
        root.addWidget(self.status_label)

    def _build_data_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        group = QGroupBox("Загрузка исходных данных")
        form = QFormLayout(group)
        for label, key in self.FILE_FIELDS:
            row = QHBoxLayout()
            button = QPushButton("Выбрать CSV")
            button.clicked.connect(lambda checked=False, file_key=key: self.select_file(file_key))
            info = QLabel("Файл не выбран")
            info.setAlignment(Qt.AlignmentFlag.AlignRight)
            row.addWidget(button)
            row.addWidget(info, stretch=1)
            form.addRow(label, row)
            self.file_labels[key] = info
        layout.addWidget(group)
        layout.addStretch()
        self.tabs.addTab(tab, "Данные")

    @staticmethod
    def _spin(form, label, minimum, maximum, value, step=1, decimals=0):
        widget = QDoubleSpinBox() if decimals else QSpinBox()
        widget.setRange(minimum, maximum)
        widget.setValue(value)
        widget.setSingleStep(step)
        if decimals:
            widget.setDecimals(decimals)
        form.addRow(label, widget)
        return widget

    def _build_parameters_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        group = QGroupBox("Параметры оценки")
        form = QFormLayout(group)
        self.sp_alpha = self._spin(form, "Целевая вероятность разорения", 0.01, 0.10, 0.05, 0.01, 3)
        self.sp_sd = self._spin(form, "Выплата при смерти, руб.", 100000, 1000000, 350000, 10000)
        self.sp_ss = self._spin(form, "Выплата при дожитии, руб.", 100000, 1000000, 350000, 10000)
        self.sp_n = self._spin(form, "Число договоров", 500, 100000, 1000, 100)
        self.sp_term = self._spin(form, "Срок договора, лет", 5, 30, 10, 1)
        self.sp_age = self._spin(form, "Возраст страхователя, лет", 18, 70, 40, 1)
        self.sp_at = self._spin(form, "Доля акций", 0, 0.5, 0.25, 0.05, 3)
        self.sp_bt = self._spin(form, "Доля облигаций", 0, 0.4, 0.20, 0.05, 3)
        self.sp_rd = self._spin(form, "Ставка депозита, %", 0, 20, 7, 0.5, 2)
        self.sp_a1 = self._spin(form, "Расходы A1", 0, 0.3, 0.025, 0.005, 3)
        self.sp_a2 = self._spin(form, "Расходы A2, руб.", 0, 10000, 1000, 100)
        self.sp_a3 = self._spin(form, "Расходы A3, руб.", 0, 1000, 350, 50)
        self.sp_a4 = self._spin(form, "Расходы A4, руб.", 0, 100000, 50000, 1000)
        layout.addWidget(group)
        layout.addStretch()
        self.tabs.addTab(tab, "Параметры")

    def _build_results_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        group = QGroupBox("Результаты оценки")
        group_layout = QVBoxLayout(group)
        self.results_table = QTableWidget(0, 3)
        self.results_table.setHorizontalHeaderLabels([
            "Тип страхования", "Минимальная премия, руб./год", "Вероятность разорения"
        ])
        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.results_table.setAlternatingRowColors(True)
        group_layout.addWidget(self.results_table)
        layout.addWidget(group)
        self.tabs.addTab(tab, "Результаты")

    def _build_charts_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.addWidget(QLabel("После оценки выберите тип страхования для просмотра графика."))
        self.chart_buttons = {}
        for key, title in (("RSG", "Показать график РСЖ"),
                           ("NSG", "Показать график НСЖ"),
                           ("SSG", "Показать график ССЖ")):
            button = QPushButton(title)
            button.setMinimumHeight(48)
            button.setEnabled(False)
            button.clicked.connect(lambda checked=False, kind=key: self.show_chart(kind))
            layout.addWidget(button)
            self.chart_buttons[key] = button
        layout.addStretch()
        self.tabs.addTab(tab, "Графики")

    def select_file(self, key):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите CSV-файл", "", "CSV files (*.csv);;All files (*.*)")
        if not path:
            return
        old_path = self.cfg.files[key]
        self.cfg.set_file(key, path)
        try:
            self._validate_file(key)
            self.file_loaded[key] = True
            self.file_labels[key].setText(os.path.basename(path))
            self.file_labels[key].setStyleSheet("color: #4caf50;")
            self.status_label.setText(f"Файл загружен: {os.path.basename(path)}")
        except Exception as exc:
            self.cfg.set_file(key, old_path)
            self.file_loaded[key] = bool(old_path)
            self.file_labels[key].setText(os.path.basename(old_path) if old_path else "Файл не выбран")
            self.file_labels[key].setStyleSheet("color: #f44336;")
            QMessageBox.warning(self, "Ошибка загрузки", str(exc))

    def _validate_file(self, key):
        if key == "mortality":
            ages, lx = load_mortality_table(self.cfg)
            if len(lx) < 2:
                raise ValueError("Таблица смертности пуста или содержит слишком мало строк.")
            if self.sp_age.value() not in ages:
                raise ValueError(f"Возраст {self.sp_age.value()} отсутствует в таблице смертности.")
        elif key == "ipc":
            values = load_inflation_data(self.cfg)
            if len(values) < 12:
                raise ValueError("В файле ИПЦ должно быть не менее 12 месячных значений.")
            if not 0.9 <= values.mean() <= 1.1:
                raise ValueError(f"Среднее значение ИПЦ {values.mean():.4f}; ожидаются коэффициенты около 1.0.")
        elif key == "stocks" and len(load_stock_returns(self.cfg)) < 2:
            raise ValueError("Недостаточно корректных данных по доходности акций.")
        elif key == "bonds" and len(load_bond_returns(self.cfg)) < 2:
            raise ValueError("Недостаточно корректных данных по доходности облигаций.")

    def _update_config(self):
        self.cfg.ALPHA_RUIN = self.sp_alpha.value()
        self.cfg.S_DEATH = self.sp_sd.value()
        self.cfg.S_SURVIVAL = self.sp_ss.value()
        self.cfg.N_CONTRACTS = self.sp_n.value()
        self.cfg.CONTRACT_TERM = self.sp_term.value()
        self.cfg.AGE = self.sp_age.value()
        self.cfg.ALPHA_T = self.sp_at.value()
        self.cfg.BETA_T = self.sp_bt.value()
        self.cfg.R_DEPOSIT = self.sp_rd.value() / 100
        self.cfg.A1, self.cfg.A2 = self.sp_a1.value(), self.sp_a2.value()
        self.cfg.A3, self.cfg.A4 = self.sp_a3.value(), self.sp_a4.value()
        self.cfg.validate()

    def _load_data(self):
        ages, lx = load_mortality_table(self.cfg)
        ipc = load_inflation_data(self.cfg)
        stocks, bonds = load_stock_returns(self.cfg), load_bond_returns(self.cfg)
        if len(ipc) < 12 or not len(stocks) or not len(bonds):
            raise ValueError("Недостаточно данных ИПЦ, акций или облигаций для расчёта.")
        if self.cfg.AGE not in ages:
            raise ValueError(f"Возраст {self.cfg.AGE} отсутствует в таблице смертности.")
        if self.cfg.AGE + self.cfg.CONTRACT_TERM > ages[-1]:
            raise ValueError("Таблица смертности не покрывает возраст страхователя плюс срок договора.")
        return ages, lx, stocks, bonds, prepare_monthly_ipc_samples(ipc)

    def _set_running(self, running):
        self.start_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
        for widget in (self.sp_alpha, self.sp_sd, self.sp_ss, self.sp_n, self.sp_term,
                       self.sp_age, self.sp_at, self.sp_bt, self.sp_rd, self.sp_a1,
                       self.sp_a2, self.sp_a3, self.sp_a4):
            widget.setEnabled(not running)

    def start_calculation(self):
        if self.worker and self.worker.isRunning():
            QMessageBox.information(self, "Расчёт", "Расчёт уже выполняется.")
            return
        missing = [label for label, key in self.FILE_FIELDS if not self.file_loaded[key]]
        if missing:
            QMessageBox.warning(self, "Не загружены данные", "Загрузите файлы:\n\n• " + "\n• ".join(missing))
            self.tabs.setCurrentIndex(0)
            return
        try:
            self._update_config()
            ages, lx, stocks, bonds, monthly_ipc = self._load_data()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка подготовки расчёта", str(exc))
            return

        self.results_data, self.history_map = [], {}
        self.results_table.setRowCount(0)
        for button in self.chart_buttons.values():
            button.setEnabled(False)
        self._set_running(True)
        self.status_label.setText("Выполняется оценка. Это может занять некоторое время...")
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        self.worker = CalculationWorker(self.cfg, stocks, bonds, lx, ages, monthly_ipc)
        self.worker.progress.connect(self.status_label.setText)
        self.worker.failed.connect(self._on_worker_error)
        self.worker.completed.connect(self._on_completed)
        self.worker.start()

    def stop_calculation(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.stop_button.setEnabled(False)
            self.status_label.setText("Запрошена остановка. Ожидайте завершения текущего пакета...")
        else:
            QMessageBox.information(self, "Остановка", "Активный расчёт отсутствует.")

    def _on_worker_error(self, message):
        QMessageBox.critical(self, "Ошибка расчёта", message)

    def _on_completed(self, results, histories, was_stopped):
        QApplication.restoreOverrideCursor()
        self._set_running(False)
        if was_stopped:
            self.status_label.setText("Оценка остановлена или завершилась с ошибкой.")
            return
        self.results_data, self.history_map = results, histories
        self.results_table.setRowCount(len(results))
        for row, values in enumerate(results):
            for column, value in enumerate(values):
                self.results_table.setItem(row, column, QTableWidgetItem(str(value)))
        for key, button in self.chart_buttons.items():
            button.setEnabled(key in histories)
        self.status_label.setText("Оценка завершена.")
        if results:
            QMessageBox.information(self, "Готово", "Расчёт завершён. Результаты и графики доступны в соответствующих вкладках.")

    def show_chart(self, insurance_type):
        if insurance_type not in self.history_map:
            QMessageBox.warning(self, "Нет данных", "Для выбранного типа страхования нет истории расчёта.")
            return
        row = next((item for item in self.results_data if item[0] == insurance_type), None)
        if row is None:
            return
        premium = float(row[1].replace(",", ""))
        window = ChartWindow(insurance_type, self.history_map[insurance_type], premium, self.cfg.ALPHA_RUIN)
        self.chart_windows.append(window)
        window.show()

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            answer = QMessageBox.question(
                self, "Расчёт выполняется", "Остановить расчёт и закрыть приложение?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.No:
                event.ignore()
                return
            self.worker.stop()
            self.worker.wait()
        event.accept()
