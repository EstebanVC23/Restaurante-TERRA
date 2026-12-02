"""Sesión 01 — Casos de prueba base para CU03-TERRA (Diligenciar reserva rápida).

Cobertura de la sesión (serie CP9):
- CP9: Prueba de validación del flujo principal completo (RF02, RF04, RF06, RF07, RF08, CU06, CU07).
- CP9.1: Prueba de defectos sobre la restricción crítica de penalizaciones (RF01, RF02).

Contrato base:
- Firmas en snake_case y reloj inyectado `ahora: datetime` (sin `datetime.now()`).
- Uso exclusivo de fixtures existentes en `tests/conftest.py` (`fecha_base`, `correo_exitoso`).
- Sin mocks de clases internas de `terra.dominio` ni `terra.controladores`.
- Fase TDD en ROJO: `src/terra/` permanece vacío.
"""

from datetime import datetime, timedelta
from uuid import UUID
import pytest

from terra.controladores.reserva_controller import ReservaController
from terra.dominio.auditoria import RegistroAuditoria
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva
from terra.dominio.reserva import Reserva
from terra.dominio.strike import Strike


def test_cp9_diligenciar_reserva_rapida_flujo_principal_exitoso(
    fecha_base: datetime,
    correo_exitoso,
) -> None:
    """CP9 — Flujo principal completo de CU03-TERRA (prueba de validación).

    Verifica RF02 (disponibilidad atómica), RF04 (tolerancia 15 min para < 6 personas),
    RF06 (auditoría inalterable), RF07 (aceptación explícita de política) y RF08 (UUID v4).
    """
    # 1. Preparación
    ahora = fecha_base
    fecha_hora_reserva = fecha_base + timedelta(days=1)
    cantidad_personas = 4  # Grupo estándar (< 6 personas -> 15 min de tolerancia)
    acepta_politica = True

    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    mesa = Mesa(
        numero_mesa=1,
        capacidad_minima=2,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(
        id_area="AREA-01",
        nombre_area="Salón principal",
        mesas=[mesa],
    )
    cliente = Cliente(
        id_cliente="CLI-001",
        nombre_completo="María Fernández",
        telefono="+57 300 123 4567",
        correo_electronico="maria.fernandez@correo.com",
        strikes=[],
    )

    # 2. Llamada
    reserva = reserva_controller.crear_reserva_rapida(
        cliente=cliente,
        mesa=mesa,
        fecha_hora=fecha_hora_reserva,
        personas=cantidad_personas,
        acepta_politica=acepta_politica,
        ahora=ahora,
    )

    # 3. Aserción
    assert isinstance(reserva, Reserva)
    assert reserva.estado == EstadoReserva.CONFIRMADA
    assert isinstance(reserva.uuid, str)
    assert UUID(reserva.uuid).version == 4
    assert reserva.tolerancia_minutos == 15
    assert reserva.politica_aceptada is True

    # RF02 / CU06-TERRA: la mesa ya no aparece disponible para esa fecha y hora
    mesas_disponibles = reserva_controller.validar_disponibilidad(
        area=area,
        fecha_hora=fecha_hora_reserva,
        personas=cantidad_personas,
    )
    assert mesa not in mesas_disponibles

    # RF06: auditoría inalterable registrada con el reloj inyectado `ahora`
    assert len(reserva.auditorias) >= 1
    assert all(
        isinstance(registro, RegistroAuditoria) for registro in reserva.auditorias
    )
    assert any(registro.fecha_hora == ahora for registro in reserva.auditorias)


def test_cp9_1_rechaza_reserva_cliente_con_tres_strikes_activos_en_seis_meses(
    fecha_base: datetime,
    correo_exitoso,
) -> None:
    """CP9.1 — Bloqueo por ≥ 3 strikes activos en los últimos 6 meses (prueba de defectos).

    Verifica RF01 (bloqueo por penalizaciones) y RF02 (la mesa permanece libre tras rechazo).
    """
    # 1. Preparación
    ahora = fecha_base  # 2026-12-04 19:00:00
    fecha_hora_reserva = fecha_base + timedelta(days=1)
    cantidad_personas = 4
    acepta_politica = True

    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    mesa = Mesa(
        numero_mesa=1,
        capacidad_minima=2,
        capacidad_maxima=4,
        estado_operativo="DISPONIBLE",
    )
    area = AreaFisica(
        id_area="AREA-01",
        nombre_area="Salón principal",
        mesas=[mesa],
    )
    # 3 strikes emitidos dentro de los últimos 6 meses respecto a `fecha_base`
    strikes_activos = [
        Strike(
            id_strike="STR-001",
            fecha_hora=datetime(2026, 9, 4, 19, 15),
            motivo="Inasistencia",
            vigente=True,
            fecha_vencimiento=datetime(2027, 3, 4, 19, 15),
        ),
        Strike(
            id_strike="STR-002",
            fecha_hora=datetime(2026, 10, 4, 19, 15),
            motivo="Inasistencia",
            vigente=True,
            fecha_vencimiento=datetime(2027, 4, 4, 19, 15),
        ),
        Strike(
            id_strike="STR-003",
            fecha_hora=datetime(2026, 11, 4, 19, 15),
            motivo="Cancelación tardía",
            vigente=True,
            fecha_vencimiento=datetime(2027, 5, 4, 19, 15),
        ),
    ]
    # Sin bandera booleana preconfigurada: Cliente debe evaluar sus strikes reales contra `ahora`
    cliente_bloqueado = Cliente(
        id_cliente="CLI-002",
        nombre_completo="Carlos Gómez",
        telefono="+57 311 987 6543",
        correo_electronico="carlos.gomez@correo.com",
        strikes=strikes_activos,
    )

    # 2. Llamada y 3. Aserción (rechazo de dominio por RF01)
    with pytest.raises(ValueError):
        reserva_controller.crear_reserva_rapida(
            cliente=cliente_bloqueado,
            mesa=mesa,
            fecha_hora=fecha_hora_reserva,
            personas=cantidad_personas,
            acepta_politica=acepta_politica,
            ahora=ahora,
        )

    # RF02: la mesa permanece disponible y el cliente no registra ninguna reserva creada
    mesas_disponibles = reserva_controller.validar_disponibilidad(
        area=area,
        fecha_hora=fecha_hora_reserva,
        personas=cantidad_personas,
    )
    assert mesa in mesas_disponibles
    assert len(cliente_bloqueado.reservas) == 0