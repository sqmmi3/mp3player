from pathlib import Path
import sys
import time
import requests
import threading
from PyQt6 import QtCore, QtWidgets, QtGui
from spotipy import Spotify
from spotipy.oauth2 import SpotifyOAuth
from dotenv import load_dotenv
import math, random

# Load .env
load_dotenv()

# ---------------- CONFIG ----------------
PLAYLIST_URI = "https://open.spotify.com/playlist/709CXOgYHewJX4DoyF9WuJ?si=9f2a6a8aaff34eae"
TITLE_TEXT = "For Tara ❤"
LOVE_NOTE_TITLE = "6 months ❤"
LOVE_NOTE_TEXT = "Six months together, we're both crazy. I love you. 💖"
SCOPE = "user-read-playback-state user-modify-playback-state playlist-read-private user-read-currently-playing"
ALBUM_SIZE = 330
PLAYBACK_ERROR = "Playback Error"
POLL_INTERVAL = 0.5
VOLUME_DEBOUNCE_MS = 75
BORDER = 8
RADIUS = 12
INNER_SIZE = ALBUM_SIZE - BORDER*2
# ----------------------------------------

class PetalOverlay(QtWidgets.QWidget):
    def __init__(self, parent, album_widget,
                 palette=[(255,200,230),(230,200,255),(255,230,210),(245,210,255)],
                 count=7, fps=60):
        super().__init__(parent)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.album_widget = album_widget
        self.pal = palette
        self.petals = []
        self.max_count = count
        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(int(1000 / fps))
        self.timer.timeout.connect(self._tick)
        self.spawn_cooldown = 0.0
        self.running = False
        # More variety in flower sizes
        self.size_choices = [80, 100, 120, 140, 160]
        self.start()

    def start(self):
        if not self.running:
            self.running = True
            self.timer.start()

    def stop(self):
        self.running = False
        self.timer.stop()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.setGeometry(self.parent().rect())

    def _make_petal_pixmap(self, size, color):
        """Create a flower with 5 petals arranged in a circle"""
        pm = QtGui.QPixmap(size, size)
        pm.fill(QtCore.Qt.GlobalColor.transparent)
        p = QtGui.QPainter(pm)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        
        # Main petal color
        petal_color = QtGui.QColor(*color)
        p.setBrush(QtGui.QBrush(petal_color))
        p.setPen(QtGui.QPen(petal_color.darker(110), 1))
        
        center = size / 2
        petal_length = size * 0.4
        petal_width = size * 0.25
        
        # Draw 5 petals in a circle
        num_petals = 5
        for i in range(num_petals):
            angle = (i * 360 / num_petals) - 90  # Start from top
            
            p.save()
            p.translate(center, center)
            p.rotate(angle)
            
            # Create petal shape (ellipse)
            petal_path = QtGui.QPainterPath()
            petal_path.addEllipse(
                QtCore.QRectF(-petal_width/2, -petal_length/2, 
                             petal_width, petal_length)
            )
            p.drawPath(petal_path)
            p.restore()
        
        # Draw center circle
        center_size = size * 0.2
        center_color = QtGui.QColor(255, 220, 100)  # Yellow center
        p.setBrush(QtGui.QBrush(center_color))
        p.setPen(QtGui.QPen(center_color.darker(120), 1))
        p.drawEllipse(QtCore.QRectF(
            center - center_size/2, 
            center - center_size/2,
            center_size, 
            center_size
        ))
        
        # Add tiny details to center
        p.setPen(QtGui.QPen(center_color.darker(140), 1))
        for _ in range(6):
            x = center + (center_size/4) * (random.random() - 0.5)
            y = center + (center_size/4) * (random.random() - 0.5)
            p.drawPoint(int(x), int(y))
        
        p.end()
        return pm

    def _spawn_petal(self):
        # spawn near album widget in a wide orbit
        aw_geo = self.album_widget.geometry()
        ax = aw_geo.x() + aw_geo.width()//2
        ay = aw_geo.y() + aw_geo.height()//2
        
        base_r = max(aw_geo.width(), aw_geo.height()) * 0.75
        r = base_r * random.uniform(0.9, 1.5)
        angle = random.uniform(0, 2*math.pi)
        size = random.choice(self.size_choices)
        color = random.choice(self.pal)
        pix = self._make_petal_pixmap(size, color)
        
        ang_vel = random.uniform(0.6, 1.6) * (1 if random.random() < 0.5 else -1)
        orbit_time = random.uniform(0.7, 1.6)
        
        petal = {
            "pix": pix,
            "size": size,
            "cx": ax,
            "cy": ay,
            "r": r,
            "angle": angle,
            "ang_vel": ang_vel,
            "age": 0.0,
            "orbit_time": orbit_time,
            "x": ax + r*math.cos(angle),
            "y": ay + r*math.sin(angle),
            "vx": 0.0,
            "vy": 0.0,
            "alpha": 1.0,
            "phase": "orbit",
            "rot": random.uniform(0, 360),  # Random initial rotation
            "rot_vel": random.uniform(-80, 80),  # Gentle spinning
        }
        self.petals.append(petal)

    def _tick(self):
        dt = self.timer.interval()/1000.0
        
        if len(self.petals) < self.max_count:
            if random.random() < 0.45:
                self._spawn_petal()

        to_remove = []
        for p in self.petals:
            p["age"] += dt
            if p["phase"] == "orbit":
                p["angle"] += p["ang_vel"] * dt
                p["x"] = p["cx"] + p["r"] * math.cos(p["angle"])
                p["y"] = p["cy"] + p["r"] * math.sin(p["angle"])
                p["rot"] += p["rot_vel"] * dt
                if p["age"] >= p["orbit_time"]:
                    p["phase"] = "drop"
                    p["vx"] = math.cos(p["angle"]) * random.uniform(-20, 20)
                    p["vy"] = random.uniform(-20, 20)
                    p["gravity"] = random.uniform(40, 120)
            elif p["phase"] == "drop":
                p["vy"] += p["gravity"] * dt
                p["x"] += p["vx"] * dt
                p["y"] += p["vy"] * dt
                p["rot"] += p["rot_vel"] * dt * 0.5
                # Add gentle swaying
                p["vx"] += math.sin(p["age"] * 2) * 10 * dt
                if p["y"] > self.height() * 0.9:
                    p["phase"] = "fade"
                    p["fade_start"] = p["age"]
            elif p["phase"] == "fade":
                t = p["age"] - p.get("fade_start", p["age"])
                p["alpha"] = max(0.0, 1.0 - (t / 0.8))
                if p["alpha"] <= 0.02:
                    to_remove.append(p)

        for p in to_remove:
            if p in self.petals:
                self.petals.remove(p)

        self.update()

    def paintEvent(self, ev):
        if not self.petals:
            return
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform, True)
        
        for p in self.petals:
            pm = p["pix"]
            if pm.isNull():
                continue
            x = p["x"] - p["size"]/2
            y = p["y"] - p["size"]/2
            painter.save()
            painter.setOpacity(p.get("alpha", 1.0) * 0.95)
            
            # Apply rotation about center
            center_x = x + p["size"]/2
            center_y = y + p["size"]/2
            painter.translate(center_x, center_y)
            painter.rotate(p.get("rot", 0))
            painter.translate(-center_x, -center_y)
            painter.drawPixmap(int(x), int(y), pm)
            painter.restore()
        painter.end()

