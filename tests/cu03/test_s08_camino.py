"""Sesión 08 (Parte B) — Pruebas de caja blanca (camino básico y V(G)) para CU03-TERRA.

Cobertura de la sesión (serie CP16):
- CP16: Conjunto básico de 5 caminos independientes en las decisiones de admisión de
  `crear_reserva_rapida` (V(G) = 5; RF01, RF02, RF07, RF08).
- CP16.1: Conjunto básico de 3 caminos independientes en la condición compuesta de aforo de mesa
  (`capacidad_minima <= personas <= capacidad_maxima`; V(G) = 3; RF02).

Contrato base:
- Cada condición simple se evalúa por su lado verdadero y falso.
- Las salidas esperadas salen de los requerimientos (no del código).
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


def _crear_strikes(cantidad: int, ahora: datetime) -> list[Strike]:
    """Crea strikes vigentes en los últimos 6 meses respecto a `ahora`."""
    return [
        Strike(
            id_strike=f"STR-S08-{indice + 1}",
            fecha_hora=ahora - timedelta(days=20 * (indice + 1)),
            motivo="Inasistencia",
            vigente=True,
            fecha_vencimiento=ahora + timedelta(days=160 - 20 * (indice + 1)),
        )
        for indice in range(cantidad)
    ]


@pytest.mark.parametrize(
    (
        "acepta_politica",
        "strikes_cliente",
        "mesa_ocupada_por_otro",
        "reserva_paralela_previa",
        "debe_confirmar",
    ),
    [
        # Camino C1 (1, 2, 3, 11): P1 verdadera (no acepta política -> rechaza, RF07)
        (False, 0, False, False, False),
        # Camino C2 (1, 2, 4, 5, 11): P1 falsa, P2 verdadera (3 strikes activos -> rechaza, RF01)
        (True, 3, False, False, False),
        # Camino C3 (1, 2, 4, 6, 7, 11): P1-P2 falsas, P3 verdadera (mesa ocupada -> rechaza, RF02)
        (True, 0, True, False, False),
        # Camino C4 (1, 2, 4, 6, 8, 9, 11): P1-P3 falsas, P4 verdadera (paralela con 1 strike -> rechaza, RF02)
        (True, 1, False, True, False),
        # Camino C5 (1, 2, 4, 6, 8, 10, 11): P1-P4 falsas (todas las validaciones pasan -> confirma, RF02/RF08)
        (True, 0, False, False, True),
    ],
)
def test_cp16_camino_basico_admision_reserva_rapida_vg_5(
    acepta_politica: bool,
    strikes_cliente: int,
    mesa_ocupada_por_otro: bool,
    reserva_paralela_previa: bool,
    debe_confirmar: bool,
    fecha_base: datetime,
    correo_exitoso,
) -> None:
    """CP16 — Conjunto básico de 5 caminos independientes (V(G) = 5) en admisión de CU03."""
    # 1. Preparación
    ahora = fecha_base
    fecha_hora_reserva = fecha_base + timedelta(days=6)
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    mesa_objetivo = Mesa(
        numero_mesa=1,
        capacidad_minima=2,
        capacidad_maxima=6,
        estado_operativo="DISPONIBLE",
    )
    mesa_previa = Mesa(
        numero_mesa=2,
        capacidad_minima=2,
        capacidad_maxima=6,
        estado_operativo="DISPONIBLE",
    )
    cliente = Cliente(
        id_cliente="CLI-S08-01",
        nombre_completo="Daniela Ospina",
        telefono="+57 313 444 5566",
        correo_electronico="daniela.ospina@correo.com",
        strikes=_crear_strikes(strikes_cliente, ahora),
    )

    if mesa_ocupada_por_otro:
        otro_cliente = Cliente(
            id_cliente="CLI-S08-OTRO",
            nombre_completo="Esteban Vargas",
            telefono="+57 319 000 1122",
            correo_electronico="esteban.vargas@correo.com",
            strikes=[],
        )
        reserva_controller.crear_reserva_rapida(
            cliente=otro_cliente,
            mesa=mesa_objetivo,
            fecha_hora=fecha_hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=ahora,
        )

    if reserva_paralela_previa:
        reserva_controller.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa_previa,
            fecha_hora=fecha_hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=ahora,
        )

    # 2. Llamada y 3. Aserción
    if debe_confirmar:
        reserva = reserva_controller.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa_objetivo,
            fecha_hora=fecha_hora_reserva,
            personas=4,
            acepta_politica=acepta_politica,
            ahora=ahora,
        )
        assert reserva.estado == EstadoReserva.CONFIRMADA
    else:
        with pytest.raises(ValueError):
            reserva_controller.crear_reserva_rapida(
                cliente=cliente,
                mesa=mesa_objetivo,
                fecha_hora=fecha_hora_reserva,
                personas=4,
                acepta_politica=acepta_politica,
                ahora=ahora,
            )


@pytest.mark.parametrize(
    ("cantidad_personas", "debe_confirmar"),
    [
        # Camino C1 (1, 2, 3, 7): P1 verdadera (personas < capacidad mínima de 2 -> rechaza, RF02)
        (1, False),
        # Camino C2 (1, 2, 4, 5, 7): P1 falsa, P2 verdadera (personas > capacidad máxima de 6 -> rechaza, RF02)
        (7, False),
        # Camino C3 (1, 2, 4, 6, 7): P1 falsa, P2 falsa (4 personas dentro de 2..6 -> confirma, RF02)
        (4, True),
    ],
)
def test_cp16_1_camino_basico_condicion_compuesta_aforo_vg_3(
    cantidad_personas: int,
    debe_confirmar: bool,
    fecha_base: datetime,
    correo_exitoso,
) -> None:
    """CP16.1 — Condición compuesta de aforo (2 predicados simples -> V(G) = 3; RF02)."""
    # 1. Preparación
    ahora = fecha_base
    fecha_hora_reserva = fecha_base + timedelta(days=6)
    politica = PoliticaDeReserva()
    reserva_controller = ReservaController(
        politica=politica,
        servicio_correo=correo_exitoso,
    )
    mesa = Mesa(
        numero_mesa=3,
        capacidad_minima=2,
        capacidad_maxima=6,
        estado_operativo="DISPONIBLE",
    )
    cliente = Cliente(
        id_cliente="CLI-S08-02",
        nombre_completo="Sofía Londoño",
        telefono="+57 317 666 7788",
        correo_electronico="sofia.londono@correo.com",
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