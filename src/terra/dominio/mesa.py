"""Entidades espaciales del restaurante: Mesa y AreaFisica."""

from datetime import datetime
import threading


class Mesa:
    """Representa una mesa física con control atómico de disponibilidad por franja."""

    def __init__(
        self,
        numero_mesa: int,
        capacidad_minima: int,
        capacidad_maxima: int,
        estado_operativo: str = "DISPONIBLE",
    ) -> None:
        self.numero_mesa = numero_mesa
        self.capacidad_minima = capacidad_minima
        self.capacidad_maxima = capacidad_maxima
        self.estado_operativo = estado_operativo
        self._franjas_ocupadas: set[datetime] = set()
        self._lock = threading.RLock()

    def esta_disponible(self, fecha_hora: datetime, personas: int) -> bool:
        """Verifica operatividad, aforo válido y ausencia de ocupación en `fecha_hora`."""
        with self._lock:
            if self.estado_operativo != "DISPONIBLE":
                return False
            if personas <= 0 or not (self.capacidad_minima <= personas <= self.capacidad_maxima):
                return False
            return fecha_hora not in self._franjas_ocupadas

    def reservar(
        self,
        fecha_hora: datetime | None = None,
        personas: int | None = None,
    ) -> None:
        """Reserva atómicamente la mesa evitando sobreventa bajo concurrencia (RF02, RNF01)."""
        with self._lock:
            if fecha_hora is not None and personas is not None:
                if not self.esta_disponible(fecha_hora, personas):
                    raise ValueError(
                        f"Mesa {self.numero_mesa} no disponible o fuera de aforo para {personas} personas"
                    )
                self._franjas_ocupadas.add(fecha_hora)
                return
            if fecha_hora is not None:
                if self.estado_operativo != "DISPONIBLE" or fecha_hora in self._franjas_ocupadas:
                    raise ValueError(f"Mesa {self.numero_mesa} no disponible en {fecha_hora}")
                self._franjas_ocupadas.add(fecha_hora)
                return
            self.estado_operativo = "RESERVADA"

    def ocupar(self, fecha_hora: datetime | None = None) -> None:
        """Marca la mesa como ocupada en la franja indicada."""
        with self._lock:
            if fecha_hora is not None:
                self._franjas_ocupadas.add(fecha_hora)
            else:
                self.estado_operativo = "OCUPADA"

    def liberar(self, fecha_hora: datetime | None = None) -> None:
        """Libera la mesa para la franja indicada."""
        with self._lock:
            if fecha_hora is not None:
                self._franjas_ocupadas.discard(fecha_hora)
            else:
                self.estado_operativo = "DISPONIBLE"


class AreaFisica:
    """Agrupa mesas de una zona del restaurante para consulta de disponibilidad."""

    def __init__(
        self,
        id_area: str,
        nombre_area: str,
        mesas: list[Mesa] | None = None,
    ) -> None:
        self.id_area = id_area
        self.nombre_area = nombre_area
        self.mesas: list[Mesa] = list(mesas) if mesas is not None else []

    def buscar_mesa_adecuada(self, fecha_hora: datetime, personas: int) -> Mesa | None:
        """Retorna la primera mesa disponible con aforo compatible o None."""
        for mesa in self.mesas:
            if mesa.esta_disponible(fecha_hora, personas):
                return mesa
        return None