def normalise_playlist_uri(uri):
    if uri.startswith("spotify:"):
        return uri
    if "open.spotify.com/playlist/" in uri:
        pid = uri.split("playlist/")[1].split("?")[0]
        return f"spotify:playlist:{pid}"
    return None

class SpotifyController(QtCore.QObject):
    playback_changed = QtCore.pyqtSignal(dict)
    play_started = QtCore.pyqtSignal()

    def __init__(self):
        super().__init__()
        self.auth_manager = SpotifyOAuth(scope=SCOPE)
        self.sp = Spotify(auth_manager=self.auth_manager)
        self._polling = False

    def get_active_device_id(self):
        devices = self.sp.devices().get("devices", [])
        for device in devices:
            if device.get("is_active"):
                return device.get("id")
        if devices:
            return devices[0].get("id")
        return None
    
    def start_playlist(self, playlist_uri):
        device_id = self.get_active_device_id()
        if not device_id: 
            raise RuntimeError("No active Spotify device. Open spotify on PC or phone.")
        self.sp.start_playback(device_id=device_id, context_uri=playlist_uri)
        self.play_started.emit()

    def play_pause(self):
        playback= self.sp.current_playback()
        if playback and playback.get("is_playing"):
            self.sp.pause_playback()
        else:
            device_id = self.get_active_device_id()
            self.sp.start_playback(device_id=device_id)

    def next_track(self):
        self.sp.next_track()

    def previous_track(self):
        self.sp.previous_track()

    def poll_playback(self, interval=POLL_INTERVAL):
        if self._polling:
            return
        self._polling= True

        def _poll():
            last_id = None
            while self._polling:
                try:
                    playback = self.sp.current_playback()
                    track_id = playback["item"]["id"] if playback and playback.get("item") else None
                    self.playback_changed.emit(playback or {})
                    if playback and playback.get("is_playing") and track_id != last_id:
                        self.play_started.emit()
                    last_id = track_id
                except Exception as e:
                    print("Poll error:", e)
                time.sleep(interval)
        threading.Thread(target=_poll, daemon=True).start()

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, spotify_ctl, playlist_uri):
        super().__init__()

        self.setWindowFlags(QtCore.Qt.WindowType.FramelessWindowHint)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground)

        self.spotify_ctl = spotify_ctl
        self.playlist_uri = playlist_uri
        self.setWindowTitle("TARA PLAYER")
        self.resize(560, 760)
        self.move(200, 200)
        self.setFixedSize(560, 760)

        # Load Minecraft-style font
        font_id = QtGui.QFontDatabase.addApplicationFont("fonts/Minecraft.ttf")
        if font_id == -1:
            print("Failed to load Minecraft font")
            self.minecraft = QtGui.QFont("Arial", 14)
        else:
            family = QtGui.QFontDatabase.applicationFontFamilies(font_id)[0]
            self.minecraft_font = QtGui.QFont(family, 16)

        # Central layout
        w = QtWidgets.QWidget()
        self.setCentralWidget(w)
        layout = QtWidgets.QVBoxLayout()
        layout.setContentsMargins(16, 16, 16, 0)
        layout.setSpacing(0)
        w.setLayout(layout)

        # Add title bar as first item
        self.title_bar = PixelTitleBar(w, main_window=self, title="TARA-PLAYER")
        layout.insertWidget(0, self.title_bar)

        # Title
        title = QtWidgets.QLabel(TITLE_TEXT)
        title.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        title.setFont(QtGui.QFont(self.minecraft_font.family(), 22, QtGui.QFont.Weight.Bold))
        layout.addWidget(title)

        # Album art
        self.album_art = QtWidgets.QLabel()
        self.album_art.setFixedSize(ALBUM_SIZE, ALBUM_SIZE)
        self.album_art.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.album_art.setStyleSheet("border-radius:12px; background:#ffeef8;")
        layout.addWidget(self.album_art, alignment=QtCore.Qt.AlignmentFlag.AlignCenter)

        # Track
        self.track_label = QtWidgets.QLabel("—")
        self.track_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.track_label.setWordWrap(True)
        self.track_label.setFont(QtGui.QFont(self.minecraft_font.family(), 16, QtGui.QFont.Weight.Bold))
        layout.addWidget(self.track_label)

        # Artist(s)
        self.artist_label = QtWidgets.QLabel("")
        self.artist_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.artist_label.setFont(QtGui.QFont(self.minecraft_font.family(), 14))
        layout.addWidget(self.artist_label)

        # Controls
        controls = QtWidgets.QHBoxLayout()
        layout.addLayout(controls)

        btn_prev = PixelButton("⟨", size=48, color="#d83a86")
        btn_prev.clicked.connect(self.on_prev)
        controls.addWidget(btn_prev)

        self.btn_play = PixelButton("▶", size=56, color="#7b65d6")
        self.btn_play.clicked.connect(self.on_play_pause)
        controls.addWidget(self.btn_play)

        btn_next = PixelButton("⟩", size=48, color="#d83a86")
        btn_next.clicked.connect(self.on_next)
        controls.addWidget(btn_next)

        # Volume container (horizontal)
        vol_layout = QtWidgets.QHBoxLayout()
        layout.addLayout(vol_layout)
        vol_layout.setSpacing(0)

        # Volume Text
        self.volume_label = QtWidgets.QLabel("Volume")
        self.volume_label.setFont(QtGui.QFont(self.minecraft_font.family(), 9))
        layout.addWidget(self.volume_label)

        # Volume Slider
        self.volume_slider = HeartSlider()
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(50)
        self.volume_slider.setTickPosition(QtWidgets.QSlider.TickPosition.TicksBelow)
        self.volume_slider.setTickInterval(10)
        self.volume_slider.valueChanged.connect(self.on_volume_change)
        layout.addWidget(self.volume_slider, stretch=1)

        self._volume_timer = QtCore.QTimer()
        self._volume_timer.setSingleShot(True)
        self._volume_timer.timeout.connect(self._set_volume)
        self._volume_changing = False

        # Slider pressed/released
        self.volume_slider.sliderPressed.connect(self.on_volume_pressed)
        self.volume_slider.sliderReleased.connect(self.on_volume_released)

        # Status
        self.status_label = QtWidgets.QLabel("Not connected")
        self.status_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.status_label.setFont(QtGui.QFont(self.minecraft_font.family(), 8))
        layout.addWidget(self.status_label)

        # Petal overlay (non-blocking, top-layer)
        self.petal_overlay = PetalOverlay(self.centralWidget(), self.album_art,
                                          palette=[(255,200,230),(230,200,255),(255,230,210),(245,210,255)],
                                          count=7, fps=60)
        self.petal_overlay.setGeometry(self.centralWidget().rect())
        self.petal_overlay.show()
        # Ensure overlay is above background but keep important text above it:
        self.petal_overlay.raise_()
        self.petal_overlay.setAttribute(QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        # Raise text & controls so they stay readable above petals
        title.raise_()
        self.track_label.raise_()
        self.artist_label.raise_()
        btn_prev.raise_()
        self.btn_play.raise_()
        btn_next.raise_()
        self.volume_slider.raise_()
        self.status_label.raise_()

        # temporarily increase spawn and orbit radius (optional)
        self.petal_overlay.max_count = 12
        QtCore.QTimer.singleShot(2500, lambda: setattr(self.petal_overlay, "max_count", 7))

        # Connections
        self.spotify_ctl.playback_changed.connect(self.update_playback_ui)

        # Start polling
        self.spotify_ctl.poll_playback()

        # Love note on startup
        QtCore.QTimer.singleShot(100, self.show_love_note)

        # Apply global style
        self.apply_styles()

        self.title_bar.setStyleSheet("background-color: red;")
        self.title_bar.raise_()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        color = QtGui.QColor("#ffc0f1")
        painter.setBrush(QtGui.QBrush(color))
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, 16, 16)

    def apply_styles(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #ffc0f1;
            }
            QLabel {
                color: #7b65d6;
            }
        """)

        self.volume_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                height: 6px;
                background: #f586bc;
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: #f586bc;
                border-radius: 3px;
            }
            QSlider::add-page:horizontal {
                background: #ffeef8;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                width: 50px;
                height: 50px;
                background: transparent;
                border-radius: 7px;
                margin: -4px 0;
            }
        """)

    def show_love_note(self):
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle(LOVE_NOTE_TITLE)
        dlg.setFixedSize(450, 125)
        dlg.setWindowFlags(dlg.windowFlags() & ~QtCore.Qt.WindowType.WindowContextHelpButtonHint)

        dlg.setAutoFillBackground(True)
        palette = dlg.palette()
        palette.setColor(QtGui.QPalette.ColorRole.Window, QtGui.QColor("#ffdaf0"))
        dlg.setPalette(palette)

        font = QtGui.QFont(self.minecraft_font.family(), 14)

        layout = QtWidgets.QVBoxLayout(dlg)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Text
        label = QtWidgets.QLabel(LOVE_NOTE_TEXT)
        label.setFont(font)
        label.setWordWrap(True)
        label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label, stretch=1)

        # Button
        btn_love = PixelRectButton("I love you", width=180, height=48, color="#b079eb", text_color="#ffffff")
        btn_love.clicked.connect(dlg.close)
        layout.addWidget(btn_love, alignment=QtCore.Qt.AlignmentFlag.AlignCenter)

        dlg.show()

        QtCore.QTimer.singleShot(5000, dlg.close)

    def update_playback_ui(self, playback):
        if not playback or not playback.get("item"):
            self.btn_play.setText("▶")
            return
        
        item = playback["item"]
        is_playing = playback.get("is_playing", False)

        self.btn_play.setText("⏸" if is_playing else "▶")

        self.track_label.setText(item.get("name", "—"))
        artists = ", ".join([a.get("name") for a in item.get("artists", [])])
        self.artist_label.setText(artists)
        images = item.get("album", {}).get("images", [])
        if images:
            url = images[0].get("url")
            self._set_album_art(url)

        device = playback.get("device", {})
        self.status_label.setText(f"Playing on: {device.get('name', 'Unknown')}")

        if device and "volume_percent" in device and not self._volume_changing:
            self.volume_slider.blockSignals(True)
            self.volume_slider.setValue(device["volume_percent"])
            self.volume_slider.blockSignals(False)

    def _set_album_art(self, url):
        def _load():
            try:
                r = requests.get(url)
                r.raise_for_status()
                pix = QtGui.QPixmap()
                pix.loadFromData(r.content)

                # Scale to album size
                inner = pix.scaled(INNER_SIZE, INNER_SIZE,
                                 QtCore.Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                 QtCore.Qt.TransformationMode.SmoothTransformation)
                
                # Create rounded pixmap
                rounded = QtGui.QPixmap(ALBUM_SIZE, ALBUM_SIZE)
                rounded.fill(QtCore.Qt.GlobalColor.transparent)

                painter = QtGui.QPainter(rounded)
                painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)

                path = QtGui.QPainterPath()
                path.addRoundedRect(BORDER, BORDER, INNER_SIZE, INNER_SIZE, RADIUS, RADIUS)
                painter.setClipPath(path)
                painter.drawPixmap(BORDER, BORDER, inner)
                painter.end()

                # Set to label
                QtCore.QMetaObject.invokeMethod(
                    self.album_art,
                    "setPixmap",
                    QtCore.Qt.ConnectionType.QueuedConnection,
                    QtCore.Q_ARG(QtGui.QPixmap, rounded)
                )

                #Apply stroke via stylesheet
                QtCore.QMetaObject.invokeMethod(
                    self.album_art,
                    "setStyleSheet",
                    QtCore.Qt.ConnectionType.QueuedConnection,
                    QtCore.Q_ARG(
                        str,
                        f"border: {BORDER}px solid #b079eb; border-radius: 19px;")
                )
            except:
                pass
        threading.Thread(target=_load, daemon=True).start()

    # ------------------- Controls -------------------
    def on_play_pause(self):
        try: self.spotify_ctl.play_pause()
        except Exception as e: QtWidgets.QMessageBox.warning(self,PLAYBACK_ERROR,str(e))

    def on_next(self):
        try: self.spotify_ctl.next_track()
        except Exception as e: QtWidgets.QMessageBox.warning(self,PLAYBACK_ERROR,str(e))

    def on_prev(self):
        try: self.spotify_ctl.previous_track()
        except Exception as e: QtWidgets.QMessageBox.warning(self,PLAYBACK_ERROR,str(e))

    # ------------------- Volume -------------------
    def on_volume_change(self, value):
        self._volume_timer.start(VOLUME_DEBOUNCE_MS)

    def _set_volume(self):
        try:
            device_id = self.spotify_ctl.get_active_device_id()
            if device_id is not None:
                self.spotify_ctl.sp.volume(int(self.volume_slider.value()), device_id=device_id)
        except Exception as e:
            print("Volume change error:", e)
        
    def on_volume_pressed(self):
        self._volume_changing = True
    
    def on_volume_released(self):
        self._set_volume()
        QtCore.QTimer.singleShot(300, self._clear_volume_flag)
    
    def _clear_volume_flag(self):
        self._volume_changing = False

