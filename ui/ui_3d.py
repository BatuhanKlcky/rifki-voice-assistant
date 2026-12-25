"""
ui/ui_3d.py
-----------
HiDPI uyumlu, QPixmap önbellekli modern Spatial Liquid Glass arayüz bileşenleri.
(VisionOS / Fluent Glass estetiği: derin obsidyen buzlu cam, ince yönlü ışık kenarı,
yumuşak gölgeler, temiz Segoe UI tipografisi ve tüm metinler cam gövde içinde.)
"""

from __future__ import annotations

import math
from typing import Optional

from PyQt5.QtCore import Qt, QPointF, QRectF, QSize, QTimer
from PyQt5.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PyQt5.QtWidgets import QDialog, QFrame, QPushButton, QVBoxLayout, QWidget


def _qcolor(color: str | QColor, alpha: Optional[int] = None) -> QColor:
    c = QColor(color) if not isinstance(color, QColor) else QColor(color)
    if alpha is not None:
        c.setAlpha(max(0, min(255, alpha)))
    return c


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(
        int(a.red() + (b.red() - a.red()) * t),
        int(a.green() + (b.green() - a.green()) * t),
        int(a.blue() + (b.blue() - a.blue()) * t),
        int(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


def _new_hidpi_pixmap(w: int, h: int, dpr: float) -> QPixmap:
    pw = max(1, int(math.ceil(w * dpr)))
    ph = max(1, int(math.ceil(h * dpr)))
    pm = QPixmap(pw, ph)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    return pm


def draw_outlined_text(
    painter: QPainter,
    rect: QRectF,
    text: str,
    font: QFont,
    fg_color: QColor,
    outline_color: Optional[QColor] = None,
    flags: int = Qt.AlignCenter,
    outline_px: float = 1.0,
) -> None:
    """Modern yumuşak gölgeli, havadar ve net cam içi metin çizer."""
    if not text:
        return
    oc = outline_color or QColor(0, 4, 10, 175)
    painter.save()
    painter.setFont(font)
    # Yumuşak aşağı düşen gölge + çok ince okunabilirlik halosu
    painter.setPen(_qcolor(oc, int(oc.alpha() * 0.55)))
    painter.drawText(rect.translated(0.0, 0.8), flags, text)
    painter.setPen(oc)
    painter.drawText(rect.translated(0.0, 1.3), flags, text)
    painter.setPen(fg_color)
    painter.drawText(rect, flags, text)
    painter.restore()


def _draw_glass_surface(
    painter: QPainter,
    rect: QRectF,
    radius: float,
    accent: QColor,
    pressed: bool = False,
    hovered: bool = False,
    primary: bool = False,
    alpha_scale: float = 1.0,
    elevation: float = 2.0,
) -> QRectF:
    """Modern Spatial Liquid Glass yüzeyi:
    derin obsidyen cam, ince yönlü ışık kenarı ve üstte zarif %16 parlama.
    """
    press_off = 1.0 if pressed else 0.0
    face_h = max(8.0, rect.height() - elevation)
    face = QRectF(rect.x(), rect.y() + press_off, rect.width(), face_h)
    r = min(radius, face.height() * 0.5)

    # 1. Çok yumuşak ambient gölge
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(0, 3, 9, int(82 * alpha_scale)))
    painter.drawRoundedRect(face.translated(0.0, elevation + 1.2), r, r)
    painter.setBrush(QColor(0, 3, 9, int(52 * alpha_scale)))
    painter.drawRoundedRect(face.translated(0.0, elevation * 0.6), r, r)

    # 2. Ana derin buzlu cam gövdesi
    body_grad = QLinearGradient(face.left(), face.top(), face.left(), face.bottom())
    if primary:
        top_c = _mix(QColor(18, 64, 88), accent, 0.52 if hovered else 0.36)
        bot_c = _mix(QColor(8, 28, 44), accent, 0.32 if hovered else 0.20)
        top_c.setAlpha(int((225 if hovered else 208) * alpha_scale))
        bot_c.setAlpha(int((215 if hovered else 198) * alpha_scale))
    else:
        top_c = _mix(QColor(14, 24, 38), accent, 0.14 if hovered else 0.05)
        bot_c = _mix(QColor(6, 11, 20), accent, 0.08 if hovered else 0.02)
        top_c.setAlpha(int((204 if hovered else 178) * alpha_scale))
        bot_c.setAlpha(int((212 if hovered else 196) * alpha_scale))
    body_grad.setColorAt(0.0, top_c)
    body_grad.setColorAt(1.0, bot_c)
    painter.setBrush(body_grad)
    painter.drawRoundedRect(face, r, r)

    # 3. Zarif üst cam ışık parlaması (en fazla %16) + hover alt parlama
    painter.save()
    clip = QPainterPath()
    clip.addRoundedRect(face, r, r)
    painter.setClipPath(clip)

    sheen_h = max(8.0, face.height() * 0.36)
    sheen = QLinearGradient(face.left(), face.top(), face.left(), face.top() + sheen_h)
    sheen.setColorAt(0.0, QColor(255, 255, 255, int((44 if hovered else (38 if primary else 28)) * alpha_scale)))
    sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.setBrush(sheen)
    painter.drawRect(QRectF(face.left(), face.top(), face.width(), sheen_h))

    if primary or hovered:
        bot_glow = QLinearGradient(face.left(), face.bottom() - 10.0, face.left(), face.bottom())
        bot_glow.setColorAt(0.0, _qcolor(accent, 0))
        bot_glow.setColorAt(1.0, _qcolor(accent, int((66 if primary else 40) * alpha_scale)))
        painter.setBrush(bot_glow)
        painter.drawRect(QRectF(face.left(), face.bottom() - 10.0, face.width(), 10.0))

    painter.restore()

    # 4. İnce yönlü specular kenar (üst: beyaz ışık, alt: hafif accent)
    rim_grad = QLinearGradient(face.left(), face.top(), face.right() * 0.35, face.bottom())
    if primary:
        rim_top = _qcolor(_mix(QColor(255, 255, 255), accent, 0.35), int(185 * alpha_scale))
        rim_mid = _qcolor(accent, int(92 * alpha_scale))
        rim_bot = _qcolor(accent, int(115 * alpha_scale))
    else:
        rim_top = QColor(255, 255, 255, int((132 if hovered else 92) * alpha_scale))
        rim_mid = QColor(255, 255, 255, int((36 if hovered else 24) * alpha_scale))
        rim_bot = _qcolor(accent, int((82 if hovered else 42) * alpha_scale))
    rim_grad.setColorAt(0.0, rim_top)
    rim_grad.setColorAt(0.45, rim_mid)
    rim_grad.setColorAt(1.0, rim_bot)
    painter.setPen(QPen(rim_grad, 1.15 if (hovered or primary) else 1.0))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(face.adjusted(0.5, 0.5, -0.5, -0.5), r, r)

    return face


def _draw_modern_orb(
    painter: QPainter,
    cx: float,
    cy: float,
    radius: float,
    kind: str,
    accent: QColor,
    hovered: bool = False,
    primary: bool = False,
) -> None:
    """Minimalist 3B sıvı cam ikon madalyonu."""
    # Yumuşak ambient renk ışığı
    halo_r = radius * 1.48
    halo = QRadialGradient(cx, cy, halo_r)
    halo.setColorAt(0.0, _qcolor(accent, 95 if (hovered or primary) else 48))
    halo.setColorAt(1.0, _qcolor(accent, 0))
    painter.setPen(Qt.NoPen)
    painter.setBrush(halo)
    painter.drawEllipse(QRectF(cx - halo_r, cy - halo_r, halo_r * 2, halo_r * 2))

    # İnce cam küre gövdesi
    sph = QRadialGradient(cx - radius * 0.25, cy - radius * 0.35, radius * 1.4)
    if primary:
        sph.setColorAt(0.0, _qcolor(_mix(QColor(255, 255, 255), accent, 0.35), 225))
        sph.setColorAt(0.42, _qcolor(accent, 185))
        sph.setColorAt(1.0, _qcolor(_mix(QColor(6, 20, 32), accent, 0.38), 230))
    else:
        sph.setColorAt(0.0, _qcolor(_mix(QColor(180, 225, 245), accent, 0.42), 115 if hovered else 82))
        sph.setColorAt(0.55, _qcolor(_mix(QColor(12, 26, 42), accent, 0.25), 168))
        sph.setColorAt(1.0, _qcolor(_mix(QColor(6, 12, 22), accent, 0.35), 210))
    painter.setBrush(sph)
    painter.drawEllipse(QRectF(cx - radius, cy - radius, radius * 2, radius * 2))

    # İnce yönlü kenar
    rim = QLinearGradient(cx, cy - radius, cx, cy + radius)
    rim.setColorAt(0.0, QColor(255, 255, 255, 165 if hovered else 118))
    rim.setColorAt(1.0, _qcolor(accent, 130 if (hovered or primary) else 72))
    painter.setPen(QPen(rim, 1.0))
    painter.setBrush(Qt.NoBrush)
    painter.drawEllipse(QRectF(cx - radius + 0.5, cy - radius + 0.5, radius * 2 - 1.0, radius * 2 - 1.0))

    # İkon sembolü
    fg = QColor(4, 14, 24) if primary else QColor(240, 250, 255)
    pen = QPen(fg, max(1.45, radius * 0.125), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    s = radius * 0.50

    if kind == "spotlight":
        poly = QPolygonF([
            QPointF(cx + s * 0.16, cy - s * 0.94),
            QPointF(cx - s * 0.52, cy + s * 0.08),
            QPointF(cx + s * 0.05, cy + s * 0.08),
            QPointF(cx - s * 0.18, cy + s * 0.94),
            QPointF(cx + s * 0.54, cy - s * 0.10),
            QPointF(cx - s * 0.02, cy - s * 0.10),
        ])
        painter.setBrush(fg)
        painter.setPen(Qt.NoPen)
        painter.drawPolygon(poly)
    elif kind == "vision":
        eye = QPainterPath()
        eye.moveTo(cx - s * 0.95, cy)
        eye.quadTo(cx, cy - s * 0.80, cx + s * 0.95, cy)
        eye.quadTo(cx, cy + s * 0.80, cx - s * 0.95, cy)
        painter.drawPath(eye)
        painter.setBrush(fg)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QRectF(cx - s * 0.27, cy - s * 0.27, s * 0.54, s * 0.54))
    elif kind == "game":
        body = QRectF(cx - s * 0.88, cy - s * 0.45, s * 1.76, s * 0.92)
        painter.drawRoundedRect(body, s * 0.36, s * 0.36)
        dx = cx - s * 0.38
        painter.drawLine(QPointF(dx - s * 0.20, cy), QPointF(dx + s * 0.20, cy))
        painter.drawLine(QPointF(dx, cy - s * 0.20), QPointF(dx, cy + s * 0.20))
        painter.setBrush(fg)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QRectF(cx + s * 0.22, cy - s * 0.22, s * 0.20, s * 0.20))
        painter.drawEllipse(QRectF(cx + s * 0.44, cy + s * 0.02, s * 0.20, s * 0.20))
    elif kind == "ram":
        chip = QRectF(cx - s * 0.48, cy - s * 0.48, s * 0.96, s * 0.96)
        painter.drawRoundedRect(chip, s * 0.16, s * 0.16)
        painter.setBrush(fg)
        painter.drawRect(QRectF(cx - s * 0.18, cy - s * 0.18, s * 0.36, s * 0.36))
        painter.setBrush(Qt.NoBrush)
        for off in (-0.26, 0.0, 0.26):
            painter.drawLine(QPointF(cx + s * off, cy - s * 0.52), QPointF(cx + s * off, cy - s * 0.84))
            painter.drawLine(QPointF(cx + s * off, cy + s * 0.52), QPointF(cx + s * off, cy + s * 0.84))
            painter.drawLine(QPointF(cx - s * 0.52, cy + s * off), QPointF(cx - s * 0.84, cy + s * off))
            painter.drawLine(QPointF(cx + s * 0.52, cy + s * off), QPointF(cx + s * 0.84, cy + s * off))
    elif kind == "voice":
        cap = QRectF(cx - s * 0.29, cy - s * 0.80, s * 0.58, s * 0.94)
        painter.setBrush(fg)
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(cap, s * 0.29, s * 0.29)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(pen)
        arc_r = QRectF(cx - s * 0.58, cy - s * 0.40, s * 1.16, s * 0.92)
        painter.drawArc(arc_r, 180 * 16, 180 * 16)
        painter.drawLine(QPointF(cx, cy + s * 0.52), QPointF(cx, cy + s * 0.86))
        painter.drawLine(QPointF(cx - s * 0.34, cy + s * 0.86), QPointF(cx + s * 0.34, cy + s * 0.86))
    elif kind == "minimize":
        painter.drawLine(QPointF(cx - s * 0.54, cy + s * 0.04), QPointF(cx + s * 0.54, cy + s * 0.04))
    elif kind == "close":
        painter.drawLine(QPointF(cx - s * 0.44, cy - s * 0.44), QPointF(cx + s * 0.44, cy + s * 0.44))
        painter.drawLine(QPointF(cx + s * 0.44, cy - s * 0.44), QPointF(cx - s * 0.44, cy + s * 0.44))
    elif kind == "send":
        painter.drawLine(QPointF(cx - s * 0.62, cy), QPointF(cx + s * 0.58, cy))
        painter.drawLine(QPointF(cx + s * 0.12, cy - s * 0.48), QPointF(cx + s * 0.62, cy))
        painter.drawLine(QPointF(cx + s * 0.12, cy + s * 0.48), QPointF(cx + s * 0.62, cy))
    elif kind == "wifi":
        for rf in (0.98, 0.66, 0.36):
            r_arc = s * rf
            ar = QRectF(cx - r_arc, cy + s * 0.52 - r_arc, r_arc * 2.0, r_arc * 2.0)
            painter.drawArc(ar, 45 * 16, 90 * 16)
        painter.setBrush(fg)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QRectF(cx - s * 0.14, cy + s * 0.40, s * 0.28, s * 0.28))
    elif kind == "globe":
        painter.drawEllipse(QRectF(cx - s * 0.78, cy - s * 0.78, s * 1.56, s * 1.56))
        painter.drawEllipse(QRectF(cx - s * 0.38, cy - s * 0.78, s * 0.76, s * 1.56))
        painter.drawLine(QPointF(cx - s * 0.76, cy), QPointF(cx + s * 0.76, cy))
    elif kind == "qr":
        box = s * 0.52
        painter.drawRoundedRect(QRectF(cx - s * 0.76, cy - s * 0.76, box, box), s * 0.10, s * 0.10)
        painter.drawRoundedRect(QRectF(cx + s * 0.24, cy - s * 0.76, box, box), s * 0.10, s * 0.10)
        painter.drawRoundedRect(QRectF(cx - s * 0.76, cy + s * 0.24, box, box), s * 0.10, s * 0.10)
        painter.setBrush(fg)
        painter.setPen(Qt.NoPen)
        dot = s * 0.28
        painter.drawRoundedRect(QRectF(cx + s * 0.24, cy + s * 0.24, dot, dot), s * 0.06, s * 0.06)
        painter.drawRoundedRect(QRectF(cx + s * 0.54, cy + s * 0.54, dot * 0.85, dot * 0.85), s * 0.06, s * 0.06)
    elif kind == "settings":
        for yy, knob_x in ((-0.46, 0.22), (0.0, -0.28), (0.46, 0.16)):
            ly = cy + s * yy
            painter.drawLine(QPointF(cx - s * 0.74, ly), QPointF(cx + s * 0.74, ly))
            painter.setBrush(fg)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QRectF(cx + s * knob_x - s * 0.18, ly - s * 0.18, s * 0.36, s * 0.36))
            painter.setBrush(Qt.NoBrush)
            painter.setPen(pen)
    elif kind == "check":
        painter.drawLine(QPointF(cx - s * 0.62, cy + s * 0.02), QPointF(cx - s * 0.16, cy + s * 0.50))
        painter.drawLine(QPointF(cx - s * 0.16, cy + s * 0.50), QPointF(cx + s * 0.68, cy - s * 0.44))


