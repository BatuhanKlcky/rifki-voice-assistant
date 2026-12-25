"""
ui/ui_3d.py
-----------
HiDPI uyumlu, QPixmap önbellekli 3B arayüz bileşenleri.
Tüm yazılar kendi 3B çerçevesinin, küresinin veya düğmesinin içinde,
yüksek kontrastlı konturla (outlined text) çizilir.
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
from PyQt5.QtWidgets import QFrame, QPushButton, QWidget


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
    """3B yüzeyler içinde yüksek kontrastlı konturlu metin çizer."""
    if not text:
        return
    oc = outline_color or QColor(2, 8, 16, 235)
    if outline_px == 1.0 and 0 < font.pointSize() <= 8:
        outline_px = 0.75
    painter.save()
    painter.setFont(font)
    painter.setPen(oc)
    for dx, dy in (
        (-outline_px, 0.0),
        (outline_px, 0.0),
        (0.0, -outline_px),
        (0.0, outline_px),
        (-outline_px * 0.7, outline_px * 0.7),
        (outline_px * 0.7, outline_px * 0.7),
    ):
        painter.drawText(rect.translated(dx, dy), flags, text)
    painter.setPen(fg_color)
    painter.drawText(rect, flags, text)
    painter.restore()


def _draw_3d_capsule(
    painter: QPainter,
    rect: QRectF,
    radius: float,
    accent: QColor,
    depth: float = 4.0,
    pressed: bool = False,
    hovered: bool = False,
    alpha_scale: float = 1.0,
) -> QRectF:
    """Buzlu sıvı cam (frosted liquid glass) 3B kapsül + yansıma + alt kalınlık.
    Dönüş: içeriğin (yazı/ikon) güvenle oturacağı üst yüzey dikdörtgeni.
    """
    press_off = depth * 0.55 if pressed else 0.0
    face_h = max(6.0, rect.height() - depth)
    face = QRectF(rect.x(), rect.y() + press_off, rect.width(), face_h)

    # 1. Yumuşak ortam gölgesi
    shadow = QRectF(rect.x() + 1.0, rect.y() + depth + 1.5, rect.width() - 2.0, face_h)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(0, 4, 10, int(115 * alpha_scale)))
    painter.drawRoundedRect(shadow, radius, radius)

    # 2. Yarı saydam 3B cam alt ekstrüzyon dudağı (caustic alt kenar)
    base_top = rect.y() + press_off + 1.0
    base_rect = QRectF(rect.x(), base_top, rect.width(), max(6.0, rect.bottom() - base_top - 0.5))
    lip_grad = QLinearGradient(base_rect.left(), base_rect.top(), base_rect.left(), base_rect.bottom())
    lip_dark = _mix(QColor(6, 26, 44), accent, 0.34 if hovered else 0.22)
    lip_bottom = _mix(QColor(3, 14, 26), accent, 0.22 if hovered else 0.14)
    lip_dark.setAlpha(int(175 * alpha_scale))
    lip_bottom.setAlpha(int(195 * alpha_scale))
    lip_grad.setColorAt(0.0, lip_dark)
    lip_grad.setColorAt(1.0, lip_bottom)
    painter.setBrush(lip_grad)
    painter.drawRoundedRect(base_rect, radius, radius)

    # 3. Kırınımlı buzlu-beyaz/cyan dış cam çerçeve
    outer_grad = QLinearGradient(face.left(), face.top(), face.left(), face.bottom())
    rim_top = _mix(QColor(215, 248, 255), accent, 0.28 if hovered else 0.16)
    rim_mid = _mix(QColor(72, 148, 182), accent, 0.34 if hovered else 0.20)
    rim_bot = _mix(QColor(28, 92, 128), accent, 0.48 if hovered else 0.30)
    rim_top.setAlpha(int((225 if hovered else 198) * alpha_scale))
    rim_mid.setAlpha(int(128 * alpha_scale))
    rim_bot.setAlpha(int(175 * alpha_scale))
    outer_grad.setColorAt(0.0, rim_top)
    outer_grad.setColorAt(0.42, rim_mid)
    outer_grad.setColorAt(1.0, rim_bot)
    painter.setBrush(outer_grad)
    painter.drawRoundedRect(face, radius, radius)

    # 4. Yarı saydam buzlu sıvı cam gövdesi (arkadaki ASCII akışı yumuşak görünür)
    inner = face.adjusted(1.6, 1.6, -1.6, -1.6)
    inner_r = max(2.0, radius - 1.6)
    body_grad = QLinearGradient(inner.left(), inner.top(), inner.left(), inner.bottom())
    top_col = _mix(QColor(46, 112, 148), accent, 0.30 if hovered else 0.18)
    mid_col = _mix(QColor(10, 32, 52), accent, 0.16 if hovered else 0.08)
    bot_col = _mix(QColor(5, 18, 32), accent, 0.24 if hovered else 0.14)
    top_col.setAlpha(int((178 if hovered else 146) * alpha_scale))
    mid_col.setAlpha(int((148 if hovered else 118) * alpha_scale))
    bot_col.setAlpha(int((182 if hovered else 152) * alpha_scale))
    body_grad.setColorAt(0.0, top_col)
    body_grad.setColorAt(0.50, mid_col)
    body_grad.setColorAt(1.0, bot_col)
    painter.setBrush(body_grad)
    painter.drawRoundedRect(inner, inner_r, inner_r)

    # 5. Cam kubbe yansıması + çapraz kristal parlama bandı
    painter.save()
    clip = QPainterPath()
    clip.addRoundedRect(inner, inner_r, inner_r)
    painter.setClipPath(clip)

    gloss_h = inner.height() * 0.50
    gloss = QLinearGradient(inner.left(), inner.top(), inner.left(), inner.top() + gloss_h)
    gloss.setColorAt(0.0, QColor(240, 253, 255, int((136 if hovered else 112) * alpha_scale)))
    gloss.setColorAt(0.45, QColor(185, 240, 255, int((48 if hovered else 36) * alpha_scale)))
    gloss.setColorAt(1.0, QColor(145, 225, 255, 0))
    painter.setBrush(gloss)
    painter.drawRoundedRect(
        QRectF(inner.x() + 0.8, inner.y() + 0.4, inner.width() - 1.6, gloss_h),
        inner_r * 0.85,
        inner_r * 0.85,
    )

    # Çapraz sıvı cam ışık bandı (crystal glare)
    sheen = QLinearGradient(
        inner.left(),
        inner.top(),
        inner.left() + inner.width() * 0.65,
        inner.bottom(),
    )
    sheen.setColorAt(0.0, QColor(235, 252, 255, 0))
    sheen.setColorAt(0.32, QColor(235, 252, 255, int((34 if hovered else 24) * alpha_scale)))
    sheen.setColorAt(0.46, QColor(235, 252, 255, 0))
    sheen.setColorAt(1.0, QColor(235, 252, 255, 0))
    painter.setBrush(sheen)
    painter.drawRect(inner)

    # Alt iç neon caustic yansıma şeridi
    bot_glow = QLinearGradient(inner.left(), inner.bottom() - 9.0, inner.left(), inner.bottom())
    bot_glow.setColorAt(0.0, _qcolor(accent, 0))
    bot_glow.setColorAt(1.0, _qcolor(accent, int((112 if hovered else 68) * alpha_scale)))
    painter.setBrush(bot_glow)
    painter.drawRect(QRectF(inner.x(), inner.bottom() - 9.0, inner.width(), 9.0))
    painter.restore()

    # 6. İnce kırınımlı buzlu-cyan kenar
    rim_pen = QPen(_mix(QColor(210, 246, 255), accent, 0.55 if hovered else 0.35))
    rim_pen.setColor(_qcolor(rim_pen.color(), int((230 if hovered else 155) * alpha_scale)))
    rim_pen.setWidthF(1.25 if hovered else 1.0)
    painter.setPen(rim_pen)
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(inner.adjusted(0.5, 0.5, -0.5, -0.5), inner_r, inner_r)

    return inner


def _draw_3d_emblem_orb(
    painter: QPainter,
    cx: float,
    cy: float,
    radius: float,
    kind: str,
    accent: QColor,
    hovered: bool = False,
) -> None:
    """3B küresel madalyon ve içine oyulmuş vektör ikon çizer."""
    # Dış neon/caustic halo
    halo_r = radius * 1.38
    halo = QRadialGradient(cx, cy, halo_r)
    halo.setColorAt(0.0, _qcolor(accent, 130 if hovered else 88))
    halo.setColorAt(1.0, _qcolor(accent, 0))
    painter.setPen(Qt.NoPen)
    painter.setBrush(halo)
    painter.drawEllipse(QRectF(cx - halo_r, cy - halo_r, halo_r * 2, halo_r * 2))

    # Kırınımlı cam çerçeve halkası
    bezel = QLinearGradient(cx, cy - radius, cx, cy + radius)
    bezel.setColorAt(0.0, _qcolor(_mix(QColor(225, 250, 255), accent, 0.30), 235))
    bezel.setColorAt(0.45, _qcolor(_mix(QColor(36, 86, 114), accent, 0.32), 185))
    bezel.setColorAt(1.0, _qcolor(_mix(QColor(12, 34, 52), accent, 0.45), 220))
    painter.setBrush(bezel)
    painter.drawEllipse(QRectF(cx - radius, cy - radius, radius * 2, radius * 2))

    # İç derin sıvı cam küre
    ir = radius * 0.84
    sphere = QRadialGradient(cx - ir * 0.28, cy - ir * 0.34, ir * 1.38)
    sphere.setColorAt(0.0, _qcolor(_mix(QColor(220, 252, 255), accent, 0.38), 225))
    sphere.setColorAt(0.32, _qcolor(_mix(QColor(18, 72, 98), accent, 0.48), 192))
    sphere.setColorAt(0.78, QColor(4, 18, 34, 210))
    sphere.setColorAt(1.0, _qcolor(_mix(QColor(6, 22, 38), accent, 0.62), 230))
    painter.setBrush(sphere)
    painter.drawEllipse(QRectF(cx - ir, cy - ir, ir * 2, ir * 2))

    # İç ikon sembolü (gölge + parlak üst katman)
    def _paint_symbol(offset_y: float, color: QColor, width: float):
        pen = QPen(color)
        pen.setWidthF(width)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        s = ir * 0.62
        oy = cy + offset_y
        if kind == "spotlight":
            poly = QPolygonF([
                QPointF(cx + s * 0.16, oy - s * 0.92),
                QPointF(cx - s * 0.52, oy + s * 0.08),
                QPointF(cx + s * 0.04, oy + s * 0.08),
                QPointF(cx - s * 0.18, oy + s * 0.92),
                QPointF(cx + s * 0.54, oy - s * 0.10),
                QPointF(cx - s * 0.02, oy - s * 0.10),
            ])
            painter.setBrush(color)
            painter.setPen(Qt.NoPen)
            painter.drawPolygon(poly)
        elif kind == "vision":
            eye = QPainterPath()
            eye.moveTo(cx - s * 0.92, oy)
            eye.quadTo(cx, oy - s * 0.82, cx + s * 0.92, oy)
            eye.quadTo(cx, oy + s * 0.82, cx - s * 0.92, oy)
            painter.drawPath(eye)
            painter.setBrush(color)
            painter.drawEllipse(QRectF(cx - s * 0.28, oy - s * 0.28, s * 0.56, s * 0.56))
        elif kind == "game":
            # 3B oyun kontrolcüsü gövdesi
            body = QRectF(cx - s * 0.85, oy - s * 0.44, s * 1.70, s * 0.90)
            painter.drawRoundedRect(body, s * 0.36, s * 0.36)
            # D-pad (sol)
            dx = cx - s * 0.38
            painter.drawLine(QPointF(dx - s * 0.20, oy), QPointF(dx + s * 0.20, oy))
            painter.drawLine(QPointF(dx, oy - s * 0.20), QPointF(dx, oy + s * 0.20))
            # A/B tuşları (sağ)
            painter.setBrush(color)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QRectF(cx + s * 0.22, oy - s * 0.22, s * 0.20, s * 0.20))
            painter.drawEllipse(QRectF(cx + s * 0.42, oy + s * 0.02, s * 0.20, s * 0.20))
        elif kind == "ram":
            chip = QRectF(cx - s * 0.50, oy - s * 0.50, s * 1.0, s * 1.0)
            painter.drawRoundedRect(chip, s * 0.14, s * 0.14)
            painter.setBrush(color)
            painter.drawRect(QRectF(cx - s * 0.22, oy - s * 0.22, s * 0.44, s * 0.44))
            for off in (-0.28, 0.0, 0.28):
                painter.drawLine(QPointF(cx + s * off, oy - s * 0.52), QPointF(cx + s * off, oy - s * 0.82))
                painter.drawLine(QPointF(cx + s * off, oy + s * 0.52), QPointF(cx + s * off, oy + s * 0.82))
                painter.drawLine(QPointF(cx - s * 0.52, oy + s * off), QPointF(cx - s * 0.82, oy + s * off))
                painter.drawLine(QPointF(cx + s * 0.52, oy + s * off), QPointF(cx + s * 0.82, oy + s * off))
        elif kind == "voice":
            # 3B mikrofon kapsülü
            cap = QRectF(cx - s * 0.30, oy - s * 0.78, s * 0.60, s * 0.94)
            painter.setBrush(color)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(cap, s * 0.30, s * 0.30)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(pen)
            arc_r = QRectF(cx - s * 0.58, oy - s * 0.42, s * 1.16, s * 0.96)
            painter.drawArc(arc_r, 180 * 16, 180 * 16)
            painter.drawLine(QPointF(cx, oy + s * 0.54), QPointF(cx, oy + s * 0.86))
            painter.drawLine(QPointF(cx - s * 0.34, oy + s * 0.86), QPointF(cx + s * 0.34, oy + s * 0.86))
        elif kind == "minimize":
            painter.drawLine(QPointF(cx - s * 0.55, oy + s * 0.08), QPointF(cx + s * 0.55, oy + s * 0.08))
        elif kind == "close":
            painter.drawLine(QPointF(cx - s * 0.46, oy - s * 0.46), QPointF(cx + s * 0.46, oy + s * 0.46))
            painter.drawLine(QPointF(cx + s * 0.46, oy - s * 0.46), QPointF(cx - s * 0.46, oy + s * 0.46))

    _paint_symbol(1.1, QColor(0, 4, 10, 200), max(1.6, radius * 0.16))
    _paint_symbol(0.0, QColor(242, 253, 255), max(1.5, radius * 0.14))

    # Üst kristal cam kubbe yansıması
    gl = QRadialGradient(cx - ir * 0.28, cy - ir * 0.48, ir * 0.78)
    gl.setColorAt(0.0, QColor(255, 255, 255, 165))
    gl.setColorAt(0.55, QColor(200, 245, 255, 52))
    gl.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.setPen(Qt.NoPen)
    painter.setBrush(gl)
    painter.drawEllipse(QRectF(cx - ir * 0.72, cy - ir * 0.86, ir * 1.24, ir * 0.72))

    # Alt caustic cam parlaması
    cg = QRadialGradient(cx + ir * 0.16, cy + ir * 0.62, ir * 0.55)
    cg.setColorAt(0.0, _qcolor(accent, 95))
    cg.setColorAt(1.0, _qcolor(accent, 0))
    painter.setBrush(cg)
    painter.drawEllipse(QRectF(cx - ir * 0.48, cy + ir * 0.28, ir * 0.96, ir * 0.56))


class Icon3DButton(QPushButton):
    """3B ikonlu ve yazısı 3B gövdenin içine gömülü, Pixmap önbellekli düğme."""

    def __init__(
        self,
        title: str,
        kind: str = "spotlight",
        accent: str = "#3DF0FF",
        subtitle: str = "",
        circular: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self._title = title
        self._subtitle = subtitle
        self._kind = kind
        self._accent = QColor(accent)
        self._circular = circular
        self._hovered = False
        self._pressed = False
        self._cache: dict[tuple, QPixmap] = {}

        self._font_title = QFont("Consolas", 9)
        self._font_title.setBold(True)
        self._font_sub = QFont("Consolas", 7)
        self._font_sub.setBold(True)

        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFlat(True)
        if circular:
            self.setFixedSize(36, 36)
        else:
            self.setMinimumHeight(44)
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

    def set_font_sizes(self, title_pt: int, sub_pt: int = 7) -> None:
        self._font_title = QFont("Consolas", title_pt)
        self._font_title.setBold(True)
        self._font_sub = QFont("Consolas", sub_pt)
        self._font_sub.setBold(True)
        self._cache.clear()
        self.update()

    def sizeHint(self) -> QSize:
        if self._circular:
            return QSize(36, 36)
        fm = QFontMetricsF(self._font_title)
        tw = fm.horizontalAdvance(self._title)
        if self._subtitle:
            sw = QFontMetricsF(self._font_sub).horizontalAdvance(self._subtitle)
            tw = max(tw, sw)
        return QSize(max(118, int(tw + 56)), 46)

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
        key = (w, h, round(dpr, 2), self._accent.rgba(), self._hovered, self._pressed, enabled, self._kind, self._title, self._subtitle)
        pm = self._cache.get(key)
        if pm is not None:
            return pm

        if len(self._cache) > 12:
            self._cache.clear()

        pm = _new_hidpi_pixmap(w, h, dpr)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)

        accent = self._accent if enabled else QColor(90, 120, 138)
        alpha_scale = 1.0 if enabled else 0.58

        if self._circular:
            r = min(w, h) * 0.41
            dy = 1.6 if self._pressed else 0.0
            _draw_3d_emblem_orb(p, w / 2.0, h / 2.0 + dy, r, self._kind, accent, hovered=self._hovered)
        else:
            depth = 4.0
            face = _draw_3d_capsule(
                p,
                QRectF(1.0, 1.0, w - 2.0, h - 2.0),
                radius=min(12.0, (h - depth) * 0.34),
                accent=accent,
                depth=depth,
                pressed=self._pressed,
                hovered=self._hovered,
                alpha_scale=alpha_scale,
            )
            orb_r = min(14.0, face.height() * 0.35)
            orb_cx = face.left() + orb_r + 8.0
            orb_cy = face.center().y()
            _draw_3d_emblem_orb(p, orb_cx, orb_cy, orb_r, self._kind, accent, hovered=self._hovered)

            text_left = orb_cx + orb_r + 8.0
            text_rect = QRectF(text_left, face.top() + 1.0, max(10.0, face.right() - text_left - 8.0), face.height() - 2.0)
            fg = QColor(242, 253, 255) if enabled else QColor(150, 178, 194)
            if self._subtitle:
                top_r = QRectF(text_rect.x(), text_rect.y() + 2.0, text_rect.width(), text_rect.height() * 0.56)
                bot_r = QRectF(text_rect.x(), text_rect.y() + text_rect.height() * 0.54, text_rect.width(), text_rect.height() * 0.42)
                draw_outlined_text(p, top_r, self._title, self._font_title, fg, flags=Qt.AlignLeft | Qt.AlignVCenter)
                draw_outlined_text(p, bot_r, self._subtitle, self._font_sub, _mix(accent, QColor(235, 250, 255), 0.35), flags=Qt.AlignLeft | Qt.AlignVCenter)
            else:
                draw_outlined_text(p, text_rect, self._title, self._font_title, fg, flags=Qt.AlignCenter)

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
    """Yazısı 3B cam/metal kapsülün içinde gömülü, isteğe bağlı 3B LED'li rozet."""

    def __init__(
        self,
        title: str = "",
        subtitle: str = "",
        accent: str = "#3DF0FF",
        title_pt: int = 10,
        sub_pt: int = 8,
        show_led: bool = False,
        align: int = Qt.AlignCenter,
        radius: float = 10.0,
        depth: float = 3.0,
        pad_x: int = 14,
        pad_y: int = 5,
        parent=None,
    ):
        super().__init__(parent)
        self._title = title
        self._subtitle = subtitle
        self._accent = QColor(accent)
        self._show_led = show_led
        self._led_color = QColor(accent)
        self._led_bright = True
        self._align = align
        self._radius = radius
        self._depth = depth
        self._pad_x = pad_x
        self._pad_y = pad_y
        self._bg_cache: Optional[QPixmap] = None
        self._bg_key = None

        self._font_title = QFont("Consolas", title_pt)
        self._font_title.setBold(True)
        self._font_sub = QFont("Consolas", sub_pt)
        self._font_sub.setBold(True)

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
        extra_led = 20 if self._show_led else 0
        w = int(math.ceil(tw + self._pad_x * 2 + extra_led))
        h = int(math.ceil(th + self._pad_y * 2 + self._depth + 8))
        return QSize(max(64, w), max(28, h))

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
        _draw_3d_capsule(
            p,
            QRectF(1.0, 1.0, w - 2.0, h - 2.0),
            radius=min(self._radius, (h - self._depth) * 0.48),
            accent=self._accent,
            depth=self._depth,
            alpha_scale=0.96,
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
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.drawPixmap(0, 0, self._ensure_bg())

        face = QRectF(3.0, 2.0, max(8.0, w - 6.0), max(8.0, h - self._depth - 3.5))
        left_x = face.left() + self._pad_x * 0.65
        if self._show_led:
            lr = min(5.5, face.height() * 0.24)
            lcx = left_x + lr + 2.0
            lcy = face.center().y()
            c = self._led_color if self._led_bright else _mix(self._led_color, QColor(8, 22, 32), 0.72)
            glow = QRadialGradient(lcx, lcy, lr * 2.2)
            glow.setColorAt(0.0, _qcolor(c, 150 if self._led_bright else 40))
            glow.setColorAt(1.0, _qcolor(c, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QRectF(lcx - lr * 2.2, lcy - lr * 2.2, lr * 4.4, lr * 4.4))
            sph = QRadialGradient(lcx - lr * 0.3, lcy - lr * 0.3, lr * 1.2)
            sph.setColorAt(0.0, QColor(255, 255, 255) if self._led_bright else _mix(c, QColor(180, 210, 220), 0.2))
            sph.setColorAt(0.5, c)
            sph.setColorAt(1.0, _mix(c, QColor(0, 8, 16), 0.6))
            p.setBrush(sph)
            p.drawEllipse(QRectF(lcx - lr, lcy - lr, lr * 2, lr * 2))
            left_x = lcx + lr + 8.0

        text_rect = QRectF(left_x, face.top(), max(10.0, face.right() - left_x - self._pad_x * 0.65), face.height())
        if self._subtitle:
            r_top = QRectF(text_rect.x(), text_rect.y() + 1.0, text_rect.width(), text_rect.height() * 0.56)
            r_bot = QRectF(text_rect.x(), text_rect.y() + text_rect.height() * 0.53, text_rect.width(), text_rect.height() * 0.44)
            draw_outlined_text(p, r_top, self._title, self._font_title, QColor(242, 253, 255), flags=self._align | Qt.AlignVCenter)
            draw_outlined_text(p, r_bot, self._subtitle, self._font_sub, _mix(self._accent, QColor(210, 240, 255), 0.45), flags=self._align | Qt.AlignVCenter)
        else:
            draw_outlined_text(p, text_rect, self._title, self._font_title, QColor(238, 252, 255), flags=self._align | Qt.AlignVCenter)
        p.end()


class Panel3D(QFrame):
    """Önbellekli 3B titanyum/cam kokpit paneli; başlık 3B kabartma plakaya gömülüdür."""

    def __init__(self, title: str = "", accent: str = "#3DF0FF", parent=None):
        super().__init__(parent)
        self._title = title
        self._accent = QColor(accent)
        self._cache: Optional[QPixmap] = None
        self._cache_key = None
        self._font_title = QFont("Consolas", 9)
        self._font_title.setBold(True)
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

        outer = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
        radius = 14.0
        depth = 5.0

        # Alt derinlik gölgesi
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 4, 10, 120))
        p.drawRoundedRect(QRectF(outer.x() + 1.5, outer.y() + depth, outer.width() - 2.0, outer.height() - depth), radius, radius)

        face = QRectF(outer.x(), outer.y(), outer.width(), outer.height() - depth)
        # Kırınımlı buzlu cam dış çerçeve
        frame_grad = QLinearGradient(face.left(), face.top(), face.left(), face.bottom())
        frame_grad.setColorAt(0.0, _qcolor(_mix(QColor(200, 244, 255), self._accent, 0.28), 185))
        frame_grad.setColorAt(0.28, QColor(34, 86, 118, 120))
        frame_grad.setColorAt(0.78, QColor(12, 38, 58, 128))
        frame_grad.setColorAt(1.0, _qcolor(_mix(QColor(46, 118, 152), self._accent, 0.35), 165))
        p.setBrush(frame_grad)
        p.drawRoundedRect(face, radius, radius)

        # Yarı saydam buzlu sıvı cam gövdesi (arkadaki ASCII matrisi yumuşak süzülür)
        inner = face.adjusted(2.2, 2.2, -2.2, -2.2)
        body_grad = QLinearGradient(inner.left(), inner.top(), inner.left(), inner.bottom())
        body_grad.setColorAt(0.0, QColor(18, 52, 78, 138))
        body_grad.setColorAt(0.22, QColor(8, 28, 46, 134))
        body_grad.setColorAt(0.78, QColor(4, 16, 30, 146))
        body_grad.setColorAt(1.0, QColor(3, 14, 26, 156))
        p.setBrush(body_grad)
        p.drawRoundedRect(inner, radius - 2.2, radius - 2.2)

        # Çapraz sıvı cam ışık yansıması ve üst specular parlama
        p.save()
        clip = QPainterPath()
        clip.addRoundedRect(inner, radius - 2.2, radius - 2.2)
        p.setClipPath(clip)

        top_shine = QLinearGradient(inner.left(), inner.top(), inner.left(), inner.top() + 54.0)
        top_shine.setColorAt(0.0, QColor(225, 250, 255, 58))
        top_shine.setColorAt(0.45, QColor(160, 235, 255, 18))
        top_shine.setColorAt(1.0, QColor(150, 235, 255, 0))
        p.setBrush(top_shine)
        p.drawRect(QRectF(inner.x(), inner.y(), inner.width(), 54.0))

        diag_glare = QLinearGradient(inner.left(), inner.top(), inner.right(), inner.bottom())
        diag_glare.setColorAt(0.0, QColor(230, 252, 255, 0))
        diag_glare.setColorAt(0.24, QColor(230, 252, 255, 24))
        diag_glare.setColorAt(0.38, QColor(230, 252, 255, 0))
        diag_glare.setColorAt(0.72, QColor(120, 232, 255, 0))
        diag_glare.setColorAt(0.84, QColor(120, 232, 255, 18))
        diag_glare.setColorAt(1.0, QColor(120, 232, 255, 0))
        p.setBrush(diag_glare)
        p.drawRect(inner)
        p.restore()

        # İnce icy-cyan cam kenarı
        p.setPen(QPen(QColor(185, 242, 255, 145), 1.1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(inner.adjusted(0.5, 0.5, -0.5, -0.5), radius - 2.2, radius - 2.2)

        # 4 köşe metalik perçin
        for rx, ry in (
            (inner.left() + 11, inner.top() + 11),
            (inner.right() - 11, inner.top() + 11),
            (inner.left() + 11, inner.bottom() - 11),
            (inner.right() - 11, inner.bottom() - 11),
        ):
            rg = QRadialGradient(rx - 1, ry - 1, 3.6)
            rg.setColorAt(0.0, QColor(220, 248, 255, 210))
            rg.setColorAt(0.55, _qcolor(self._accent, 145))
            rg.setColorAt(1.0, QColor(6, 18, 28, 230))
            p.setPen(Qt.NoPen)
            p.setBrush(rg)
            p.drawEllipse(QRectF(rx - 3.2, ry - 3.2, 6.4, 6.4))

        # 3B kabartma başlık plakası (metin içinde)
        if self._title:
            fm = QFontMetricsF(self._font_title)
            pw = min(face.width() - 48.0, max(160.0, fm.horizontalAdvance(self._title) + 36.0))
            plaque_rect = QRectF(face.left() + 24.0, face.top() + 9.0, pw, 26.0)
            p_inner = _draw_3d_capsule(p, plaque_rect, radius=8.0, accent=self._accent, depth=2.5, alpha_scale=0.98)
            draw_outlined_text(p, p_inner, self._title, self._font_title, QColor(232, 251, 255))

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


class Step3DCard(QFrame):
    """01..04 numaralı 3B küreli ve durum kapsüllü sinyal hattı adımı."""

    def __init__(self, code: str, title: str, parent=None):
        super().__init__(parent)
        self._code = code
        self._title = title
        self._mode = "idle"
        self._accent = QColor("#3DF0FF")
        self._phase_text = "—"
        self._cache: Optional[QPixmap] = None
        self._cache_key = None

        self._font_code = QFont("Consolas", 8)
        self._font_code.setBold(True)
        self._font_name = QFont("Consolas", 10)
        self._font_name.setBold(True)
        self._font_phase = QFont("Consolas", 8)
        self._font_phase.setBold(True)

        self.setFixedHeight(40)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent; border: none;")

    def set_mode(self, mode: str, accent: str = "#3DF0FF") -> None:
        phase = {
            "active": "AKTİF",
            "armed": "ARANIYOR",
            "done": "TAMAM",
        }.get(mode, "—")
        ac = QColor(accent)
        if mode == "done":
            ac = QColor("#3DFFB0")
        elif mode == "armed":
            ac = QColor("#7FD8FF")
        elif mode == "idle":
            ac = QColor("#4A6E82")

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
        face = _draw_3d_capsule(
            p,
            QRectF(1.0, 1.0, w - 2.0, h - 2.0),
            radius=10.0,
            accent=self._accent,
            depth=3.0,
            hovered=(self._mode == "active"),
            alpha_scale=1.0 if active else 0.78,
        )

        # Sol 3B küre madalyon (numara içinde)
        orb_r = min(12.0, face.height() * 0.37)
        ocx = face.left() + orb_r + 8.0
        ocy = face.center().y()
        sph = QRadialGradient(ocx - orb_r * 0.3, ocy - orb_r * 0.35, orb_r * 1.35)
        sph.setColorAt(0.0, _mix(QColor(225, 250, 255), self._accent, 0.45))
        sph.setColorAt(0.45, _mix(QColor(14, 42, 60), self._accent, 0.48 if active else 0.20))
        sph.setColorAt(1.0, QColor(3, 12, 22))
        p.setPen(QPen(_qcolor(self._accent, 210 if active else 120), 1.1))
        p.setBrush(sph)
        p.drawEllipse(QRectF(ocx - orb_r, ocy - orb_r, orb_r * 2, orb_r * 2))
        draw_outlined_text(
            p,
            QRectF(ocx - orb_r, ocy - orb_r, orb_r * 2, orb_r * 2),
            self._code,
            self._font_code,
            QColor(245, 253, 255) if active else QColor(150, 180, 196),
        )

        # Sağ 3B durum kapsülü (faz metni içinde)
        pill_w = 78.0
        pill_h = 21.0
        pill_rect = QRectF(face.right() - pill_w - 8.0, face.center().y() - pill_h / 2.0, pill_w, pill_h)
        p_in = _draw_3d_capsule(
            p,
            pill_rect,
            radius=pill_h * 0.46,
            accent=self._accent,
            depth=1.8,
            hovered=(self._mode == "active"),
            alpha_scale=0.98 if active else 0.65,
        )
        draw_outlined_text(
            p,
            p_in,
            self._phase_text,
            self._font_phase,
            QColor(245, 253, 255) if active else QColor(140, 170, 186),
        )

        # Orta başlık (kapsülün içinde)
        name_left = ocx + orb_r + 10.0
        name_rect = QRectF(name_left, face.top(), max(20.0, pill_rect.left() - name_left - 8.0), face.height())
        draw_outlined_text(
            p,
            name_rect,
            self._title,
            self._font_name,
            QColor(244, 253, 255) if active else QColor(175, 202, 218),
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
    """118x118 3B cam küre kadran; yüzde değeri ve etiket kürenin içine gömülüdür."""

    def __init__(self, label: str, color: QColor = None, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAutoFillBackground(False)
        self.setFixedSize(118, 118)

        self._label = label
        self._value = 0.0
        self._display_value = 0.0
        self._color = QColor(color) if color is not None else QColor(61, 240, 255)

        self._font_val = QFont("Consolas", 19)
        self._font_val.setBold(True)
        self._font_lbl = QFont("Consolas", 8)
        self._font_lbl.setBold(True)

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
        outer_r = min(w, h) / 2.0 - 5.0

        # Alt gölge
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 4, 10, 130))
        p.drawEllipse(QRectF(cx - outer_r, cy - outer_r + 3.5, outer_r * 2, outer_r * 2))

        # Kırınımlı 3B cam halka çerçevesi
        bezel = QLinearGradient(cx, cy - outer_r, cx, cy + outer_r)
        bezel.setColorAt(0.0, _qcolor(_mix(QColor(218, 250, 255), self._color, 0.25), 222))
        bezel.setColorAt(0.46, _qcolor(_mix(QColor(34, 82, 110), self._color, 0.30), 150))
        bezel.setColorAt(1.0, _qcolor(_mix(QColor(12, 34, 52), self._color, 0.45), 198))
        p.setBrush(bezel)
        p.drawEllipse(QRectF(cx - outer_r, cy - outer_r, outer_r * 2, outer_r * 2))

        # İç kristal buzlu cam küre
        ir = outer_r - 4.2
        core = QRadialGradient(cx - ir * 0.22, cy - ir * 0.30, ir * 1.35)
        core.setColorAt(0.0, _qcolor(_mix(QColor(92, 178, 212), self._color, 0.35), 165))
        core.setColorAt(0.46, QColor(8, 30, 50, 140))
        core.setColorAt(0.86, QColor(3, 12, 24, 168))
        core.setColorAt(1.0, _qcolor(_mix(QColor(8, 32, 52), self._color, 0.52), 192))
        p.setBrush(core)
        p.drawEllipse(QRectF(cx - ir, cy - ir, ir * 2, ir * 2))

        # Pasif arka yay yatağı
        arc_r = ir - 7.0
        arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2, arc_r * 2)
        track = QPen(QColor(195, 240, 255, 42), 6.5, Qt.SolidLine, Qt.RoundCap)
        p.setPen(track)
        p.setBrush(Qt.NoBrush)
        p.drawArc(arc_rect, 215 * 16, -250 * 16)

        # Üst kristal cam kubbe yansıması
        gl = QRadialGradient(cx - ir * 0.22, cy - ir * 0.50, ir * 0.84)
        gl.setColorAt(0.0, QColor(248, 254, 255, 138))
        gl.setColorAt(0.48, QColor(175, 238, 255, 42))
        gl.setColorAt(1.0, QColor(145, 225, 255, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(gl)
        p.drawEllipse(QRectF(cx - ir * 0.74, cy - ir * 0.86, ir * 1.44, ir * 0.80))

        # Alt caustic cam parlaması
        cg = QRadialGradient(cx, cy + ir * 0.65, ir * 0.62)
        cg.setColorAt(0.0, _qcolor(self._color, 72))
        cg.setColorAt(1.0, _qcolor(self._color, 0))
        p.setBrush(cg)
        p.drawEllipse(QRectF(cx - ir * 0.55, cy + ir * 0.30, ir * 1.10, ir * 0.52))

        # Etiket (kürenin İÇİNDE, alt merkez)
        lbl_rect = QRectF(cx - 32.0, cy + 14.0, 64.0, 16.0)
        draw_outlined_text(p, lbl_rect, self._label, self._font_lbl, _mix(self._color, QColor(225, 250, 255), 0.45))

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
        arc_r = min(w, h) / 2.0 - 16.5
        arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2, arc_r * 2)

        start = 215 * 16
        span = int(-250 * 16 * (self._display_value / 100.0))
        if span != 0:
            glow_pen = QPen(_qcolor(self._color, 65), 11.0, Qt.SolidLine, Qt.RoundCap)
            p.setPen(glow_pen)
            p.setBrush(Qt.NoBrush)
            p.drawArc(arc_rect, start, span)

            val_pen = QPen(self._color, 5.5, Qt.SolidLine, Qt.RoundCap)
            p.setPen(val_pen)
            p.drawArc(arc_rect, start, span)

        # Sayısal değer (kürenin İÇİNDE, merkez)
        val_rect = QRectF(cx - 38.0, cy - 22.0, 76.0, 36.0)
        draw_outlined_text(p, val_rect, f"{int(self._display_value)}%", self._font_val, QColor(242, 253, 255), outline_px=1.2)
        p.end()
