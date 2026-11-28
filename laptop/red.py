"""Comunicación con el ESP32 por UDP."""

from __future__ import annotations

import socket
import time


def descubrir_carrito(puerto: int, timeout: float = 3.0) -> str | None:
    """Busca el ESP32 en la red local.

    1) Intenta resolver el nombre mDNS "carrito.local".
    2) Si no, envía "HOLA" por broadcast y espera "CARRITO <ip>".
    """
    try:
        ip = socket.gethostbyname("carrito.local")
        print(f"ESP32 encontrado por mDNS: {ip}")
        return ip
    except OSError:
        pass

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(0.5)
    fin = time.monotonic() + timeout
    try:
        while time.monotonic() < fin:
            sock.sendto(b"HOLA", ("255.255.255.255", puerto))
            try:
                datos, (ip, _) = sock.recvfrom(64)
            except TimeoutError:
                continue
            if datos.startswith(b"CARRITO"):
                print(f"ESP32 encontrado por broadcast: {ip}")
                return ip
    finally:
        sock.close()
    return None


class ClienteCarrito:
    """Envía comandos de texto al ESP32. UDP: no espera respuesta."""

    def __init__(self, ip: str, puerto: int = 4210):
        self.destino = (ip, puerto)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def _enviar(self, texto: str) -> None:
        try:
            self._sock.sendto(texto.encode(), self.destino)
        except OSError as e:  # red caída: no detener el programa
            print(f"[red] error enviando '{texto}': {e}")

    def mover(self, direccion: str, velocidad: int) -> None:
        self._enviar(f"{direccion} {int(velocidad)}")

    def alto(self) -> None:
        self._enviar("X 0")

    def servo(self, numero: int, angulo: int) -> None:
        self._enviar(f"{'P' if numero == 1 else 'Q'} {int(angulo)}")

    def cerrar(self) -> None:
        for _ in range(3):  # por si se pierde algún paquete
            self.alto()
        self._sock.close()
