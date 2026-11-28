"""Detección de la mano y conversión a dirección/velocidad ("joystick virtual").

Flujo:
  1. MediaPipe Hand Landmarker (modelo de ML ya entrenado) devuelve 21 puntos
     de la mano, con coordenadas normalizadas 0..1.
  2. Calculamos el centro de la palma y si la mano está cerrada (puño).
  3. Medimos el vector desde el centro de la imagen hasta la palma:
       - su ángulo  -> una de 8 direcciones (N, NE, E, ...)
       - su largo   -> velocidad
"""

from __future__ import annotations

import math
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

MODELO_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)
MODELO_PATH = Path(__file__).parent / "modelos" / "hand_landmarker.task"

# Índices de los 21 puntos de MediaPipe Hands
MUNECA = 0
BASES = (5, 9, 13, 17)          # nudillos (MCP) de índice, medio, anular, meñique
PIPS = (6, 10, 14, 18)          # articulación media de cada dedo
PUNTAS = (8, 12, 16, 20)        # puntas de los dedos

# Conexiones para dibujar el esqueleto de la mano
CONEXIONES = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]

# Sectores de 45° empezando en 0° (derecha) y girando antihorario
SECTORES = ["E", "NE", "N", "NW", "W", "SW", "S", "SE"]

NOMBRES = {
    "X": "ALTO", "N": "ADELANTE", "S": "ATRAS", "E": "DERECHA", "W": "IZQUIERDA",
    "NE": "ADEL-DER", "NW": "ADEL-IZQ", "SE": "ATRAS-DER", "SW": "ATRAS-IZQ",
}


@dataclass
class Lectura:
    direccion: str = "X"
    velocidad: int = 0
    palma_px: tuple[int, int] | None = None
    puno: bool = False
    puntos_px: list[tuple[int, int]] | None = None
    distancia: float = 0.0  # fracción de la mitad de la altura


def asegurar_modelo(path: Path = MODELO_PATH) -> Path:
    """Descarga el modelo oficial de Google la primera vez (~7 MB)."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"Descargando modelo de mano en {path} ...")
        urllib.request.urlretrieve(MODELO_URL, path)
    return path


class DetectorGestos:
    def __init__(self, zona_muerta=0.15, radio_max=0.65, vel_min=130, vel_max=255,
                 suavizado=0.5, histeresis=8.0):
        self.zona_muerta = zona_muerta
        self.radio_max = radio_max
        self.vel_min = vel_min
        self.vel_max = vel_max
        self.suavizado = suavizado
        self.histeresis = histeresis  # grados extra antes de cambiar de sector
        self._sector_idx: int | None = None
        self._palma_suave: np.ndarray | None = None
        self._ultimo_ts = -1

        opciones = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(asegurar_modelo())),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.6,
            min_hand_presence_confidence=0.6,
            min_tracking_confidence=0.5,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(opciones)

    def cerrar(self):
        self._landmarker.close()

    # ------------------------------------------------------------------
    def procesar(self, frame_bgr: np.ndarray, ts_ms: int) -> Lectura:
        # MediaPipe exige timestamps estrictamente crecientes
        ts_ms = max(ts_ms, self._ultimo_ts + 1)
        self._ultimo_ts = ts_ms

        h, w = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        resultado = self._landmarker.detect_for_video(imagen, ts_ms)

        if not resultado.hand_landmarks:
            self._palma_suave = None
            self._sector_idx = None
            return Lectura()

        lm = resultado.hand_landmarks[0]
        pts = np.array([[p.x * w, p.y * h] for p in lm], dtype=np.float32)

        # Centro de la palma = promedio de la muñeca y los 4 nudillos
        palma = pts[[MUNECA, *BASES]].mean(axis=0)
        if self._palma_suave is None:
            self._palma_suave = palma
        else:
            a = self.suavizado
            self._palma_suave = a * self._palma_suave + (1 - a) * palma
        palma = self._palma_suave

        lectura = Lectura(
            palma_px=(int(palma[0]), int(palma[1])),
            puntos_px=[(int(x), int(y)) for x, y in pts],
            puno=self._es_puno(pts),
        )

        # Vector desde el centro de la imagen (y hacia arriba = positivo)
        dx = palma[0] - w / 2
        dy = h / 2 - palma[1]
        dist = math.hypot(dx, dy) / (h / 2)
        lectura.distancia = dist

        if lectura.puno or dist < self.zona_muerta:
            self._sector_idx = None
            return lectura  # dirección "X", velocidad 0

        angulo = math.degrees(math.atan2(dy, dx)) % 360
        nuevo = round(angulo / 45) % 8
        # Histéresis: conserva el sector anterior mientras el ángulo no se pase
        # de su borde (22.5°) más el margen, para que no parpadee entre sectores.
        if self._sector_idx is not None:
            dif = abs((angulo - self._sector_idx * 45 + 180) % 360 - 180)
            if dif <= 22.5 + self.histeresis:
                nuevo = self._sector_idx
        self._sector_idx = nuevo
        lectura.direccion = SECTORES[nuevo]

        t = min(1.0, (dist - self.zona_muerta) / (self.radio_max - self.zona_muerta))
        lectura.velocidad = int(self.vel_min + t * (self.vel_max - self.vel_min))
        return lectura

    @staticmethod
    def _es_puno(pts: np.ndarray) -> bool:
        """Un dedo está doblado si su punta queda más cerca de la muñeca que su
        articulación media. Si 3 o más dedos están doblados -> puño."""
        muneca = pts[MUNECA]
        doblados = sum(
            np.linalg.norm(pts[t] - muneca) < np.linalg.norm(pts[p] - muneca)
            for t, p in zip(PUNTAS, PIPS)
        )
        return doblados >= 3

    # ------------------------------------------------------------------
    def dibujar(self, frame: np.ndarray, lectura: Lectura) -> None:
        h, w = frame.shape[:2]
        c = (w // 2, h // 2)
        r0 = int(self.zona_muerta * h / 2)
        r1 = int(self.radio_max * h / 2)

        # Guía del joystick: zona muerta, radio máximo y separadores de sectores
        cv2.circle(frame, c, r0, (200, 200, 200), 1, cv2.LINE_AA)
        cv2.circle(frame, c, r1, (120, 120, 120), 1, cv2.LINE_AA)
        for k in range(8):
            ang = math.radians(22.5 + 45 * k)
            p0 = (int(c[0] + r0 * math.cos(ang)), int(c[1] - r0 * math.sin(ang)))
            p1 = (int(c[0] + r1 * math.cos(ang)), int(c[1] - r1 * math.sin(ang)))
            cv2.line(frame, p0, p1, (90, 90, 90), 1, cv2.LINE_AA)

        if lectura.puntos_px:
            for a, b in CONEXIONES:
                cv2.line(frame, lectura.puntos_px[a], lectura.puntos_px[b],
                         (255, 255, 255), 2, cv2.LINE_AA)
            for p in lectura.puntos_px:
                cv2.circle(frame, p, 3, (0, 140, 255), -1, cv2.LINE_AA)

        if lectura.palma_px:
            color = (0, 0, 255) if lectura.puno else (0, 220, 0)
            cv2.line(frame, c, lectura.palma_px, color, 2, cv2.LINE_AA)
            cv2.circle(frame, lectura.palma_px, 10, color, -1, cv2.LINE_AA)
