"""Controlador GRASP para el caso de uso CU01-TERRA (Asistencia, check-in y reconciliación)."""

from datetime import datetime

from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica
from terra.dominio.politica import PoliticaDeReserva
from terra.dominio.reserva import Reserva
from terra.servicios.correo import ServicioCorreo


class RecepcionController:
    """Coordina búsqueda en recepción, check-in, reconciliación, ajuste y cancelación."""

    def __init__(
        self,
        politica: PoliticaDeReserva,
        servicio_correo: ServicioCorreo,
        reservas: list[Reserva] | None = None,
    ) -> None:
        self.politica = politica
        self.servicio_correo = servicio_correo
        self._reservas_inyectadas = reservas is not None
        self.reservas: list[Reserva] = list(reservas) if reservas is not None else []

    def buscar_reserva(self, criterio: str) -> Reserva | None:
        """Busca una reserva por UUID, teléfono o nombre completo del cliente (RF09)."""
        fuente = (
            self.reservas
            if self._reservas_inyectadas
            else reversed(Reserva.obtener_registro_global())
        )
        for reserva in fuente:
            if reserva.uuid == criterio:
                return reserva
            if reserva.cliente is not None and (
                reserva.cliente.telefono == criterio
                or reserva.cliente.nombre_completo == criterio
            ):
                return reserva
        return None

    def procesar_check_in(self, reserva: Reserva, ahora: datetime) -> bool:
        """Evalúa tolerancia de llegada: confirma asistencia o cancela por inasistencia (RF03, RF04)."""
        if reserva.estado != EstadoReserva.CONFIRMADA:
            return False
        if reserva.ha_vencido_tolerancia(ahora):
            reserva.cancelar_por_inasistencia(ahora)
            return False
        return reserva.registrar_asistencia(ahora)

    def reconciliar_asistencia(
        self,
        reserva: Reserva,
        motivo_demora: str,
        ahora: datetime,
    ) -> bool:
        """Reconcilia reserva vencida dentro de ventana sin abortar ante falla de correo (RF10, RNF05)."""
        exito = reserva.reconciliar(motivo_demora=motivo_demora, ahora=ahora)
        if exito:
            try:
                self.servicio_correo.enviar_notificacion_reconciliacion(reserva)
            except Exception:
                pass
        return exito

    def ajustar_capacidad(
        self,
        reserva: Reserva,
        area: AreaFisica,
        personas_extra: int,
    ) -> bool:
        """Ajusta el cupo de la reserva si la mesa actual o una mayor del área lo soporta (RF14)."""
        if personas_extra <= 0:
            return False
        nueva_cantidad = reserva.cantidad_personas + personas_extra
        if reserva.mesa.capacidad_minima <= nueva_cantidad <= reserva.mesa.capacidad_maxima:
            reserva.cantidad_personas = nueva_cantidad
            return True

        nueva_mesa = area.buscar_mesa_adecuada(reserva.fecha_hora, nueva_cantidad)
        if nueva_mesa is None or nueva_mesa is reserva.mesa:
            return False

        mesa_anterior = reserva.mesa
        nueva_mesa.reservar(reserva.fecha_hora, nueva_cantidad)
        mesa_anterior.liberar(reserva.fecha_hora)
        reserva.mesa = nueva_mesa
        reserva.cantidad_personas = nueva_cantidad
        return True

    def cancelar_admin(
        self,
        reserva: Reserva,
        motivo: str,
        ahora: datetime,
    ) -> None:
        """Cancela administrativamente sin generar strikes (RF11)."""
        reserva.cancelar_admin(motivo=motivo, ahora=ahora)