class HeartSlider(QtWidgets.QSlider):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setOrientation(QtCore.Qt.Orientation.Horizontal)
        self.setFixedHeight(32)
        self.setStyleSheet("""
            QSlider::groove:horizontal {
                height: 6px;
                background: #e0b3f7;
                border-radius:3px;
            }
            QSlider::sub-page:horizontal {
                background: #b079eb;
                border-radius: 3px;
            }
            QSlider::add-page:horizontal {
                background: #ffeef8;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                width: 30px;
                height: 30px;
                background: #b079eb;
                border-radius: 7px;
                margin: -4px 0;
            }
        """)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)

        option = QtWidgets.QStyleOptionSlider()
        option.initFrom(self)
        option.orientation = self.orientation()
        option.minimum = self.minimum()
        option.maximum = self.maximum()
        option.sliderPosition = self.value()
        option.sliderValue = self.value()

        handle_rect = self.style().subControlRect(
            QtWidgets.QStyle.ComplexControl.CC_Slider,
            option,
            QtWidgets.QStyle.SubControl.SC_SliderHandle,
            self
        )

        x_center = handle_rect.center().x()
        y_center = handle_rect.center().y()

        painter.setPen(QtGui.QPen(QtGui.QColor("#614cb6")))
        painter.setBrush(QtGui.QBrush(QtGui.QColor("#f586bc")))

        heart_pixels = [
            (1,0),(2,0),(4,0),(5,0),
            (0,1),(1,1),(2,1),(3,1),(4,1),(5,1),(6,1),
            (0,2),(1,2),(2,2),(3,2),(4,2),(5,2),(6,2),
            (1,3),(2,3),(3,3),(4,3),(5,3),
            (2,4),(3,4),(4,4),
            (3,5)
        ]

        scale = 5
        size = 30
        for px, py in heart_pixels:
            painter.drawRect(x_center + px*scale - size//2 - 2, y_center + py*scale - size//2, scale, scale)

        painter.end()

class PixelButton(QtWidgets.QPushButton):
    def __init__(self, text="", size=48, color="b079eb", parent=None):
        super().__init__(text, parent)
        self.size = size
        self.base_color = QtGui.QColor(color)
        self.hovered = False
        self.pressed_state = False
        self.setFixedSize(size, size)
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("Background: transparent; border: none;")

    # Track hover
    def enterEvent(self, event):
        self.hovered = True
        self.update()
    
    def leaveEvent(self, event):
        self.hovered = False
        self.update()

    # Track press
    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.pressed_state = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self.pressed_state:
            self.pressed_state = False
            self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setPen(QtCore.Qt.PenStyle.NoPen)

        color = QtGui.QColor(self.base_color)
        if self.hovered:
            color = color.lighter(120)
        if self.pressed_state:
            color = color.darker(120)
        painter.setBrush(QtGui.QBrush(color))

        radius = self.size // 2
        pixel_size = 4

        # Slight shrink if pressed
        shrink = 2 if self.pressed_state else 0
        center_offset = shrink // 2

        for y in range(0, self.size, pixel_size):
            for x in range(0, self.size, pixel_size):
                dx = x - radius + pixel_size//2 + center_offset
                dy = y - radius + pixel_size//2 + center_offset
                if dx*dx + dy*dy <= radius*radius:
                    painter.drawRect(x, y, pixel_size, pixel_size)
        
        if self.text():
            painter.setPen(QtGui.QPen(QtGui.QColor("#fff")))
            font = painter.font()
            font.setBold(True)
            font.setPointSize(12)
            painter.setFont(font)
            painter.drawText(self.rect(), QtCore.Qt.AlignmentFlag.AlignCenter, self.text())

class PixelRectButton(QtWidgets.QPushButton):
    def __init__(self, text, width=160, height=40, color="#b079eb", text_color="#ffffff", *args, **kwargs):
        super().__init__(text, *args, **kwargs)
        self.setFixedSize(width, height)
        self.color = QtGui.QColor(color)
        self.text_color = QtGui.QColor(text_color)
        self.pressed_color = self.color.darker(130)
        self._is_pressed = False

        self.setFont(QtGui.QFont("Minecraft", 12))
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("background: transparent; border: none;")

    def mousePressEvent(self, event):
        self._is_pressed = True
        self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_pressed = False
        self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, False)  # no smoothing

        # Pick color based on pressed state
        color = self.pressed_color if self._is_pressed else self.color
        painter.setBrush(QtGui.QBrush(color))
        painter.setPen(QtGui.QPen(color.darker(120)))

        # Draw pixelated rectangle using small squares
        pixel = 4  # size of each pixel block
        w_blocks = self.width() // pixel
        h_blocks = self.height() // pixel
        for x in range(w_blocks):
            for y in range(h_blocks):
                # fill all pixels
                painter.drawRect(x*pixel, y*pixel, pixel, pixel)

        # Draw text
        painter.setPen(QtGui.QPen(self.text_color))
        painter.setFont(self.font())
        painter.drawText(self.rect(), QtCore.Qt.AlignmentFlag.AlignCenter, self.text())

        painter.end()

