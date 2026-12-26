STYLE = '''
QWidget#dashboard { background: #f4f7fb; }
QMainWindow, QDialog { background: #f4f7fb; }
QWidget { font-family: "Segoe UI", "DejaVu Sans"; font-size: 13px; color: #24334b; }
QLabel#title { font-size: 26px; font-weight: 700; }
QLabel#subtitle { color: #6a7890; }
QLabel#deviceFieldName { color: #53657d; }
QGroupBox { background: white; border: 1px solid #dfe6ef; border-radius: 9px;
            margin-top: 14px; padding: 12px 10px 6px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 5px; }
QPushButton { background: white; border: 1px solid #ccd8e8; border-radius: 5px; padding: 7px 13px; }
QPushButton:hover { background: #eaf1ff; border-color: #8dafea; }
QPushButton:pressed { background: #d9e6ff; }
QPushButton:disabled { color: #a1acba; background: #f2f4f7; }
QPushButton#primary { background: #2765dc; color: white; border: 1px solid #2765dc; }
QPushButton#primary:disabled { background: #b7c9e8; border-color: #b7c9e8; }
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit { background: white; padding: 6px; border: 1px solid #ccd8e8; border-radius: 4px; }
QComboBox QAbstractItemView, QAbstractItemView { background: white; color: #24334b; border: 1px solid #ccd8e8; selection-background-color: #dce9ff; selection-color: #24334b; outline: 0; }
QComboBox QAbstractItemView::item, QAbstractItemView::item { background: white; color: #24334b; padding: 6px; min-height: 22px; }
QComboBox QAbstractItemView::item:hover, QAbstractItemView::item:hover { background: #eaf1ff; color: #24334b; }
QMenu { background: white; color: #24334b; border: 1px solid #ccd8e8; }
QMenu::item { padding: 6px 24px 6px 12px; }
QMenu::item:selected { background: #dce9ff; color: #24334b; }
QToolTip { background: #24334b; color: white; border: 1px solid #ccd8e8; padding: 4px; }
QTabWidget::pane { border: 0; }
QTabBar::tab { padding: 10px 20px; margin-right: 4px; border-bottom: 3px solid transparent; }
QTabBar::tab:selected { color: #2765dc; border-bottom: 3px solid #2765dc; background: #eaf1ff; }
QTableWidget { alternate-background-color: #eef3fa; color: #24334b; }
QTableWidget::item:selected { background: #dce9ff; color: #24334b; }
QTableWidget, QPlainTextEdit { background: white; border: 1px solid #dfe6ef; gridline-color: #eef2f7; selection-background-color: #dce9ff; selection-color: #24334b; }
QHeaderView::section { background: #eef3fa; padding: 7px; border: 0; font-weight: 600; }
QProgressBar { border: 1px solid #dfe6ef; border-radius: 4px; background: #f2f5fa; text-align: center; min-height: 20px; }
QProgressBar::chunk { background: #6191e8; border-radius: 3px; }
QStatusBar { background: #eaf0f8; }
QScrollArea { border: 0; background: transparent; }
'''
