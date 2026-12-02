"""Sesión 03 — Pruebas de caja negra (particiones y valores límite) para CU03-TERRA.

Cobertura de la sesión (serie CP11):
- CP11: Particiones y bordes del límite de penalizaciones en 6 meses (RF01).
- CP11.1: Particiones y bordes de cantidad de personas, grupo grande y aforo máximo (RF02, RF04).

Contrato base:
- Regla de Pressman: una sola entrada inválida por escenario, sin casos redundantes.
- Firmas en snake_case y reloj inyectado `ahora: datetime` (fixtures `fecha_base` y `correo_exitoso`).
- Fase TDD en ROJO: `src/terra/` permanece vacío.
"""

from datetime import datetime, timedelta
import pytest

from terra.controladores.reserva_controller import ReservaController
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import Mesa
from terra.dominio.politica import PoliticaDeReserva
from terra.dominio.strike import Strike


def _crear_strikes_activos(cantidad: int, ahora: datetime) -> list[Strike]:
    """Construye strikes vigentes dentro de los últimos 6 meses respecto a `ahora`."""
    return [
        Strike(
            id_strike=f"STR-S03-{indice + 1}",
            fecha_hora=ahora - timedelta(days=30 * (indice + 1)),
            motivo="Inasistencia",
            vigente=True,
            fecha_vencimiento=ahora + timedelta(days=180 - 30 * (indice + 1)),
        )
        for indice in range(cantidad)
    ]


@pytest.mark.parametrize(
    ("cantidad_strikes", "debe_confirmar"),
    [
        # Partición válida base (0 strikes -> confirma)
        (0, True),
        # Borde superior válido RF01 (2 strikes activos -> confirma)
        (2, True),
        # Borde inferior inválido RF01 (3 strikes activos -> rechaza)
        (3, False),
    ],
)
def test_cp11_particiones_y_limites_penalizaciones(
    cantidad_strikes: int,
    debe_confirmar: bool,
    fecha_base: datetime,
    correo_exitoso,
) -> None:
    """CP11 — Particiones y valores límite de penalizaciones en 6 meses (RF01)."""
    # 1. Preparación
    ahora = fecha_base
    fecha_hora_reserva = fecha_base + timedelta(days=1)
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    mesa = Mesa(
        numero_mesa=1,
        capacidad_minima=1,
        capacidad_maxima=8,
        estado_operativo="DISPONIBLE",
    )
    cliente = Cliente(
        id_cliente="CLI-S03-01",
        nombre_completo="Laura Ríos",
        telefono="+57 310 555 1122",
        correo_electronico="laura.rios@correo.com",
        strikes=_crear_strikes_activos(cantidad_strikes, ahora),
    )

    # 2. Llamada y 3. Aserción
    if debe_confirmar:
        reserva = reserva_controller.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa,
            fecha_hora=fecha_hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=ahora,
        )
        assert reserva.estado == EstadoReserva.CONFIRMADA
    else:
        with pytest.raises(ValueError):
            reserva_controller.crear_reserva_rapida(
                cliente=cliente,
                mesa=mesa,
                fecha_hora=fecha_hora_reserva,
                personas=4,
                acepta_politica=True,
                ahora=ahora,
            )


@pytest.mark.parametrize(
    ("cantidad_personas", "debe_confirmar", "tolerancia_esperada"),
    [
        # Lineamiento Sommerville / borde inferior inválido (0 personas -> rechaza)
        (0, False, None),
        # Borde superior grupo estándar RF04 (5 personas -> confirma con 15 min)
        (5, True, 15),
        # Borde inferior grupo grande RF04 (6 personas -> confirma con 20 min)
        (6, True, 20),
        # Borde superior válido RF02 (8 personas, capacidad máxima -> confirma con 20 min)
        (8, True, 20),
        # Borde superior inválido RF02 (9 personas, excede capacidad máxima -> rechaza)
        (9, False, None),
    ],
)
def test_cp11_1_particiones_y_limites_aforo_y_grupo_grande(
    cantidad_personas: int,
    debe_confirmar: bool,
    tolerancia_esperada: int | None,
    fecha_base: datetime,
    correo_exitoso,
) -> None:
    """CP11.1 — Particiones y valores límite de aforo y umbral de grupo grande (RF02, RF04)."""
    # 1. Preparación
    ahora = fecha_base
    fecha_hora_reserva = fecha_base + timedelta(days=1)
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    mesa = Mesa(
        numero_mesa=1,
        capacidad_minima=1,
        capacidad_maxima=8,
        estado_operativo="DISPONIBLE",
    )
    cliente = Cliente(
        id_cliente="CLI-S03-02",
        nombre_completo="Mateo Castaño",
        telefono="+57 320 777 3344",
        correo_electronico="mateo.castano@correo.com",
        strikes=[],
    )

    # 2. Llamada y 3. Aserción
    if debe_confirmar:
        reserva = reserva_controller.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa,
            fecha_hora=fecha_hora_reserva,
            personas=cantidad_personas,
            acepta_politica=True,
            ahora=ahora,
        )
        assert reserva.estado == EstadoReserva.CONFIRMADA
        assert reserva.tolerancia_minutos == tolerancia_esperada
    else:
        with pytest.raises(ValueError):
            reserva_controller.crear_reserva_rapida(
                cliente=cliente,
                mesa=mesa,
                fecha_hora=fecha_hora_reserva,
                personas=cantidad_personas,
                acepta_politica=True,
                ahora=ahora,
            )