class PixelTitleBar(QtWidgets.QWidget):
    def __init__(self, parent=None, main_window=None, title="Tara's Player"):
        super().__init__(parent)
        self.main_window = main_window if main_window else parent
        self.drag_pos = None
        self.setMouseTracking(True)
        
        self.setStyleSheet("""
            background-color: #d83a86;
            border-top-left-radius: 12px;
            border-top-right-radius: 12px;
        """)
        
        self.setFixedHeight(40)

        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        
        self.title_label = QtWidgets.QLabel(title)
        self.title_label.setStyleSheet("color: white; font-weight: bold;")
        self.title_label.setAttribute(QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.title_label, alignment=QtCore.Qt.AlignmentFlag.AlignVCenter)

        layout.addStretch()

        self.btn_min = PixelRectButton("_", width=32, height=32, color="#7b65d6")
        self.btn_min.clicked.connect(self.on_minimize)
        layout.addWidget(self.btn_min)

        self.btn_close = PixelRectButton("X", width=32, height=32, color="#b079eb")
        self.btn_close.clicked.connect(self.on_close)
        layout.addWidget(self.btn_close)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.drag_pos = event.globalPosition().toPoint() - self.main_window.frameGeometry().topLeft()
            event.accept()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & QtCore.Qt.MouseButton.LeftButton and self.drag_pos is not None:
            self.main_window.move(event.globalPosition().toPoint() - self.drag_pos)
            event.accept()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.drag_pos = None
        event.accept()
        super().mouseReleaseEvent(event)

    def on_minimize(self):
        self.main_window.showMinimized()

    def on_close(self):
        self.main_window.close()


def main():
    playlist = normalise_playlist_uri(PLAYLIST_URI)
    if not playlist:
        print("Set PLAYLIST_URI in main.py")
        return
    
    spotify_ctl = SpotifyController()
    app = QtWidgets.QApplication(sys.argv)

    win = MainWindow(spotify_ctl, playlist)
    win.show()

    # QtCore.QTimer.singleShot(100, lambda: win.move(win.x(), win.y()))
    sys.exit(app.exec())

if __name__== "__main__":
    main()