class Icon3DButton(QPushButton):
    """Modern Spatial Liquid Glass 3B ikonlu düğme (metin gövde içinde)."""

    def __init__(
        self,
        title: str,
        kind: str = "spotlight",
        accent: str = "#3DF0FF",
        subtitle: str = "",
        circular: bool = False,
        primary: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self._title = title
        self._subtitle = subtitle
        self._kind = kind
        self._accent = QColor(accent)
        self._circular = circular
        self._primary = primary
        self._hovered = False
        self._pressed = False
        self._cache: dict[tuple, QPixmap] = {}

        self._font_title = QFont("Segoe UI", 9, QFont.DemiBold)
        self._font_sub = QFont("Segoe UI", 8)

        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFlat(True)
        if circular:
            self.setFixedSize(36, 36)
        else:
            self.setMinimumHeight(48)
        self.setText(title)

    def set_accent(self, color_hex: str) -> None:
        c = QColor(color_hex)
        if c != self._accent:
            self._accent = c
            self._cache.clear()
            self.update()

    def set_label(self, title: str, subtitle: str = "") -> None:
        if title != self._title or subtitle != self._subtitle:
            self._title = title
            self._subtitle = subtitle
            self.setText(title)
            self._cache.clear()
            self.update()

    def set_font_sizes(self, title_pt: int, sub_pt: int = 8) -> None:
        self._font_title = QFont("Segoe UI", title_pt, QFont.DemiBold)
        self._font_sub = QFont("Segoe UI", sub_pt)
        self._cache.clear()
        self.update()

    def sizeHint(self) -> QSize:
        if self._circular:
            return QSize(36, 36)
        tw = QFontMetricsF(self._font_title).horizontalAdvance(self._title)
        if self._subtitle:
            tw = max(tw, QFontMetricsF(self._font_sub).horizontalAdvance(self._subtitle))
        return QSize(max(128, int(tw + 62)), 48)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        self._pressed = True
        self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._pressed = False
        self.update()
        super().mouseReleaseEvent(event)

    def _render_cached(self) -> QPixmap:
        w, h = max(1, self.width()), max(1, self.height())
        dpr = max(1.0, float(self.devicePixelRatioF()))
        enabled = self.isEnabled()
        key = (
            w, h, round(dpr, 2), self._accent.rgba(), self._hovered,
            self._pressed, enabled, self._kind, self._primary,
            self._title, self._subtitle,
        )
        pm = self._cache.get(key)
        if pm is not None:
            return pm
        if len(self._cache) > 12:
            self._cache.clear()

        pm = _new_hidpi_pixmap(w, h, dpr)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)

        accent = self._accent if enabled else QColor(96, 120, 138)
        alpha_scale = 1.0 if enabled else 0.56

        if self._circular:
            r = min(w, h) * 0.42
            dy = 1.0 if self._pressed else 0.0
            _draw_modern_orb(
                p, w / 2.0, h / 2.0 + dy, r, self._kind, accent,
                hovered=self._hovered, primary=self._primary,
            )
        else:
            face = _draw_glass_surface(
                p,
                QRectF(1.0, 1.0, w - 2.0, h - 2.0),
                radius=14.0,
                accent=accent,
                pressed=self._pressed,
                hovered=self._hovered,
                primary=self._primary,
                alpha_scale=alpha_scale,
                elevation=2.0,
            )
            orb_r = min(14.5, face.height() * 0.34)
            orb_cx = face.left() + orb_r + 10.0
            orb_cy = face.center().y()
            _draw_modern_orb(
                p, orb_cx, orb_cy, orb_r, self._kind, accent,
                hovered=self._hovered, primary=self._primary,
            )

            text_left = orb_cx + orb_r + 10.0
            text_rect = QRectF(
                text_left, face.top() + 2.0,
                max(10.0, face.right() - text_left - 12.0),
                face.height() - 4.0,
            )
            fg = QColor(246, 252, 255) if enabled else QColor(156, 178, 194)
            sub_fg = QColor(220, 246, 255, 220) if self._primary else QColor(152, 186, 206, 220)
            if self._subtitle:
                top_r = QRectF(text_rect.x(), text_rect.y() + 1.5, text_rect.width(), text_rect.height() * 0.54)
                bot_r = QRectF(text_rect.x(), text_rect.y() + text_rect.height() * 0.50, text_rect.width(), text_rect.height() * 0.44)
                draw_outlined_text(p, top_r, self._title, self._font_title, fg, flags=Qt.AlignLeft | Qt.AlignVCenter)
                draw_outlined_text(p, bot_r, self._subtitle, self._font_sub, sub_fg, flags=Qt.AlignLeft | Qt.AlignVCenter)
            else:
                draw_outlined_text(p, text_rect, self._title, self._font_title, fg, flags=Qt.AlignLeft | Qt.AlignVCenter)

        p.end()
        self._cache[key] = pm
        return pm

    def paintEvent(self, event):
        if not self.isVisible():
            return
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._render_cached())
        painter.end()


