"""Input-pass-through minimap projection in monitor-local physical pixels."""

import time

from PyQt6.QtCore import QPointF, QRectF, QTimer, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QApplication, QWidget

from core.win32_input import NativeInputError, Win32API
from core.display_context import DisplayContext, select_screen
from core.spike_vision import detection_rect
from core.survey_defaults import DEFAULT_APPEARANCE
from ui.spike_page import COLORS
from ui.landing_reticle import paint_reticle,reticle_size


class OverlayWindow(QWidget):
    def __init__(self, controller):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                 | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                 | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self.controller = controller
        self._closed = False
        self._capture_suspended = False
        self.setWindowTitle('Para Calculator Overlay')
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.api = Win32API()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self._frame)
        self._deadline = 0.0
        self._monitor_warning = ''
        self._watched_screens = []

        # Pre-allocated graphics resources for optimal 60 FPS rendering
        self._pen_guide = QPen(QColor(0, 245, 196, 120), 1.0, Qt.PenStyle.DashLine)
        self._pen_reticle = QPen(QColor('#00f5c4'), 1.1)
        self._pen_first_contact = QPen(QColor('#fbbf24'), 1.1)
        self._pen_badge_border = QPen(QColor(0, 245, 196, 140), 0.8)
        self._brush_reticle = QBrush(QColor(8, 14, 22, 175))
        self._brush_badge = QBrush(QColor(8, 14, 22, 215))
        self._brush_center = QBrush(QColor('#00f5c4'))

        self._pen_calib_ring = QPen(QColor(0, 245, 196, 180), 1.2)
        self._pen_calib_dash = QPen(QColor(120, 230, 210, 110), 0.9, Qt.PenStyle.DashLine)
        self._pen_calib_cross = QPen(QColor('#ffffff'), 1.5)
        self._brush_calib_fill = QBrush(QColor(10, 25, 28, 20))

        self._font_status = QFont('Segoe UI', 10, QFont.Weight.DemiBold)
        self._font_tag = QFont('Segoe UI', 9, QFont.Weight.Bold)
        self._font_spike = QFont('Segoe UI', 24, QFont.Weight.Bold)

        self._cached_clip_key = None
        self._cached_clip_path = None
        self._toast_data = None

        self._update_appearance_styles()

        controller.changed.connect(self._refresh)
        controller.running_changed.connect(self.set_running)
        if hasattr(controller, 'ability_cycled'):
            controller.ability_cycled.connect(self.show_ability_toast)
        QApplication.instance().screenAdded.connect(self._screens_changed)
        QApplication.instance().screenRemoved.connect(self._screens_changed)
        self._configure_screen()

    def _update_appearance_styles(self) -> None:
        app = self.controller.config.get('appearance', DEFAULT_APPEARANCE)
        color_str = app.get('theme_color', '#00f5c4')
        theme_color = QColor(color_str)
        if not theme_color.isValid():
            theme_color = QColor('#00f5c4')
        alpha = float(app.get('opacity', 0.85))

        r, g, b = theme_color.red(), theme_color.green(), theme_color.blue()

        self._pen_guide = QPen(QColor(r, g, b, round(120 * alpha)), 1.0, Qt.PenStyle.DashLine)
        self._pen_reticle = QPen(QColor(r, g, b, round(255 * alpha)), 1.1)
        self._brush_center = QBrush(QColor(r, g, b, round(255 * alpha)))
        self._pen_badge_border = QPen(QColor(r, g, b, round(140 * alpha)), 0.8)
        self._brush_badge = QBrush(QColor(8, 14, 22, round(215 * alpha)))
        self._brush_status_bg = QBrush(QColor(8, 14, 22, round(215 * alpha)))
        self._pen_hud_border = QPen(QColor(60, 85, 110, round(110 * alpha)), 1)

        self._pen_calib_ring = QPen(QColor(r, g, b, round(180 * alpha)), 1.2)
        self._pen_calib_dash = QPen(QColor(r, g, b, round(110 * alpha)), 0.9, Qt.PenStyle.DashLine)

    @property
    def physical_size(self):
        return self.width() * self.devicePixelRatioF(), self.height() * self.devicePixelRatioF()

    def _screens_changed(self, *_):
        self._configure_screen()

    def _configure_screen(self):
        screens = QApplication.screens()
        if not screens:
            return
        for current in screens:
            if current not in self._watched_screens:
                current.geometryChanged.connect(self._screens_changed)
                current.logicalDotsPerInchChanged.connect(self._screens_changed)
        self._watched_screens = screens
        requested = self.controller.config['monitor_name']
        screen = select_screen(requested, screens, QApplication.primaryScreen())
        if requested and screen.name() != requested and self._monitor_warning != requested:
            self._monitor_warning = requested
            self.controller.notice.emit('Selected monitor is unavailable; using the primary monitor.')
        self.winId()
        if self.windowHandle().screen() != screen:
            self.windowHandle().setScreen(screen)
        if self.geometry() != screen.geometry():
            self.setGeometry(screen.geometry())
        context = DisplayContext.from_screen(screen, screens.index(screen))
        self.controller.set_display(context.identity, context.physical_size)

    def _refresh(self):
        if self._closed:
            return
        self._configure_screen()
        self._update_appearance_styles()
        self.set_running(self.controller.running)
        self.update()

    def set_running(self, running: bool):
        if self._closed:
            return
        visible = (running or self.controller.config['spike']['enabled']) and not getattr(self.controller, 'marking', False) and not self._capture_suspended
        if visible:
            self._configure_screen()
            self.show()
            if not self.timer.isActive():
                self._deadline = time.perf_counter()
                self._frame()
        else:
            self.timer.stop()
            self.hide()

    def set_capture_suspended(self, value):
        self._capture_suspended = bool(value)
        self.set_running(self.controller.running)

    def showEvent(self, event):
        if self._capture_suspended:
            self.hide()
            return
        super().showEvent(event)
        try:
            self.api.set_overlay_styles(int(self.winId()))
        except NativeInputError as exc:
            # Do not leave an overlay up unless native transparency succeeded.
            self.controller.error.emit(str(exc))
            QTimer.singleShot(0, self._disable_after_style_failure)

    def _disable_after_style_failure(self):
        self.controller.update_spike(enabled=False)
        self.controller.set_running(False)

    def _frame(self):
        if self._closed or self._capture_suspended or getattr(self.controller, 'marking', False) or not (
                self.controller.running or self.controller.config['spike']['enabled']):
            return
        self.update()
        now = time.perf_counter()
        self._deadline = max(self._deadline + 1 / 60, now)
        self.timer.start(max(1, round((self._deadline - now) * 1000)))

    def _get_cached_clip(self, width: float, height: float, spike_cfg: dict) -> QPainterPath:
        key = (round(width), round(height), spike_cfg['roi_center_x'], spike_cfg['roi_top'],
               spike_cfg['roi_width'], spike_cfg['roi_height'])
        if key != self._cached_clip_key:
            self._cached_clip_key = key
            try:
                roi = QRectF(*detection_rect(round(width), round(height), spike_cfg))
                area = QPainterPath()
                area.addRect(QRectF(0, 0, width, height))
                excluded = QPainterPath()
                excluded.addRect(roi.adjusted(-4, -4, 4, 4))
                self._cached_clip_path = area.subtracted(excluded)
            except ValueError:
                self._cached_clip_path = None
        return self._cached_clip_path

    def show_ability_toast(
        self,
        title: str,
        subtitle: str = "",
        accent_color: str = "#00f5c4",
        duration_ms: int = 1500,
    ) -> None:
        if not self.controller.config.get('appearance', {}).get('show_ability_toast', True):
            return
        self._show_toast(title, subtitle, accent_color, duration_ms)

    def show_minimap_success(self):
        self._show_toast('Đã nhận diện minimap', 'Đã áp dụng và bật vòng căn chỉnh', '#00f5c4', 4000)

    def _show_toast(self, title, subtitle, accent_color, duration_ms):
        self._toast_data = {
            "title": title,
            "subtitle": subtitle,
            "color": accent_color,
            "expire": time.monotonic() + (duration_ms / 1000.0),
        }
        if not self._capture_suspended and not self.isVisible():
            self.show()
        self.update()
        QTimer.singleShot(duration_ms + 50, self._check_toast_expiry)

    def _check_toast_expiry(self) -> None:
        if getattr(self, "_toast_data", None) and time.monotonic() >= self._toast_data["expire"]:
            self._toast_data = None
            if not self.controller.running:
                self.hide()
            self.update()

    def _paint_toast(self, painter: QPainter) -> None:
        data = getattr(self, "_toast_data", None)
        if not data:
            return
        if time.monotonic() >= data["expire"]:
            self._toast_data = None
            return

        accent = QColor(data.get("color", "#00f5c4"))
        center_x = self.controller.config.get("center_x", 240.0)
        center_y = self.controller.config.get("center_y", 232.0)
        radius = self.controller.config.get("circle_radius", 139.0)

        # Draw toast directly above minimap radar
        tw, th = 260.0, 48.0
        tx = max(20.0, center_x - tw / 2)
        ty = max(40.0, center_y - radius - th - 16.0)

        rect = QRectF(tx, ty, tw, th)
        # Background
        painter.setPen(QPen(accent, 1.5))
        painter.setBrush(QBrush(QColor(8, 14, 22, 235)))
        painter.drawRoundedRect(rect, 8.0, 8.0)

        # Bottom accent bar
        painter.setPen(QPen(accent, 2.5))
        painter.drawLine(QPointF(tx + 8, ty + th - 2), QPointF(tx + tw - 8, ty + th - 2))

        # Title
        painter.setPen(QColor("#ffffff"))
        font_title = QFont("Cascadia Code", 11, QFont.Weight.Bold)
        painter.setFont(font_title)
        painter.drawText(
            QRectF(tx + 12, ty + 6, tw - 24, 20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            data["title"].upper(),
        )

        # Subtitle
        if data.get("subtitle"):
            painter.setPen(QColor("#94a3b8"))
            font_sub = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
            painter.setFont(font_sub)
            painter.drawText(
                QRectF(tx + 12, ty + 24, tw - 24, 18),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                data["subtitle"],
            )

    def paintEvent(self, event):
        with self.controller.prediction_frame():
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.scale(1 / self.devicePixelRatioF(), 1 / self.devicePixelRatioF())
            if self.controller.running:
                painter.save()
                if self.controller.config['spike']['enabled']:
                    width, height = self.physical_size
                    clip = self._get_cached_clip(width, height, self.controller.config['spike'])
                    if clip:
                        painter.setClipPath(clip)
                self._paint_trajectory(painter)
                painter.restore()
            if self.controller.config['spike']['enabled']:
                self._paint_spike(painter)
            if getattr(self, '_toast_data', None):
                self._paint_toast(painter)
            painter.end()

    def _paint_reticle(self, painter: QPainter, endpoint: QPointF, style: str = 'cross') -> None:
        appearance=self.controller.config.get('appearance',DEFAULT_APPEARANCE)
        paint_reticle(painter,endpoint,style,reticle_size(appearance,style),self._pen_reticle.color())

    def _paint_trajectory(self, painter):
        controller = self.controller
        config = controller.config
        appearance = config.get('appearance', DEFAULT_APPEARANCE)
        distance = controller.distance
        center = QPointF(config['center_x'], config['center_y'])
        radius = config['circle_radius']
        ring = QRectF(center.x() - radius, center.y() - radius, radius * 2, radius * 2)

        # Calibration radar ring
        if config['calibration_mode']:
            painter.setPen(self._pen_calib_ring)
            painter.setBrush(self._brush_calib_fill)
            painter.drawEllipse(ring)
            painter.setPen(self._pen_calib_dash)
            painter.drawLine(QPointF(center.x() - radius, center.y()), QPointF(center.x() + radius, center.y()))
            painter.drawLine(QPointF(center.x(), center.y() - radius), QPointF(center.x(), center.y() + radius))
            painter.setPen(self._pen_calib_cross)
            painter.drawLine(center + QPointF(-6, 0), center + QPointF(6, 0))
            painter.drawLine(center + QPointF(0, -6), center + QPointF(0, 6))

        # Precision Pinpoint Landing Reticle
        if distance is not None:
            endpoint = QPointF(center.x(), center.y() - distance)
            ex, ey = endpoint.x(), endpoint.y()

            # 1. Subtle guide line from player to target (if enabled)
            if appearance.get('show_guide_line', True):
                painter.setPen(self._pen_guide)
                painter.drawLine(center, endpoint)

            # 2. Player center micro-dot
            painter.setBrush(self._brush_center)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(center, 1.5, 1.5)

            # 2b. Secondary tick on guide line for first ground contact (when plane model is active)
            first_px = getattr(controller, 'first_contact_distance', None)
            if first_px is not None and abs(distance - first_px) >= 1.5:
                fc_pt = QPointF(center.x(), center.y() - first_px)
                painter.setPen(self._pen_first_contact)
                painter.setBrush(self._brush_reticle)
                painter.drawEllipse(fc_pt, 2.0, 2.0)
                painter.drawLine(QPointF(fc_pt.x() - 3.5, fc_pt.y()), QPointF(fc_pt.x() + 3.5, fc_pt.y()))

            # 3. Target reticle based on style
            reticle_style = appearance.get('reticle_style', 'cross')
            self._paint_reticle(painter, endpoint, reticle_style)

            # 4. Compact floating distance tag next to reticle (if enabled)
            if appearance.get('show_distance_tag', True):
                dist_m = getattr(controller, 'distance_meters', None)
                if dist_m is not None:
                    tag_str = f"{dist_m:.1f}m"
                    painter.setFont(self._font_tag)
                    tw = painter.fontMetrics().horizontalAdvance(tag_str) + 8
                    th = 16.0
                    offset=max(7.0,reticle_size(appearance,reticle_style)/2+4)
                    tag_rect = QRectF(ex + offset, ey - th / 2.0, tw, th)
                    painter.setBrush(self._brush_badge)
                    painter.setPen(self._pen_badge_border)
                    painter.drawRoundedRect(tag_rect, 4.0, 4.0)
                    painter.setPen(QColor('#ffffff'))
                    painter.drawText(tag_rect, Qt.AlignmentFlag.AlignCenter, tag_str)

        # Status readout HUD below radar (if enabled)
        if appearance.get('show_status_hud', True):
            painter.setFont(self._font_status)
            bindings = config['hotkeys']
            if getattr(controller, 'pending', None):
                text = f'Đã ghi {controller.pending.pitch:+.1f}°'
            elif not controller.calibrated:
                text = f'Nhìn xuống chân → Bấm {controller.hotkey_hint("calibrate_down")} (Đồng bộ −89.9°)'
            elif distance is not None:
                dist_m = getattr(controller, 'distance_meters', None)
                flight_time = getattr(controller, 'flight_time', None)
                if dist_m is not None:
                    dz = config.get('target_elevation', 0.0)
                    dz_tag = f" [Δz:{dz:+.1f}m]" if abs(dz) > 0.01 else ""
                    t_tag = f" · Bay {flight_time:.1f}s" if flight_time is not None else ""
                    active_ab = config.get('active_ability', 'brimstone_molotov_plane')
                    if active_ab in ('sova_recon_plane', 'sova_shock_plane'):
                        from core.ballistics import resolve_sova_charge_bars
                        bars = resolve_sova_charge_bars(config.get('sova_charge', 0), getattr(controller, 'current_hold_sec', None))
                        b_cnt = int(config.get('sova_bounces', 0))
                        text = f'{controller.pitch:+.1f}° · SOVA {bars}V/{b_cnt}N · {dist_m:.1f}m{t_tag}{dz_tag} ({distance:.0f}px)'
                    else:
                        text = f'{controller.pitch:+.1f}° · {dist_m:.1f}m{t_tag}{dz_tag} ({distance:.0f}px)'
                else:
                    text = f'{controller.pitch:+.1f}°  ·  {distance:.1f}px'
            else:
                text = f'{controller.pitch:+.1f}° · Góc ngoài tầm'

            hud_width = max(160.0, min(380.0, painter.fontMetrics().horizontalAdvance(text) + 24))
            physical_width, physical_height = self.physical_size
            hud_width = min(hud_width, max(1.0, physical_width - 8))
            hud_x = max(4.0, min(center.x() - hud_width / 2, physical_width - hud_width - 4))
            hud_y = max(4.0, min(center.y() + radius + 8, physical_height - 34))
            hud = QRectF(hud_x, hud_y, hud_width, 28)
            painter.setBrush(self._brush_status_bg)
            painter.setPen(self._pen_hud_border)
            painter.drawRoundedRect(hud, 5, 5)
            painter.setPen(QColor('#e2e8f0'))
            elided = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, round(hud.width() - 16))
            painter.drawText(hud.adjusted(8, 0, -8, 0), Qt.AlignmentFlag.AlignVCenter, elided)

    def spike_hud_rect(self):
        width, height = self.physical_size
        config = self.controller.config['spike']
        w, h = min(124., width - 8), min(48., height - 8)
        x = max(4., min(width - w - 4, width * config['hud_x'] - w / 2))
        y = max(4., min(height - h - 4, height * config['hud_y']))
        hud = QRectF(x, y, w, h)
        try:
            roi = QRectF(*detection_rect(round(width), round(height), config)).adjusted(-4, -4, 4, 4)
        except ValueError:
            return hud
        if hud.intersects(roi):
            if roi.bottom() + h + 8 <= height:
                hud.moveTop(roi.bottom() + 4)
            elif roi.top() - h - 4 >= 4:
                hud.moveTop(roi.top() - h - 4)
            elif roi.right() + w + 8 <= width:
                hud.moveLeft(roi.right() + 4)
            elif roi.left() - w - 4 >= 4:
                hud.moveLeft(roi.left() - w - 4)
        return hud

    def _paint_spike(self, painter):
        clock = self.controller.spike
        remaining = clock.remaining()
        if remaining is None:
            return
        color = QColor(COLORS[clock.color()])
        hud = self.spike_hud_rect()
        painter.setFont(self._font_spike)
        text = f'{remaining:04.1f}s'

        # Soft radial glow behind digits (no rectangular frame) for tactical visibility
        from PyQt6.QtGui import QRadialGradient
        glow = QRadialGradient(hud.center(), min(hud.width(), hud.height()) * 0.8)
        glow.setColorAt(0.0, QColor(color.red(), color.green(), color.blue(), 35))
        glow.setColorAt(0.6, QColor(color.red(), color.green(), color.blue(), 10))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(glow))
        painter.drawEllipse(hud.center(), hud.width() * 0.45, hud.height() * 0.45)

        # Crisp shadow offset for high readability on any game background
        painter.setPen(QColor(0, 0, 0, 220))
        painter.drawText(hud.translated(1.5, 1.5), Qt.AlignmentFlag.AlignCenter, text)
        painter.drawText(hud.translated(-0.5, -0.5), Qt.AlignmentFlag.AlignCenter, text)

        # Primary floating colored timer digits
        painter.setPen(color)
        painter.drawText(hud, Qt.AlignmentFlag.AlignCenter, text)

    def closeEvent(self, event):
        self._closed = True
        self.timer.stop()
        super().closeEvent(event)
