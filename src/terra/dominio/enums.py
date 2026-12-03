"""Enumeraciones del dominio del Sistema de Reservas TERRA."""

from enum import Enum


class EstadoReserva(str, Enum):
    """Estados válidos del ciclo de vida de una reserva."""

    BORRADOR = "BORRADOR"
    CONFIRMADA = "CONFIRMADA"
    CUMPLIDA = "CUMPLIDA"
    RECONCILIADA = "RECONCILIADA"
    CANCELADA_INASISTENCIA = "CANCELADA_INASISTENCIA"
    CANCELADA_ADMIN = "CANCELADA_ADMIN"