class Badge3DPlaque(QWidget):
    """Modern cam kapsül rozet; opsiyonel ikon veya 3B LED içerir."""

    def __init__(
        self,
        title: str = "",
        subtitle: str = "",
        accent: str = "#3DF0FF",
        title_pt: int = 10,
        sub_pt: int = 8,
        show_led: bool = False,
        icon_pixmap: Optional[QPixmap] = None,
        mono_title: bool = False,
        align: int = Qt.AlignCenter,
        radius: float = 16.0,
        depth: float = 2.0,
        pad_x: int = 16,
        pad_y: int = 6,
        parent=None,
    ):
        super().__init__(parent)
        self._title = title
        self._subtitle = subtitle
        self._accent = QColor(accent)
        self._show_led = show_led
        self._led_color = QColor(accent)
        self._led_bright = True
        self._icon_pixmap = icon_pixmap
        self._align = align
        self._radius = radius
        self._depth = depth
        self._pad_x = pad_x
        self._pad_y = pad_y
        self._bg_cache: Optional[QPixmap] = None
        self._bg_key = None

        fam_t = "Consolas" if mono_title else "Segoe UI"
        self._font_title = QFont(fam_t, title_pt, QFont.Bold if title_pt >= 12 else QFont.DemiBold)
        self._font_sub = QFont("Segoe UI", sub_pt)

        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)

    def set_text(self, title: str, subtitle: Optional[str] = None) -> None:
        new_sub = self._subtitle if subtitle is None else subtitle
        if title != self._title or new_sub != self._subtitle:
            self._title = title
            self._subtitle = new_sub
            self.updateGeometry()
            self.update()

    def set_accent(self, color_hex: str) -> None:
        c = QColor(color_hex)
        if c != self._accent:
            self._accent = c
            self._bg_cache = None
            self.update()

    def set_led(self, color_hex: str, bright: bool = True) -> None:
        c = QColor(color_hex)
        if c != self._led_color or bright != self._led_bright:
            self._led_color = c
            self._led_bright = bright
            if c != self._accent and bright:
                self._accent = c
                self._bg_cache = None
            self.update()

    def sizeHint(self) -> QSize:
        fmt = QFontMetricsF(self._font_title)
        fms = QFontMetricsF(self._font_sub)
        tw = fmt.horizontalAdvance(self._title)
        th = fmt.height()
        if self._subtitle:
            tw = max(tw, fms.horizontalAdvance(self._subtitle))
            th = th + fms.height() + 1.0
        extra = 0
        if self._show_led:
            extra += 20
        if self._icon_pixmap is not None and not self._icon_pixmap.isNull():
            extra += 42
        w = int(math.ceil(tw + self._pad_x * 2 + extra))
        h = int(math.ceil(th + self._pad_y * 2 + self._depth + 6))
        if self._icon_pixmap is not None and not self._icon_pixmap.isNull():
            h = max(h, 48)
        return QSize(max(76, w), max(30, h))

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def _ensure_bg(self) -> QPixmap:
        w, h = max(1, self.width()), max(1, self.height())
        dpr = max(1.0, float(self.devicePixelRatioF()))
        key = (w, h, round(dpr, 2), self._accent.rgba(), self._radius, self._depth)
        if self._bg_cache is not None and self._bg_key == key:
            return self._bg_cache
        pm = _new_hidpi_pixmap(w, h, dpr)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        _draw_glass_surface(
            p,
            QRectF(1.0, 1.0, w - 2.0, h - 2.0),
            radius=min(self._radius, (h - self._depth) * 0.5),
            accent=self._accent,
            elevation=self._depth,
        )
        p.end()
        self._bg_cache = pm
        self._bg_key = key
        return pm

    def paintEvent(self, event):
        if not self.isVisible():
            return
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.drawPixmap(0, 0, self._ensure_bg())

        face = QRectF(3.0, 1.5, max(8.0, w - 6.0), max(8.0, h - self._depth - 3.5))
        left_x = face.left() + self._pad_x * 0.72

        if self._icon_pixmap is not None and not self._icon_pixmap.isNull():
            isz = min(32.0, face.height() - 10.0)
            iy = face.center().y() - isz / 2.0
            p.drawPixmap(QRectF(left_x - 2.0, iy, isz, isz), self._icon_pixmap, QRectF(self._icon_pixmap.rect()))
            left_x += isz + 9.0

        if self._show_led:
            lr = min(4.8, face.height() * 0.22)
            lcx = left_x + lr
            lcy = face.center().y()
            c = self._led_color if self._led_bright else _mix(self._led_color, QColor(12, 22, 32), 0.72)
            glow = QRadialGradient(lcx, lcy, lr * 2.4)
            glow.setColorAt(0.0, _qcolor(c, 150 if self._led_bright else 28))
            glow.setColorAt(1.0, _qcolor(c, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QRectF(lcx - lr * 2.4, lcy - lr * 2.4, lr * 4.8, lr * 4.8))
            sph = QRadialGradient(lcx - lr * 0.3, lcy - lr * 0.3, lr * 1.2)
            sph.setColorAt(0.0, QColor(255, 255, 255) if self._led_bright else _mix(c, QColor(160, 185, 200), 0.2))
            sph.setColorAt(0.55, c)
            sph.setColorAt(1.0, _mix(c, QColor(0, 8, 16), 0.6))
            p.setBrush(sph)
            p.drawEllipse(QRectF(lcx - lr, lcy - lr, lr * 2, lr * 2))
            left_x = lcx + lr + 9.0

        text_rect = QRectF(left_x, face.top(), max(10.0, face.right() - left_x - self._pad_x * 0.72), face.height())
        if self._subtitle:
            r_top = QRectF(text_rect.x(), text_rect.y() + 2.0, text_rect.width(), text_rect.height() * 0.54)
            r_bot = QRectF(text_rect.x(), text_rect.y() + text_rect.height() * 0.52, text_rect.width(), text_rect.height() * 0.42)
            draw_outlined_text(p, r_top, self._title, self._font_title, QColor(246, 252, 255), flags=self._align | Qt.AlignVCenter)
            draw_outlined_text(p, r_bot, self._subtitle, self._font_sub, QColor(148, 186, 208, 225), flags=self._align | Qt.AlignVCenter)
        else:
            draw_outlined_text(p, text_rect, self._title, self._font_title, QColor(240, 250, 255), flags=self._align | Qt.AlignVCenter)
        p.end()


class Panel3D(QFrame):
    """Perçinsiz, temiz başlık çubuklu modern Spatial Liquid Glass panel."""

    def __init__(self, title: str = "", accent: str = "#3DF0FF", parent=None):
        super().__init__(parent)
        self._title = title
        self._accent = QColor(accent)
        self._cache: Optional[QPixmap] = None
        self._cache_key = None
        self._font_title = QFont("Segoe UI", 10, QFont.DemiBold)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent; border: none;")

    def _ensure_bg(self) -> QPixmap:
        w, h = max(1, self.width()), max(1, self.height())
        dpr = max(1.0, float(self.devicePixelRatioF()))
        key = (w, h, round(dpr, 2), self._title, self._accent.rgba())
        if self._cache is not None and self._cache_key == key:
            return self._cache

        pm = _new_hidpi_pixmap(w, h, dpr)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)

        face = _draw_glass_surface(
            p,
            QRectF(1.0, 1.0, w - 2.0, h - 2.0),
            radius=18.0,
            accent=self._accent,
            elevation=3.0,
        )

        # Entegre cam başlık şeridi (yuva içi kutu yok, zarif ayırıcı çizgi)
        if self._title:
            hdr_h = 40.0
            dot_x = face.left() + 18.0
            dot_y = face.top() + hdr_h / 2.0
            glow = QRadialGradient(dot_x, dot_y, 7.0)
            glow.setColorAt(0.0, _qcolor(self._accent, 140))
            glow.setColorAt(1.0, _qcolor(self._accent, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QRectF(dot_x - 7.0, dot_y - 7.0, 14.0, 14.0))
            p.setBrush(self._accent)
            p.drawEllipse(QRectF(dot_x - 3.0, dot_y - 3.0, 6.0, 6.0))

            title_rect = QRectF(dot_x + 12.0, face.top(), face.width() - 48.0, hdr_h)
            draw_outlined_text(
                p, title_rect, self._title, self._font_title,
                QColor(238, 248, 255), flags=Qt.AlignLeft | Qt.AlignVCenter,
            )

            # İnce ayırıcı
            div = QLinearGradient(face.left() + 16.0, 0, face.right() - 16.0, 0)
            div.setColorAt(0.0, QColor(255, 255, 255, 42))
            div.setColorAt(0.65, QColor(255, 255, 255, 20))
            div.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setPen(QPen(div, 1.0))
            p.drawLine(
                QPointF(face.left() + 16.0, face.top() + hdr_h),
                QPointF(face.right() - 16.0, face.top() + hdr_h),
            )

        p.end()
        self._cache = pm
        self._cache_key = key
        return pm

    def paintEvent(self, event):
        if not self.isVisible():
            return
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._ensure_bg())
        painter.end()


