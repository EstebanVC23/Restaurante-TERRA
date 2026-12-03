"""Controlador GRASP para el caso de uso CU03-TERRA (Diligenciar reserva rápida)."""

from datetime import datetime

from terra.dominio.cliente import Cliente
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva
from terra.dominio.reserva import Reserva
from terra.servicios.correo import ServicioCorreo


class ReservaController:
    """Coordina la validación de disponibilidad y creación de reservas rápidas."""

    def __init__(
        self,
        politica: PoliticaDeReserva,
        servicio_correo: ServicioCorreo,
    ) -> None:
        self.politica = politica
        self.servicio_correo = servicio_correo

    def validar_disponibilidad(
        self,
        area: AreaFisica,
        fecha_hora: datetime,
        personas: int,
    ) -> list[Mesa]:
        """Retorna las mesas disponibles del área que cumplen con el aforo solicitado (RF02)."""
        return [
            mesa
            for mesa in area.mesas
            if mesa.esta_disponible(fecha_hora, personas)
        ]

    def crear_reserva_rapida(
        self,
        cliente: Cliente,
        mesa: Mesa,
        fecha_hora: datetime,
        personas: int,
        acepta_politica: bool,
        ahora: datetime,
    ) -> Reserva:
        """Ejecuta el flujo de reserva rápida y tolera fallas del servicio de correo (RNF05)."""
        reserva = cliente.crear_reserva(
            fecha_hora=fecha_hora,
            personas=personas,
            mesa=mesa,
            politica=self.politica,
            acepta_politica=acepta_politica,
            ahora=ahora,
        )
        try:
            self.servicio_correo.enviar_confirmacion(reserva)
        except Exception:
            # RNF05: la falla del proveedor externo no aborta ni revierte la reserva ni auditoría
            pass
        return reserva
