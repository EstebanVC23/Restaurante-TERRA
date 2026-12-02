"""Sesión 08 — Prueba del Camino Básico (Caja Blanca y Complejidad Ciclomática) para CU01-TERRA.

Cubre el conjunto básico de caminos linealmente independientes (Pressman):
- CP8.1 (`procesar_check_in`, V(G) = 4): 4 caminos básicos cubriendo estado previo,
  tamaño de grupo (RF03 vs RF04) y vencimiento de tolerancia (RF03, RF04, RF06).
- CP8.2 (`reconciliar_asistencia`, V(G) = 5): 5 caminos básicos separando la condición
  compuesta de elegibilidad (estado y ventana de 15 min), disponibilidad de mesa y
  resiliencia ante falla de ServicioCorreo (RF06, RF10, RF13, RNF05).
"""

from datetime import datetime, timedelta

from terra.controladores.recepcion_controller import RecepcionController
from terra.controladores.reserva_controller import ReservaController
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import Mesa
from terra.dominio.politica import PoliticaDeReserva


class TestCP81CaminoBasicoCheckIn:
    """CP8.1 — Conjunto básico de V(G) = 4 caminos para `RecepcionController.procesar_check_in`."""

    def test_cp8_1_camino_1_reserva_no_confirmada_rechaza_check_in(
        self,
        fecha_base: datetime,
        correo_exitoso,
    ) -> None:
        """Camino 1 (P1=F): Reserva ya cancelada administrativamente no admite check-in (RF03, RF11)."""
        # 1. Preparación
        politica = PoliticaDeReserva()
        hora_reserva = fecha_base + timedelta(hours=2)
        mesa = Mesa(numero_mesa=1, capacidad_minima=1, capacidad_maxima=4, estado_operativo="DISPONIBLE")
        cliente = Cliente("CLI-811", "Camino Uno", "3008110001", "c1@terra.test")

        reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)
        recepcion_ctrl = RecepcionController(politica=politica, servicio_correo=correo_exitoso)

        reserva = reserva_ctrl.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa,
            fecha_hora=hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=fecha_base,
        )
        recepcion_ctrl.cancelar_admin(
            reserva=reserva,
            motivo="Cancelación previa al check-in",
            ahora=hora_reserva - timedelta(minutes=10),
        )
        auditorias_previas = len(reserva.auditorias)

        # 2. Llamada
        resultado = recepcion_ctrl.procesar_check_in(
            reserva=reserva,
            ahora=hora_reserva + timedelta(minutes=5),
        )

        # 3. Aserción
        assert resultado is False
        assert reserva.estado == EstadoReserva.CANCELADA_ADMIN
        assert mesa.esta_disponible(hora_reserva, 4) is True
        assert cliente.contar_strikes_activos(hora_reserva + timedelta(minutes=5)) == 0
        assert len(reserva.auditorias) == auditorias_previas

    def test_cp8_1_camino_2_grupo_estandar_dentro_de_tolerancia(
        self,
        fecha_base: datetime,
        correo_exitoso,
    ) -> None:
        """Camino 2 (P1=T, P2=F, P3=F): Grupo estándar (< 6) llega en <= 15 min -> CUMPLIDA (RF03, RF06)."""
        # 1. Preparación
        politica = PoliticaDeReserva()
        hora_reserva = fecha_base + timedelta(hours=2)
        hora_llegada = hora_reserva + timedelta(minutes=10)
        mesa = Mesa(numero_mesa=2, capacidad_minima=1, capacidad_maxima=4, estado_operativo="DISPONIBLE")
        cliente = Cliente("CLI-812", "Camino Dos", "3008110002", "c2@terra.test")

        reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)
        recepcion_ctrl = RecepcionController(politica=politica, servicio_correo=correo_exitoso)

        reserva = reserva_ctrl.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa,
            fecha_hora=hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=fecha_base,
        )
        auditorias_previas = len(reserva.auditorias)

        # 2. Llamada
        resultado = recepcion_ctrl.procesar_check_in(reserva=reserva, ahora=hora_llegada)

        # 3. Aserción
        assert resultado is True
        assert reserva.estado == EstadoReserva.CUMPLIDA
        assert mesa.esta_disponible(hora_reserva, 4) is False
        assert cliente.contar_strikes_activos(hora_llegada) == 0
        assert len(reserva.auditorias) == auditorias_previas + 1

    def test_cp8_1_camino_3_grupo_estandar_supera_tolerancia(
        self,
        fecha_base: datetime,
        correo_exitoso,
    ) -> None:
        """Camino 3 (P1=T, P2=F, P3=T): Grupo estándar (< 6) llega > 15 min -> inasistencia + 1 strike (RF03, RF06)."""
        # 1. Preparación
        politica = PoliticaDeReserva()
        hora_reserva = fecha_base + timedelta(hours=2)
        hora_llegada = hora_reserva + timedelta(minutes=16)
        mesa = Mesa(numero_mesa=3, capacidad_minima=1, capacidad_maxima=4, estado_operativo="DISPONIBLE")
        cliente = Cliente("CLI-813", "Camino Tres", "3008110003", "c3@terra.test")

        reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)
        recepcion_ctrl = RecepcionController(politica=politica, servicio_correo=correo_exitoso)

        reserva = reserva_ctrl.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa,
            fecha_hora=hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=fecha_base,
        )
        auditorias_previas = len(reserva.auditorias)

        # 2. Llamada
        resultado = recepcion_ctrl.procesar_check_in(reserva=reserva, ahora=hora_llegada)

        # 3. Aserción
        assert resultado is False
        assert reserva.estado == EstadoReserva.CANCELADA_INASISTENCIA
        assert mesa.esta_disponible(hora_reserva, 4) is True
        assert cliente.contar_strikes_activos(hora_llegada) == 1
        assert len(reserva.auditorias) == auditorias_previas + 1

    def test_cp8_1_camino_4_grupo_grande_dentro_de_tolerancia_extendida(
        self,
        fecha_base: datetime,
        correo_exitoso,
    ) -> None:
        """Camino 4 (P1=T, P2=T, P3=F): Grupo grande (>= 6) llega a los 18 min (<= 20 min) -> CUMPLIDA (RF04, RF06)."""
        # 1. Preparación
        politica = PoliticaDeReserva()
        hora_reserva = fecha_base + timedelta(hours=2)
        hora_llegada = hora_reserva + timedelta(minutes=18)
        mesa = Mesa(numero_mesa=4, capacidad_minima=4, capacidad_maxima=8, estado_operativo="DISPONIBLE")
        cliente = Cliente("CLI-814", "Camino Cuatro", "3008110004", "c4@terra.test")

        reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)
        recepcion_ctrl = RecepcionController(politica=politica, servicio_correo=correo_exitoso)

        reserva = reserva_ctrl.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa,
            fecha_hora=hora_reserva,
            personas=6,
            acepta_politica=True,
            ahora=fecha_base,
        )
        auditorias_previas = len(reserva.auditorias)

        # 2. Llamada
        resultado = recepcion_ctrl.procesar_check_in(reserva=reserva, ahora=hora_llegada)

        # 3. Aserción
        assert resultado is True
        assert reserva.estado == EstadoReserva.CUMPLIDA
        assert mesa.esta_disponible(hora_reserva, 6) is False
        assert cliente.contar_strikes_activos(hora_llegada) == 0
        assert len(reserva.auditorias) == auditorias_previas + 1


