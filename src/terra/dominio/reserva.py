"""Entidad central Reserva con ciclo de vida, UUID v4 y auditoría."""

from __future__ import annotations

from datetime import datetime, timedelta
import threading
from typing import TYPE_CHECKING
from uuid import uuid4

from terra.dominio.auditoria import RegistroAuditoria
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import Mesa
from terra.dominio.politica import PoliticaDeReserva

if TYPE_CHECKING:
    from terra.dominio.cliente import Cliente
    from terra.dominio.strike import Strike


class Reserva:
    """Representa una reserva de mesa y encapsula sus transiciones de estado."""

    _registro_lock = threading.RLock()
    _registro_global: list[Reserva] = []

    def __init__(
        self,
        uuid: str,
        fecha_hora: datetime,
        cantidad_personas: int,
        estado: EstadoReserva,
        fecha_hora_creacion: datetime,
        tolerancia_minutos: int,
        politica_aceptada: bool,
        mesa: Mesa,
        auditorias: list[RegistroAuditoria] | None = None,
        cliente: Cliente | None = None,
        politica: PoliticaDeReserva | None = None,
    ) -> None:
        self.uuid = uuid
        self.fecha_hora = fecha_hora
        self.cantidad_personas = cantidad_personas
        self.estado = estado
        self.fecha_hora_creacion = fecha_hora_creacion
        self.tolerancia_minutos = tolerancia_minutos
        self.politica_aceptada = politica_aceptada
        self.mesa = mesa
        self.auditorias: list[RegistroAuditoria] = list(auditorias) if auditorias is not None else []
        self.cliente = cliente
        self._politica = politica or PoliticaDeReserva()
        self._strike_asociado: Strike | None = None

    @classmethod
    def registrar_en_repositorio(cls, reserva: Reserva) -> None:
        """Almacena una reserva en el registro global en memoria de forma segura."""
        with cls._registro_lock:
            if reserva not in cls._registro_global:
                cls._registro_global.append(reserva)

    @classmethod
    def obtener_registro_global(cls) -> list[Reserva]:
        """Retorna una copia del registro global de reservas."""
        with cls._registro_lock:
            return list(cls._registro_global)

    @property
    def fecha_hora_vencimiento(self) -> datetime:
        """Instante exacto en que vence la tolerancia de llegada."""
        return self.fecha_hora + timedelta(minutes=self.tolerancia_minutos)

    def generar_uuid(self) -> str:
        """Genera un identificador UUID v4 inalterable si aún no existe (RF08)."""
        if not self.uuid:
            self.uuid = str(uuid4())
        return self.uuid

    def registrar_auditoria(
        self,
        tipo: str,
        motivo: str,
        detalle: str,
        ahora: datetime,
    ) -> RegistroAuditoria:
        """Crea y añade un RegistroAuditoria inalterable a la reserva (RF06)."""
        registro = RegistroAuditoria(
            uuid_reserva=self.uuid,
            fecha_hora=ahora,
            tipo_operacion=tipo,
            motivo=motivo,
            detalle_cambio=detalle,
        )
        registro.registrar_evento()
        self.auditorias.append(registro)
        return registro

    def confirmar(self, politica_aceptada: bool, ahora: datetime) -> None:
        """Confirma la reserva tras aceptación obligatoria de políticas (RF07, RF08, RF06)."""
        if not politica_aceptada:
            raise ValueError("Debe aceptar explícitamente la política de reservas para confirmar")
        self.generar_uuid()
        self.politica_aceptada = True
        self.estado = EstadoReserva.CONFIRMADA
        self.registrar_auditoria(
            tipo="CONFIRMACION",
            motivo="Reserva confirmada",
            detalle=f"Confirmación en mesa {self.mesa.numero_mesa} para {self.cantidad_personas} personas",
            ahora=ahora,
        )

    def ha_vencido_tolerancia(self, ahora: datetime) -> bool:
        """Indica si `ahora` supera el límite de tolerancia configurado (RF03, RF04)."""
        return ahora > self.fecha_hora_vencimiento

    def registrar_asistencia(self, ahora: datetime) -> bool:
        """Registra check-in puntual pasando a CUMPLIDA y manteniendo ocupada la mesa (RF03)."""
        if self.estado != EstadoReserva.CONFIRMADA or self.ha_vencido_tolerancia(ahora):
            return False
        self.estado = EstadoReserva.CUMPLIDA
        self.mesa.ocupar(self.fecha_hora)
        self.registrar_auditoria(
            tipo="CHECK_IN",
            motivo="Asistencia confirmada en recepción",
            detalle=f"Check-in puntual en mesa {self.mesa.numero_mesa}",
            ahora=ahora,
        )
        return True

    def cancelar_por_inasistencia(self, ahora: datetime) -> None:
        """Cancela por vencimiento de tolerancia, libera mesa y emite strike (RF03, RF06)."""
        if self.estado != EstadoReserva.CONFIRMADA:
            return
        self.estado = EstadoReserva.CANCELADA_INASISTENCIA
        self.mesa.liberar(self.fecha_hora)
        if self.cliente is not None:
            self._strike_asociado = self.cliente.asignar_strike(
                motivo="Inasistencia tras vencimiento de tolerancia",
                politica=self._politica,
                ahora=ahora,
            )
        self.registrar_auditoria(
            tipo="CANCELACION_INASISTENCIA",
            motivo="Inasistencia fuera de tolerancia",
            detalle=f"Mesa {self.mesa.numero_mesa} liberada y strike asignado",
            ahora=ahora,
        )

    def evaluar_reconciliacion(self, ahora: datetime) -> bool:
        """Determina si la reserva cumple estado y ventana de 15 min pos-vencimiento (RF10, RF13)."""
        if self.estado != EstadoReserva.CANCELADA_INASISTENCIA:
            return False
        return self._politica.esta_en_ventana_reconciliacion(self.fecha_hora_vencimiento, ahora)

    def reconciliar(self, motivo_demora: str, ahora: datetime) -> bool:
        """Reconcilia una inasistencia dentro de ventana si la mesa sigue libre (RF10, RF06)."""
        with self.mesa._lock:
            if not self.evaluar_reconciliacion(ahora):
                return False
            if not self.mesa.esta_disponible(self.fecha_hora, self.cantidad_personas):
                return False
            self.mesa.reservar(self.fecha_hora, self.cantidad_personas)

        if self._strike_asociado is not None:
            self._strike_asociado.anular()
        elif self.cliente is not None:
            for strike in reversed(self.cliente.strikes):
                if strike.es_vigente(ahora):
                    strike.anular()
                    break

        self.estado = EstadoReserva.RECONCILIADA
        self.registrar_auditoria(
            tipo="RECONCILIACION",
            motivo=motivo_demora,
            detalle=f"Reconciliación exitosa en mesa {self.mesa.numero_mesa} con reversión de strike",
            ahora=ahora,
        )
        return True

    def cancelar_admin(self, motivo: str, ahora: datetime) -> None:
        """Cancela administrativamente liberando la mesa sin generar strikes (RF11, RF06)."""
        self.estado = EstadoReserva.CANCELADA_ADMIN
        self.mesa.liberar(self.fecha_hora)
        self.registrar_auditoria(
            tipo="CANCELACION_ADMIN",
            motivo=motivo,
            detalle=f"Cancelación administrativa en mesa {self.mesa.numero_mesa} sin strike",
            ahora=ahora,
        )
