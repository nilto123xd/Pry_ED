"""Lectura del video del celular (app IP Webcam) en un hilo aparte.

El hilo lee frames sin parar y guarda solo el ÚLTIMO. Así el programa
principal nunca muestra video atrasado aunque la red tenga picos.
"""

from __future__ import annotations

import threading
import time

import cv2
import numpy as np


class VideoCelular:
    def __init__(self, url: str):
        self.url = url
        self._frame: np.ndarray | None = None
        self._lock = threading.Lock()
        self._activo = True
        self.conectado = False
        self._hilo = threading.Thread(target=self._bucle, daemon=True)
        self._hilo.start()

    def _bucle(self) -> None:
        while self._activo:
            cap = cv2.VideoCapture(self.url)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if not cap.isOpened():
                self.conectado = False
                time.sleep(1.0)  # reintentar
                continue
            self.conectado = True
            while self._activo:
                ok, frame = cap.read()
                if not ok:
                    break
                with self._lock:
                    self._frame = frame
            cap.release()
            self.conectado = False

    def ultimo_frame(self) -> np.ndarray | None:
        with self._lock:
            return None if self._frame is None else self._frame.copy()

    def cerrar(self) -> None:
        self._activo = False