class InfoCard3D(QFrame):
    """Tek bir modern 3B cam kart içinde başlık ve hizalı anahtar-değer satırları."""

    def __init__(
        self,
        title: str,
        rows: list[tuple[str, str]],
        accent: str = "#3DF0FF",
        parent=None,
    ):
        super().__init__(parent)
        self._title = title
        self._rows: list[list] = [[k, v, QColor("#E7F4FC")] for k, v in rows]
        self._accent = QColor(accent)
        self._cache: Optional[QPixmap] = None
        self._cache_key = None

        self._font_hdr = QFont("Segoe UI", 8, QFont.DemiBold)
        self._font_key = QFont("Segoe UI", 9)
        self._font_val = QFont("Segoe UI", 9, QFont.DemiBold)

        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent; border: none;")
        self.setFixedHeight(32 + len(self._rows) * 26 + 8)

    def set_row_value(self, key: str, value: str, color_hex: Optional[str] = None) -> None:
        changed = False
        for row in self._rows:
            if row[0] == key:
                new_c = QColor(color_hex) if color_hex else row[2]
                if row[1] != value or row[2] != new_c:
                    row[1] = value
                    row[2] = new_c
                    changed = True
                break
        if changed:
            self._cache = None
            self.update()

    def _ensure_pixmap(self) -> QPixmap:
        w, h = max(1, self.width()), max(1, self.height())
        dpr = max(1.0, float(self.devicePixelRatioF()))
        state_key = tuple((k, v, c.rgba()) for k, v, c in self._rows)
        key = (w, h, round(dpr, 2), self._title, self._accent.rgba(), state_key)
        if self._cache is not None and self._cache_key == key:
            return self._cache

        pm = _new_hidpi_pixmap(w, h, dpr)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)

        # Girintili yarı saydam cam kart
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        p.setPen(QPen(QColor(255, 255, 255, 36), 1.0))
        p.setBrush(QColor(6, 14, 24, 128))
        p.drawRoundedRect(rect, 12.0, 12.0)

        hdr_r = QRectF(14.0, 7.0, w - 28.0, 20.0)
        draw_outlined_text(
            p, hdr_r, self._title.upper(), self._font_hdr,
            QColor(135, 198, 224, 215), flags=Qt.AlignLeft | Qt.AlignVCenter,
        )

        y = 30.0
        for i, (k, v, col) in enumerate(self._rows):
            if i > 0:
                p.setPen(QPen(QColor(255, 255, 255, 16), 1.0))
                p.drawLine(QPointF(14.0, y), QPointF(w - 14.0, y))
            kr = QRectF(14.0, y, (w - 28.0) * 0.52, 26.0)
            vr = QRectF(14.0 + (w - 28.0) * 0.45, y, (w - 28.0) * 0.55, 26.0)
            draw_outlined_text(p, kr, k, self._font_key, QColor(148, 174, 192), flags=Qt.AlignLeft | Qt.AlignVCenter)
            draw_outlined_text(p, vr, v, self._font_val, col, flags=Qt.AlignRight | Qt.AlignVCenter)
            y += 26.0

        p.end()
        self._cache = pm
        self._cache_key = key
        return pm

    def paintEvent(self, event):
        if not self.isVisible():
            return
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._ensure_pixmap())
        painter.end()