class TestCP82CaminoBasicoReconciliacion:
    """CP8.2 — Conjunto básico de V(G) = 5 caminos para `RecepcionController.reconciliar_asistencia`."""

    def test_cp8_2_camino_1_estado_no_es_cancelada_inasistencia(
        self,
        fecha_base: datetime,
        correo_exitoso,
    ) -> None:
        """Camino 1 (P1=F): Reserva en estado CONFIRMADA no puede reconciliarse (RF10)."""
        # 1. Preparación
        politica = PoliticaDeReserva()
        hora_reserva = fecha_base + timedelta(hours=2)
        mesa = Mesa(numero_mesa=11, capacidad_minima=1, capacidad_maxima=4, estado_operativo="DISPONIBLE")
        cliente = Cliente("CLI-821", "Reconcilia Uno", "3008210001", "r1@terra.test")

        reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)
        recepcion_ctrl = RecepcionController(politica=politica, servicio_correo=correo_exitoso)

        reserva = reserva_ctrl.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa,
            fecha_hora=hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=fecha_base,
        )
        auditorias_previas = len(reserva.auditorias)

        # 2. Llamada
        resultado = recepcion_ctrl.reconciliar_asistencia(
            reserva=reserva,
            motivo_demora="Intento sobre reserva aún confirmada",
            ahora=hora_reserva + timedelta(minutes=5),
        )

        # 3. Aserción
        assert resultado is False
        assert reserva.estado == EstadoReserva.CONFIRMADA
        assert cliente.contar_strikes_activos(hora_reserva + timedelta(minutes=5)) == 0
        assert len(reserva.auditorias) == auditorias_previas

    def test_cp8_2_camino_2_fuera_de_ventana_de_15_minutos(
        self,
        fecha_base: datetime,
        correo_exitoso,
    ) -> None:
        """Camino 2 (P1=T, P2=F): Pasados 15 min desde vencimiento se prohíbe reconciliar (RF13)."""
        # 1. Preparación
        politica = PoliticaDeReserva()
        hora_reserva = fecha_base + timedelta(hours=2)
        hora_vencimiento = hora_reserva + timedelta(minutes=16)
        hora_fuera_ventana = hora_vencimiento + timedelta(minutes=16)
        mesa = Mesa(numero_mesa=12, capacidad_minima=1, capacidad_maxima=4, estado_operativo="DISPONIBLE")
        cliente = Cliente("CLI-822", "Reconcilia Dos", "3008210002", "r2@terra.test")

        reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)
        recepcion_ctrl = RecepcionController(politica=politica, servicio_correo=correo_exitoso)

        reserva = reserva_ctrl.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa,
            fecha_hora=hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=fecha_base,
        )
        assert recepcion_ctrl.procesar_check_in(reserva=reserva, ahora=hora_vencimiento) is False

        # 2. Llamada
        resultado = recepcion_ctrl.reconciliar_asistencia(
            reserva=reserva,
            motivo_demora="Llegada tras cierre de ventana",
            ahora=hora_fuera_ventana,
        )

        # 3. Aserción
        assert resultado is False
        assert reserva.estado == EstadoReserva.CANCELADA_INASISTENCIA
        assert mesa.esta_disponible(hora_reserva, 4) is True
        assert cliente.contar_strikes_activos(hora_fuera_ventana) == 1

    def test_cp8_2_camino_3_en_ventana_pero_mesa_ya_ocupada_por_otro_cliente(
        self,
        fecha_base: datetime,
        correo_exitoso,
    ) -> None:
        """Camino 3 (P1=T, P2=T, P3=F): En ventana de 15 min pero mesa ya reasignada -> rechaza (RF10)."""
        # 1. Preparación
        politica = PoliticaDeReserva()
        hora_reserva = fecha_base + timedelta(hours=2)
        hora_vencimiento = hora_reserva + timedelta(minutes=16)
        hora_reconciliacion = hora_reserva + timedelta(minutes=25)
        mesa = Mesa(numero_mesa=13, capacidad_minima=1, capacidad_maxima=4, estado_operativo="DISPONIBLE")
        cliente_original = Cliente("CLI-823A", "Reconcilia Tres", "3008210003", "r3a@terra.test")
        cliente_nuevo = Cliente("CLI-823B", "Cliente Ocupante", "3008210033", "r3b@terra.test")

        reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)
        recepcion_ctrl = RecepcionController(politica=politica, servicio_correo=correo_exitoso)

        reserva = reserva_ctrl.crear_reserva_rapida(
            cliente=cliente_original,
            mesa=mesa,
            fecha_hora=hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=fecha_base,
        )
        assert recepcion_ctrl.procesar_check_in(reserva=reserva, ahora=hora_vencimiento) is False
        assert mesa.esta_disponible(hora_reserva, 4) is True

        # Otro cliente ocupa la mesa recién liberada antes de la reconciliación
        reserva_ctrl.crear_reserva_rapida(
            cliente=cliente_nuevo,
            mesa=mesa,
            fecha_hora=hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=hora_vencimiento + timedelta(minutes=2),
        )
        assert mesa.esta_disponible(hora_reserva, 4) is False

        # 2. Llamada
        resultado = recepcion_ctrl.reconciliar_asistencia(
            reserva=reserva,
            motivo_demora="Mesa ya asignada a otro cliente",
            ahora=hora_reconciliacion,
        )

        # 3. Aserción
        assert resultado is False
        assert reserva.estado == EstadoReserva.CANCELADA_INASISTENCIA
        assert cliente_original.contar_strikes_activos(hora_reconciliacion) == 1

    def test_cp8_2_camino_4_reconciliacion_exitosa_con_correo_operativo(
        self,
        fecha_base: datetime,
        correo_exitoso,
    ) -> None:
        """Camino 4 (P1=T, P2=T, P3=T, P4=F): Reconcilia en ventana, reocupa mesa y revierte strike (RF10, RF06)."""
        # 1. Preparación
        politica = PoliticaDeReserva()
        hora_reserva = fecha_base + timedelta(hours=2)
        hora_vencimiento = hora_reserva + timedelta(minutes=16)
        hora_reconciliacion = hora_reserva + timedelta(minutes=25)
        mesa = Mesa(numero_mesa=14, capacidad_minima=1, capacidad_maxima=4, estado_operativo="DISPONIBLE")
        cliente = Cliente("CLI-824", "Reconcilia Cuatro", "3008210004", "r4@terra.test")

        reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_exitoso)
        recepcion_ctrl = RecepcionController(politica=politica, servicio_correo=correo_exitoso)

        reserva = reserva_ctrl.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa,
            fecha_hora=hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=fecha_base,
        )
        assert recepcion_ctrl.procesar_check_in(reserva=reserva, ahora=hora_vencimiento) is False
        auditorias_previas = len(reserva.auditorias)
        motivo = "Demora en parqueadero"

        # 2. Llamada
        resultado = recepcion_ctrl.reconciliar_asistencia(
            reserva=reserva,
            motivo_demora=motivo,
            ahora=hora_reconciliacion,
        )

        # 3. Aserción
        assert resultado is True
        assert reserva.estado == EstadoReserva.RECONCILIADA
        assert mesa.esta_disponible(hora_reserva, 4) is False
        assert cliente.contar_strikes_activos(hora_reconciliacion) == 0
        assert len(reserva.auditorias) == auditorias_previas + 1
        assert reserva.auditorias[-1].motivo == motivo

    def test_cp8_2_camino_5_reconciliacion_exitosa_con_falla_de_correo(
        self,
        fecha_base: datetime,
        correo_caido,
    ) -> None:
        """Camino 5 (P1=T, P2=T, P3=T, P4=T): Falla de correo no aborta ni corrompe reconciliación (RF10, RF06, RNF05)."""
        # 1. Preparación
        politica = PoliticaDeReserva()
        hora_reserva = fecha_base + timedelta(hours=2)
        hora_vencimiento = hora_reserva + timedelta(minutes=16)
        hora_reconciliacion = hora_reserva + timedelta(minutes=25)
        mesa = Mesa(numero_mesa=15, capacidad_minima=1, capacidad_maxima=4, estado_operativo="DISPONIBLE")
        cliente = Cliente("CLI-825", "Reconcilia Cinco", "3008210005", "r5@terra.test")

        reserva_ctrl = ReservaController(politica=politica, servicio_correo=correo_caido)
        recepcion_ctrl = RecepcionController(politica=politica, servicio_correo=correo_caido)

        reserva = reserva_ctrl.crear_reserva_rapida(
            cliente=cliente,
            mesa=mesa,
            fecha_hora=hora_reserva,
            personas=4,
            acepta_politica=True,
            ahora=fecha_base,
        )
        assert recepcion_ctrl.procesar_check_in(reserva=reserva, ahora=hora_vencimiento) is False
        auditorias_previas = len(reserva.auditorias)
        motivo = "Retraso por lluvia con correo caído"

        # 2. Llamada
        resultado = recepcion_ctrl.reconciliar_asistencia(
            reserva=reserva,
            motivo_demora=motivo,
            ahora=hora_reconciliacion,
        )

        # 3. Aserción
        assert resultado is True
        assert reserva.estado == EstadoReserva.RECONCILIADA
        assert mesa.esta_disponible(hora_reserva, 4) is False
        assert cliente.contar_strikes_activos(hora_reconciliacion) == 0
        assert len(reserva.auditorias) == auditorias_previas + 1
        assert reserva.auditorias[-1].motivo == motivo