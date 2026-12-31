import os
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from core.survey_defaults import survey_settings
from core.survey_store import SurveyStore
from core.survey_controller import SurveyController
from ui.overlay_window import OverlayWindow
from ui.main_window import MainWindow

def capture_preview():
    app = QApplication.instance() or QApplication(sys.argv)
    store = SurveyStore("data")
    controller = SurveyController(store)
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)

    window.resize(1120, 720)
    # Switch to Tab 04 (index 3)
    window.nav_group.button(3).click()
    window.show()
    app.processEvents()

    os.makedirs("preview_screens", exist_ok=True)
    pix = window.grab()
    out_path = os.path.abspath("preview_screens/test_appearance_tab.png")
    pix.save(out_path)
    print(f"Captured: {out_path}")
    window.close()
    overlay.close()

if __name__ == "__main__":
    capture_preview()