class Step3DCard(QFrame):
    """Minimal modern sinyal hattı adımı (cam küre + başlık + durum kapsülü)."""

    def __init__(self, code: str, title: str, parent=None):
        super().__init__(parent)
        self._code = code
        self._title = title
        self._mode = "idle"
        self._accent = QColor("#3DF0FF")
        self._phase_text = "Bekliyor"
        self._cache: Optional[QPixmap] = None
        self._cache_key = None

        self._font_code = QFont("Consolas", 8, QFont.Bold)
        self._font_name = QFont("Segoe UI", 10, QFont.DemiBold)
        self._font_phase = QFont("Segoe UI", 8, QFont.DemiBold)

        self.setFixedHeight(40)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent; border: none;")

    def set_mode(self, mode: str, accent: str = "#3DF0FF") -> None:
        phase = {
            "active": "Aktif",
            "armed": "Hazır",
            "done": "Tamam",
        }.get(mode, "—")
        ac = QColor(accent)
        if mode == "done":
            ac = QColor("#3DFFB0")
        elif mode == "armed":
            ac = QColor("#7FD8FF")
        elif mode == "idle":
            ac = QColor("#5B788E")

        if mode != self._mode or ac != self._accent or phase != self._phase_text:
            self._mode = mode
            self._accent = ac
            self._phase_text = phase
            self._cache = None
            self.update()

    def _ensure_pixmap(self) -> QPixmap:
        w, h = max(1, self.width()), max(1, self.height())
        dpr = max(1.0, float(self.devicePixelRatioF()))
        key = (w, h, round(dpr, 2), self._mode, self._accent.rgba(), self._phase_text)
        if self._cache is not None and self._cache_key == key:
            return self._cache

        pm = _new_hidpi_pixmap(w, h, dpr)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)

        active = self._mode in ("active", "armed", "done")
        face = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        # Temiz cam satır kartı
        bg = _qcolor(_mix(QColor(10, 20, 34), self._accent, 0.14 if self._mode == "active" else 0.04), 170 if active else 108)
        border = _qcolor(self._accent if self._mode == "active" else QColor(255, 255, 255), 110 if self._mode == "active" else 28)
        p.setPen(QPen(border, 1.0))
        p.setBrush(bg)
        p.drawRoundedRect(face, 12.0, 12.0)

        # Sol minimal 3B küre (numara içinde)
        orb_r = 11.5
        ocx = face.left() + orb_r + 10.0
        ocy = face.center().y()
        sph = QRadialGradient(ocx - 3.0, ocy - 3.5, orb_r * 1.4)
        if active:
            sph.setColorAt(0.0, _qcolor(_mix(QColor(255, 255, 255), self._accent, 0.45), 220))
            sph.setColorAt(0.5, _qcolor(self._accent, 130))
            sph.setColorAt(1.0, _qcolor(_mix(QColor(8, 22, 34), self._accent, 0.45), 210))
        else:
            sph.setColorAt(0.0, QColor(90, 118, 138, 95))
            sph.setColorAt(1.0, QColor(14, 24, 38, 165))
        p.setPen(QPen(_qcolor(self._accent, 165 if active else 55), 1.0))
        p.setBrush(sph)
        p.drawEllipse(QRectF(ocx - orb_r, ocy - orb_r, orb_r * 2, orb_r * 2))
        draw_outlined_text(
            p, QRectF(ocx - orb_r, ocy - orb_r, orb_r * 2, orb_r * 2),
            self._code, self._font_code,
            QColor(246, 252, 255) if active else QColor(142, 166, 184),
        )

        # Sağ zarif durum hapı
        pill_w = 64.0
        pill_h = 22.0
        pill_rect = QRectF(face.right() - pill_w - 9.0, face.center().y() - pill_h / 2.0, pill_w, pill_h)
        p.setPen(QPen(_qcolor(self._accent, 135 if active else 38), 1.0))
        p.setBrush(_qcolor(self._accent, 42 if active else 12))
        p.drawRoundedRect(pill_rect, pill_h / 2.0, pill_h / 2.0)
        draw_outlined_text(
            p, pill_rect, self._phase_text, self._font_phase,
            _mix(self._accent, QColor(245, 252, 255), 0.55) if active else QColor(124, 150, 168),
        )

        # Orta başlık
        name_left = ocx + orb_r + 12.0
        name_rect = QRectF(name_left, face.top(), max(20.0, pill_rect.left() - name_left - 8.0), face.height())
        draw_outlined_text(
            p, name_rect, self._title, self._font_name,
            QColor(242, 250, 255) if active else QColor(168, 192, 208),
            flags=Qt.AlignLeft | Qt.AlignVCenter,
        )

        p.end()
        self._cache = pm
        self._cache_key = key
        return pm

    def paintEvent(self, event):
        if not self.isVisible():
            return
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._ensure_pixmap())
        painter.end()


