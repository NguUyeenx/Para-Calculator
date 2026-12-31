"""Tactical esports dark theme with Formula Red and Carbon Black palette."""

BACKGROUND = '#08080a'
PANEL = '#101116'
PANEL_SECONDARY = '#16171e'
TEXT = '#f1f5f9'
MUTED = '#94a3b8'
DIM = '#64748b'
ACCENT = '#e10600'
ACCENT_HOVER = '#ff2800'
BORDER = '#22242e'

STYLESHEET = '''
QWidget { 
    color: #e2e8f0; 
    font-family: 'Segoe UI', -apple-system, sans-serif; 
    font-size: 13px; 
}
QMainWindow, QWidget#Page, QStackedWidget { 
    background: #08080a; 
}
QFrame#Sidebar { 
    background: #050608; 
    border-right: 1px solid #1c1d24; 
}
QFrame#Card { 
    background: #0f1015; 
    border: 1px solid #20222a; 
    border-radius: 8px; 
}
QFrame#Metric { 
    background: #12131a; 
    border: 1px solid #20222a; 
    border-radius: 8px; 
}
QLabel { 
    background: transparent; 
}
QLabel#Title { 
    font-size: 20px; 
    font-weight: 700; 
    color: #ffffff; 
    letter-spacing: 0.5px; 
}
QLabel#Section { 
    font-size: 10px; 
    font-weight: 700; 
    color: #8f9cae; 
    letter-spacing: 1.5px; 
    text-transform: uppercase; 
}
QLabel#Muted { 
    color: #8393a7; 
    font-size: 12px; 
}
QLabel#MetricValue { 
    font-family: 'Cascadia Code', 'Consolas', monospace; 
    font-size: 24px; 
    font-weight: 700; 
    color: #e10600; 
}
QLabel#Badge { 
    color: #e10600; 
    background: #240707; 
    border: 1px solid #4a1010; 
    border-radius: 5px; 
    padding: 4px 8px; 
    font-weight: 600; 
    font-size: 11px; 
}
QLabel#Warning { 
    color: #facc15; 
    background: #252213; 
    border: 1px solid #4a411e; 
    border-radius: 6px; 
    padding: 8px 10px; 
    font-size: 12px; 
}
QLabel#Error { 
    color: #fca5a5; 
    background: #33171b; 
    border: 1px solid #5c242c; 
    border-radius: 6px; 
    padding: 8px 10px; 
    font-size: 12px; 
}
QPushButton { 
    background: #14151b; 
    border: 1px solid #242630; 
    border-radius: 6px; 
    padding: 7px 12px; 
    font-weight: 600; 
    color: #cbd5e1; 
}
QPushButton:hover { 
    background: #1c1e27; 
    border-color: #3b3e4e; 
    color: #ffffff; 
}
QPushButton:pressed { 
    background: #101116; 
}
QPushButton:disabled { 
    color: #475569; 
    background: #0d0e12; 
    border-color: #181920; 
}
QPushButton#Primary { 
    background: #e10600; 
    color: #ffffff; 
    border: 1px solid #e10600; 
    padding: 9px 18px; 
    font-weight: 700; 
    letter-spacing: 0.5px; 
}
QPushButton#Primary:hover { 
    background: #ff2800; 
    border-color: #ff2800; 
}
QPushButton#Primary:checked { 
    background: #991b1b; 
    color: #ffffff; 
    border-color: #ef4444; 
}
QPushButton#Nav { 
    text-align: left; 
    background: transparent; 
    border: none; 
    border-left: 2px solid transparent; 
    color: #8393a7; 
    padding: 11px 14px; 
    border-radius: 4px; 
    font-size: 12px; 
    font-weight: 600; 
    letter-spacing: 0.5px; 
}
QPushButton#Nav:hover { 
    color: #f1f5f9; 
    background: #15161d; 
}
QPushButton#Nav:checked { 
    background: #240808; 
    color: #ff2800; 
    border-left: 2px solid #e10600; 
    font-weight: 700; 
}
QPushButton#Segment { 
    background: #13141a; 
    border: 1px solid #22242e; 
    border-radius: 5px; 
    padding: 7px 8px; 
    font-family: 'Cascadia Code', 'Consolas', monospace; 
    font-size: 11px; 
    font-weight: 600; 
    color: #94a3b8; 
}
QPushButton#Segment:hover { 
    background: #1b1c24; 
    color: #e2e8f0; 
    border-color: #383b4c; 
}
QPushButton#Segment:checked { 
    background: #e10600; 
    border-color: #e10600; 
    color: #ffffff; 
    font-weight: 700; 
}
QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox { 
    background: #0d0e12; 
    border: 1px solid #22242e; 
    border-radius: 5px; 
    padding: 6px 9px; 
    color: #f1f5f9; 
    selection-background-color: #380a0a; 
}
QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus { 
    border-color: #e10600; 
}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button,
QSpinBox::up-button, QSpinBox::down-button { 
    width: 16px; 
    background: #16171e; 
    border: none; 
}
QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover,
QSpinBox::up-button:hover, QSpinBox::down-button:hover { 
    background: #22242f; 
}
QComboBox QAbstractItemView { 
    background: #101116; 
    border: 1px solid #22242e; 
    selection-background-color: #2e0808; 
    selection-color: #ff2800; 
    padding: 4px; 
}
QTableWidget { 
    background: #0d0e12; 
    alternate-background-color: #121319; 
    gridline-color: #1c1e27; 
    border: 1px solid #20222b; 
    selection-background-color: #2e0808; 
}
QHeaderView::section { 
    background: #14151c; 
    color: #8393a7; 
    border: none; 
    border-bottom: 1px solid #20222b; 
    padding: 6px; 
    font-weight: 600; 
    font-size: 11px; 
}
QCheckBox { 
    spacing: 8px; 
    font-weight: 500; 
}
QCheckBox::indicator { 
    width: 16px; 
    height: 16px; 
    border: 1px solid #323543; 
    border-radius: 3px; 
    background: #0d0e12; 
}
QCheckBox::indicator:hover { 
    border-color: #e10600; 
}
QCheckBox::indicator:checked { 
    background: #e10600; 
    border-color: #e10600; 
}
QProgressBar { 
    border: 1px solid #22242e; 
    border-radius: 5px; 
    text-align: center; 
    background: #0d0e12; 
    color: #f1f5f9; 
    font-size: 11px; 
    font-weight: 600; 
}
QProgressBar::chunk { 
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7f1d1d, stop:1 #e10600); 
    border-radius: 4px; 
}
QScrollArea { 
    background: transparent; 
    border: none; 
}
QScrollBar:vertical { 
    background: #08080a; 
    width: 7px; 
    margin: 0; 
}
QScrollBar::handle:vertical { 
    background: #232530; 
    border-radius: 3px; 
    min-height: 20px; 
}
QScrollBar::handle:vertical:hover { 
    background: #e10600; 
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { 
    height: 0; 
}
QScrollBar:horizontal { 
    background: #08080a; 
    height: 6px; 
    margin: 0; 
}
QScrollBar::handle:horizontal { 
    background: #232530; 
    border-radius: 3px; 
    min-width: 24px; 
}
QScrollBar::handle:horizontal:hover { 
    background: #e10600; 
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { 
    width: 0; 
}
QStatusBar { 
    background: #050608; 
    color: #8393a7; 
    border-top: 1px solid #1c1d24; 
    font-size: 11px; 
}
QToolTip { 
    color: #f1f5f9; 
    background: #13141a; 
    border: 1px solid #282a36; 
    padding: 6px 8px; 
    font-size: 12px; 
}
QMessageBox, QInputDialog { 
    background: #0f1015; 
}
'''
