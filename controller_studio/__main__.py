"""Application entry point."""
import sys
from PySide6.QtWidgets import QApplication, QMessageBox
from .ui.style import STYLE

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    app.setApplicationName('Controller Studio')
    app.setOrganizationName('ControllerStudio')
    try:
        from .ui.window import MainWindow
        window = MainWindow()
    except Exception as error:
        QMessageBox.critical(None,'Controller Studio could not start',str(error))
        return 1
    window.show()
    return app.exec()

if __name__ == '__main__':
    raise SystemExit(main())