class OrbGauge3D(QWidget):
    """104x104 şık Spatial Liquid Glass küre kadran (% ve etiket küre içinde)."""

    def __init__(self, label: str, color: QColor = None, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self.setFixedSize(104, 104)

        self._label = label
        self._value = 0.0
        self._display_value = 0.0
        self._color = QColor(color) if color is not None else QColor(61, 240, 255)

        self._font_val = QFont("Consolas", 16, QFont.Bold)
        self._font_lbl = QFont("Segoe UI", 8, QFont.DemiBold)

        self._base_cache: Optional[QPixmap] = None
        self._base_key = None

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate_step)

    def set_value(self, value: float) -> None:
        self._value = max(0.0, min(100.0, float(value)))
        if abs(self._value - self._display_value) > 0.2 and not self._timer.isActive():
            self._timer.start(33)

    def _animate_step(self) -> None:
        diff = self._value - self._display_value
        if abs(diff) > 0.2:
            self._display_value += diff * 0.25
            self.update()
        else:
            self._display_value = self._value
            self._timer.stop()
            self.update()

    def _ensure_base(self) -> QPixmap:
        w, h = self.width(), self.height()
        dpr = max(1.0, float(self.devicePixelRatioF()))
        key = (w, h, round(dpr, 2), self._color.rgba(), self._label)
        if self._base_cache is not None and self._base_key == key:
            return self._base_cache

        pm = _new_hidpi_pixmap(w, h, dpr)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)

        cx, cy = w / 2.0, h / 2.0
        r = min(w, h) / 2.0 - 4.0

        # Yumuşak ambient gölge
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 3, 9, 100))
        p.drawEllipse(QRectF(cx - r, cy - r + 2.5, r * 2, r * 2))

        # Şeffaf derin cam küre gövdesi (kaba metal halka yok)
        core = QRadialGradient(cx - r * 0.25, cy - r * 0.34, r * 1.4)
        core.setColorAt(0.0, QColor(28, 48, 70, 178))
        core.setColorAt(0.55, QColor(8, 16, 28, 188))
        core.setColorAt(1.0, QColor(5, 11, 20, 214))
        p.setBrush(core)
        p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))

        # İnce yönlü cam kenar
        rim = QLinearGradient(cx, cy - r, cx, cy + r)
        rim.setColorAt(0.0, QColor(255, 255, 255, 128))
        rim.setColorAt(0.5, QColor(255, 255, 255, 26))
        rim.setColorAt(1.0, _qcolor(self._color, 92))
        p.setPen(QPen(rim, 1.1))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QRectF(cx - r + 0.5, cy - r + 0.5, r * 2 - 1.0, r * 2 - 1.0))

        # İnce arka yay izi
        arc_r = r - 9.0
        arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2, arc_r * 2)
        p.setPen(QPen(QColor(255, 255, 255, 28), 5.0, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(arc_rect, 215 * 16, -250 * 16)

        # Zarif üst ışık parlaması
        gl = QRadialGradient(cx - r * 0.18, cy - r * 0.52, r * 0.65)
        gl.setColorAt(0.0, QColor(255, 255, 255, 62))
        gl.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(gl)
        p.drawEllipse(QRectF(cx - r * 0.62, cy - r * 0.86, r * 1.24, r * 0.54))

        # Etiket (kürenin içinde)
        lbl_rect = QRectF(cx - 28.0, cy + 12.0, 56.0, 16.0)
        draw_outlined_text(p, lbl_rect, self._label, self._font_lbl, QColor(156, 188, 208, 230))

        p.end()
        self._base_cache = pm
        self._base_key = key
        return pm

    def paintEvent(self, event):
        if not self.isVisible():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.drawPixmap(0, 0, self._ensure_base())

        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        arc_r = min(w, h) / 2.0 - 13.0
        arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2, arc_r * 2)

        start = 215 * 16
        span = int(-250 * 16 * (self._display_value / 100.0))
        if span != 0:
            p.setPen(QPen(_qcolor(self._color, 58), 9.5, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(arc_rect, start, span)
            p.setPen(QPen(self._color, 4.6, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(arc_rect, start, span)

        val_rect = QRectF(cx - 34.0, cy - 20.0, 68.0, 32.0)
        draw_outlined_text(p, val_rect, f"{int(self._display_value)}%", self._font_val, QColor(246, 252, 255))
        p.end()


class GlassDialogBase(QDialog):
    """Çerçevesiz, sürüklenebilir, sağ üst kapatma küreli modern Spatial Liquid Glass diyalog."""

    def __init__(self, title: str, accent: str = "#3DF0FF", parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"RIFKI — {title}")
        self.setWindowFlags(
            Qt.Dialog | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._drag_offset = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)

        self.shell = Panel3D(title, accent=accent, parent=self)
        outer.addWidget(self.shell)

        self.content_layout = QVBoxLayout(self.shell)
        self.content_layout.setContentsMargins(20, 52, 20, 20)
        self.content_layout.setSpacing(12)

        self.btn_shell_close = Icon3DButton("", kind="close", accent="#FF6B6B", circular=True, parent=self.shell)
        self.btn_shell_close.setFixedSize(28, 28)
        self.btn_shell_close.setToolTip("Kapat (Esc)")
        self.btn_shell_close.clicked.connect(self.close)

    def _position_close_btn(self):
        if hasattr(self, "btn_shell_close") and hasattr(self, "shell"):
            self.btn_shell_close.move(max(8, self.shell.width() - 40), 7)
            self.btn_shell_close.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._position_close_btn()

    def showEvent(self, event):
        super().showEvent(event)
        self._position_close_btn()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and event.pos().y() <= 56:
            self._drag_offset = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and (event.buttons() & Qt.LeftButton):
            self.move(event.globalPos() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)
