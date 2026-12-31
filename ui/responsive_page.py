"""Stack feature columns when their minimum widths exceed the viewport."""
from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QWidget, QBoxLayout, QLabel


class ResponsivePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []
        self._viewport = None

    def set_columns(self, columns):
        self.columns = columns
        self.add_responsive_row(columns)

    def add_responsive_row(self, row, padding=0):
        self._rows.append((row, padding))

    def attach_viewport(self, viewport):
        self._viewport = viewport
        viewport.installEventFilter(self)
        for label in self.findChildren(QLabel):
            if label.objectName() in ('Section', 'Muted', 'MetricValue'):
                label.setWordWrap(True)
        self._fit_columns()

    def eventFilter(self, watched, event):
        if watched is self._viewport and event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self._fit_columns()
        return False

    def event(self, event):
        if event.type() == QEvent.Type.LayoutRequest and getattr(self, '_viewport', None) is not None:
            self._fit_columns()
        return super().event(event)

    def _fit_columns(self):
        for row, padding in self._rows:
            widths = []
            for i in range(row.count()):
                item = row.itemAt(i)
                widths.append(max(0, item.widget().minimumSizeHint().width() if item.widget() is not None
                                  else item.layout().minimumSize().width() if item.layout() is not None else 0))
            needed = sum(widths) + max(0, len(widths)-1)*max(0, row.spacing())
            direction = QBoxLayout.Direction.TopToBottom if needed > self._viewport.width()-8-padding else QBoxLayout.Direction.LeftToRight
            if row.direction() != direction:
                row.setDirection(direction)
                self.updateGeometry()
