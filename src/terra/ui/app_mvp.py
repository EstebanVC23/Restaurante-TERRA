"""Interfaz gráfica orgánica (Tkinter) por roles para el MVP Restaurante TERRA (IS714).

Reglas de arquitectura:
- Toda operación de negocio pasa exclusivamente por `ReservaController` y `RecepcionController`.
- Reloj simulado determinista (`ahora: datetime`, sin `datetime.now()`).
- Vistas separadas por rol: Portal Cliente (CU03 en 3 pasos) y Recepción & Admin (CU01 + Auditoría + Bandeja SMTP).
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from pathlib import Path
import re
import sys
import tkinter as tk
from tkinter import simpledialog, ttk
from typing import Callable

_RAIZ_SRC = Path(__file__).resolve().parents[2]
if str(_RAIZ_SRC) not in sys.path:
    sys.path.insert(0, str(_RAIZ_SRC))

from terra.controladores.recepcion_controller import RecepcionController
from terra.controladores.reserva_controller import ReservaController
from terra.dominio.cliente import Cliente
from terra.dominio.enums import EstadoReserva
from terra.dominio.mesa import AreaFisica, Mesa
from terra.dominio.politica import PoliticaDeReserva
from terra.dominio.reserva import Reserva
from terra.dominio.strike import Strike


PALETA = {
    "crema": "#F7F5F0",
    "blanco": "#FFFFFF",
    "borde": "#E5E0D5",
    "superficie": "#F2EFE9",
    "verde": "#4A7055",
    "verde_hover": "#3B5C45",
    "verde_suave": "#E6F0E8",
    "verde_texto": "#2E5238",
    "falla_suave": "#FCECE9",
    "falla_texto": "#A63D2F",
    "alerta_suave": "#FDF4E3",
    "alerta_texto": "#9A6B20",
    "alerta_borde": "#E7D2A3",
    "texto": "#232B25",
    "secundario": "#6B6860",
}

MESES_ES = (
    "",
    "Enero",
    "Febrero",
    "Marzo",
    "Abril",
    "Mayo",
    "Junio",
    "Julio",
    "Agosto",
    "Septiembre",
    "Octubre",
    "Noviembre",
    "Diciembre",
)

DIAS_SEMANA_ES = ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")


class SelectorCalendario(tk.Toplevel):
    """Calendario modal nativo basado en `calendar.monthcalendar`."""

    def __init__(
        self,
        parent: tk.Misc,
        fecha_inicial: date,
        hoy_simulado: date,
        al_seleccionar: Callable[[date], None],
        titulo: str = "Seleccionar fecha",
    ) -> None:
        super().__init__(parent)
        self.title(titulo)
        self.resizable(False, False)
        self.configure(bg=PALETA["blanco"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self._fecha_seleccionada = fecha_inicial
        self._hoy_simulado = hoy_simulado
        self._al_seleccionar = al_seleccionar
        self._anio = fecha_inicial.year
        self._mes = fecha_inicial.month

        self._marco = tk.Frame(self, bg=PALETA["blanco"], padx=14, pady=12)
        self._marco.pack(fill="both", expand=True)

        # Cabecera de mes/año con flechas < y >
        cabecera = tk.Frame(self._marco, bg=PALETA["blanco"])
        cabecera.pack(fill="x", pady=(0, 8))

        tk.Button(
            cabecera,
            text="<",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            width=3,
            cursor="hand2",
            command=self._mes_anterior,
        ).pack(side="left")

        self._lbl_mes = tk.Label(
            cabecera,
            text="",
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            font=("Georgia", 11, "bold"),
        )
        self._lbl_mes.pack(side="left", expand=True)

        tk.Button(
            cabecera,
            text=">",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            width=3,
            cursor="hand2",
            command=self._mes_siguiente,
        ).pack(side="right")

        self._grid_dias = tk.Frame(self._marco, bg=PALETA["blanco"])
        self._grid_dias.pack()

        pie = tk.Frame(self._marco, bg=PALETA["blanco"], pady=8)
        pie.pack(fill="x")
        tk.Button(
            pie,
            text=f"Hoy (reloj simulado: {self._hoy_simulado:%Y-%m-%d})",
            bg=PALETA["verde_suave"],
            fg=PALETA["verde_texto"],
            activebackground=PALETA["borde"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
            command=self._elegir_hoy,
        ).pack(fill="x")

        self._dibujar_mes()

    def _mes_anterior(self) -> None:
        if self._mes == 1:
            self._mes = 12
            self._anio -= 1
        else:
            self._mes -= 1
        self._dibujar_mes()

    def _mes_siguiente(self) -> None:
        if self._mes == 12:
            self._mes = 1
            self._anio += 1
        else:
            self._mes += 1
        self._dibujar_mes()

    def _elegir_hoy(self) -> None:
        self._al_seleccionar(self._hoy_simulado)
        self.destroy()

    def _elegir_dia(self, dia: int) -> None:
        self._al_seleccionar(date(self._anio, self._mes, dia))
        self.destroy()

    def _dibujar_mes(self) -> None:
        self._lbl_mes.configure(text=f"{MESES_ES[self._mes]} {self._anio}")
        for widget in self._grid_dias.winfo_children():
            widget.destroy()

        for col, nombre_dia in enumerate(DIAS_SEMANA_ES):
            tk.Label(
                self._grid_dias,
                text=nombre_dia,
                bg=PALETA["blanco"],
                fg=PALETA["secundario"],
                font=("Segoe UI", 9, "bold"),
                width=4,
                pady=4,
            ).grid(row=0, column=col)

        semanas = calendar.monthcalendar(self._anio, self._mes)
        for fila_idx, semana in enumerate(semanas, start=1):
            for col_idx, dia in enumerate(semana):
                if dia == 0:
                    tk.Label(self._grid_dias, text="", bg=PALETA["blanco"], width=4).grid(
                        row=fila_idx, column=col_idx, padx=2, pady=2
                    )
                    continue

                fecha_celda = date(self._anio, self._mes, dia)
                es_sel = fecha_celda == self._fecha_seleccionada
                es_hoy = fecha_celda == self._hoy_simulado

                if es_sel:
                    bg, fg = PALETA["verde"], "#FFFFFF"
                elif es_hoy:
                    bg, fg = PALETA["verde_suave"], PALETA["verde_texto"]
                else:
                    bg, fg = PALETA["superficie"], PALETA["texto"]

                tk.Button(
                    self._grid_dias,
                    text=str(dia),
                    bg=bg,
                    fg=fg,
                    activebackground=PALETA["verde_hover"],
                    activeforeground="#FFFFFF",
                    font=("Segoe UI", 9, "bold" if (es_sel or es_hoy) else "normal"),
                    relief="flat",
                    width=4,
                    pady=4,
                    cursor="hand2",
                    command=lambda d=dia: self._elegir_dia(d),
                ).grid(row=fila_idx, column=col_idx, padx=2, pady=2)


class ServicioCorreoSimulado:
    """Adaptador de ServicioCorreo con historial observable para la Bandeja de Correo (RNF05)."""

    def __init__(
        self,
        simular_caida_var: tk.BooleanVar,
        obtener_ahora: Callable[[], datetime],
    ) -> None:
        self._simular_caida_var = simular_caida_var
        self._obtener_ahora = obtener_ahora
        self.historial: list[dict[str, str]] = []
        self.ultimo_estado = "Correo operativo (en espera)"
        self.ultimo_hubo_falla = False

    def _registrar_intento(self, reserva: Reserva, tipo: str, fallido: bool, detalle: str) -> None:
        cliente = reserva.cliente
        self.historial.insert(
            0,
            {
                "fecha_hora": self._obtener_ahora().strftime("%Y-%m-%d %H:%M"),
                "destinatario": cliente.correo_electronico if cliente is not None else "—",
                "cliente": cliente.nombre_completo if cliente is not None else "—",
                "tipo": tipo,
                "uuid_reserva": reserva.uuid,
                "estado": "FALLIDO / PENDIENTE - RNF05" if fallido else "ENVIADO",
                "detalle": detalle,
            },
        )

    def enviar_confirmacion(self, reserva: Reserva) -> bool:
        if self._simular_caida_var.get():
            self.ultimo_hubo_falla = True
            self.ultimo_estado = (
                f"Correo fallido (RNF05) para {reserva.uuid[:8]} — reserva confirmada y auditada"
            )
            self._registrar_intento(
                reserva=reserva,
                tipo="Confirmación",
                fallido=True,
                detalle="SMTP caído: reserva confirmada y auditada sin abortar (RNF05)",
            )
            raise ConnectionError("Proveedor SMTP simulado como caído (RNF05)")

        self.ultimo_hubo_falla = False
        correo = reserva.cliente.correo_electronico if reserva.cliente is not None else "cliente"
        self.ultimo_estado = f"Confirmación enviada a {correo}"
        self._registrar_intento(
            reserva=reserva,
            tipo="Confirmación",
            fallido=False,
            detalle=f"Confirmación enviada (tolerancia {reserva.tolerancia_minutos} min)",
        )
        return True

    def enviar_notificacion_reconciliacion(self, reserva: Reserva) -> bool:
        if self._simular_caida_var.get():
            self.ultimo_hubo_falla = True
            self.ultimo_estado = (
                f"Correo fallido (RNF05) en reconciliación {reserva.uuid[:8]} — operación completada"
            )
            self._registrar_intento(
                reserva=reserva,
                tipo="Reconciliación",
                fallido=True,
                detalle="SMTP caído: reconciliación y reversión de strike completadas (RNF05)",
            )
            raise ConnectionError("Proveedor SMTP simulado como caído (RNF05)")

        self.ultimo_hubo_falla = False
        self.ultimo_estado = f"Notificación de reconciliación enviada ({reserva.uuid[:8]})"
        self._registrar_intento(
            reserva=reserva,
            tipo="Reconciliación",
            fallido=False,
            detalle="Reconciliación notificada y strike revertido",
        )
        return True


class TerraMVPApp:
    """Aplicación principal Terra Restaurante & Bar Orgánico por roles (CU03 + CU01)."""

    RELOJ_INICIAL = datetime(2026, 12, 4, 19, 0)
    HORARIOS_SERVICIO = [
        f"{h:02d}:{m:02d}"
        for h in range(12, 23)
        for m in (0, 30)
        if not (h == 22 and m == 30)
    ]

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Terra — Restaurante & Bar Orgánico | MVP Reservas (IS714)")
        self.root.geometry("1320x840")
        self.root.minsize(1140, 740)

        self.ahora: datetime = self.RELOJ_INICIAL
        self.simular_caida_correo = tk.BooleanVar(value=False)

        self.politica = PoliticaDeReserva()
        self.servicio_correo = ServicioCorreoSimulado(
            simular_caida_var=self.simular_caida_correo,
            obtener_ahora=lambda: self.ahora,
        )
        self.reserva_controller = ReservaController(
            politica=self.politica,
            servicio_correo=self.servicio_correo,
        )
        self.recepcion_controller = RecepcionController(
            politica=self.politica,
            servicio_correo=self.servicio_correo,
        )

        self.areas: list[AreaFisica] = []
        self.clientes: list[Cliente] = []
        self.reservas_sesion: list[Reserva] = []
        self.reserva_activa: Reserva | None = None
        self.ultima_reserva_confirmada: Reserva | None = None
        self._mapa_mesas_area: dict[int, AreaFisica] = {}

        # Estado del flujo de 3 pasos en Portal Cliente
        self.rol_actual = "cliente"
        self.subvista_admin = "asistencia"
        self.paso_cliente = 1
        self._seleccion_paso2: tuple[AreaFisica, Mesa, datetime, int] | None = None
        self._toast_after_id: str | None = None
        self.var_modo_auditoria = tk.StringVar(value="global")
        self._logo_img: tk.PhotoImage | None = None

        self._cargar_logo()
        self._configurar_estilo()
        self._cargar_datos_iniciales()
        self._construir_interfaz()
        self._refrescar_todo()

    def _cargar_logo(self) -> None:
        try:
            ruta_logo = Path(__file__).resolve().parent / "assets" / "logo_terra.png"
            if ruta_logo.exists():
                img_original = tk.PhotoImage(file=str(ruta_logo))
                factor = max(1, round(img_original.width() / 40))
                self._logo_img = (
                    img_original.subsample(factor, factor) if factor > 1 else img_original
                )
                self.root.iconphoto(True, self._logo_img)
        except Exception:
            self._logo_img = None

    def _configurar_estilo(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        self.root.configure(bg=PALETA["crema"])
        style.configure(".", background=PALETA["crema"], foreground=PALETA["texto"], font=("Segoe UI", 10))
        style.configure("TFrame", background=PALETA["crema"])
        style.configure("Card.TFrame", background=PALETA["blanco"])
        style.configure(
            "Terra.TButton",
            background=PALETA["verde"],
            foreground="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padding=(14, 7),
            borderwidth=0,
        )
        style.map(
            "Terra.TButton",
            background=[("active", PALETA["verde_hover"]), ("disabled", "#A3B5A9")],
            foreground=[("disabled", "#F3F4F6")],
        )
        style.configure(
            "Soft.TButton",
            background=PALETA["superficie"],
            foreground=PALETA["texto"],
            font=("Segoe UI", 9, "bold"),
            padding=(10, 6),
            borderwidth=1,
            bordercolor=PALETA["borde"],
        )
        style.map("Soft.TButton", background=[("active", PALETA["borde"])])
        style.configure(
            "Treeview",
            background=PALETA["blanco"],
            fieldbackground=PALETA["blanco"],
            foreground=PALETA["texto"],
            rowheight=27,
            font=("Segoe UI", 9),
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            background=PALETA["superficie"],
            foreground=PALETA["texto"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padding=(6, 5),
        )
        style.map(
            "Treeview",
            background=[("selected", PALETA["verde_suave"])],
            foreground=[("selected", PALETA["verde_texto"])],
        )
        style.configure("Card.TCheckbutton", background=PALETA["blanco"], foreground=PALETA["texto"], font=("Segoe UI", 10))
        style.configure("Card.TRadiobutton", background=PALETA["blanco"], foreground=PALETA["texto"], font=("Segoe UI", 9))
        style.configure(
            "Terra.TCombobox",
            fieldbackground=PALETA["superficie"],
            background=PALETA["superficie"],
            foreground=PALETA["texto"],
            padding=4,
        )
        style.configure(
            "Terra.TEntry",
            fieldbackground=PALETA["superficie"],
            foreground=PALETA["texto"],
            padding=4,
        )

    def _cargar_datos_iniciales(self) -> None:
        mesa_1 = Mesa(numero_mesa=1, capacidad_minima=2, capacidad_maxima=4, estado_operativo="DISPONIBLE")
        mesa_2 = Mesa(numero_mesa=2, capacidad_minima=2, capacidad_maxima=4, estado_operativo="DISPONIBLE")
        mesa_3 = Mesa(numero_mesa=3, capacidad_minima=4, capacidad_maxima=8, estado_operativo="DISPONIBLE")
        mesa_4 = Mesa(numero_mesa=4, capacidad_minima=2, capacidad_maxima=6, estado_operativo="DISPONIBLE")

        salon = AreaFisica(
            id_area="AREA-01",
            nombre_area="Salón Principal",
            mesas=[mesa_1, mesa_2, mesa_3],
        )
        terraza = AreaFisica(
            id_area="AREA-02",
            nombre_area="Terraza",
            mesas=[mesa_4],
        )
        self.areas = [salon, terraza]
        for area in self.areas:
            for mesa in area.mesas:
                self._mapa_mesas_area[mesa.numero_mesa] = area

        def _crear_strike(codigo: str, dias_atras: int, motivo: str) -> Strike:
            fecha_emision = self.RELOJ_INICIAL - timedelta(days=dias_atras)
            return Strike(
                id_strike=codigo,
                fecha_hora=fecha_emision,
                motivo=motivo,
                vigente=True,
                fecha_vencimiento=self.politica.calcular_vencimiento_strike(fecha_emision),
            )

        self.clientes = [
            Cliente(
                id_cliente="CLI-001",
                nombre_completo="Camila Duarte",
                telefono="+57 312 888 9900",
                correo_electronico="camila.duarte@terra.co",
                strikes=[],
            ),
            Cliente(
                id_cliente="CLI-002",
                nombre_completo="Juliana Herrera",
                telefono="+57 311 333 4455",
                correo_electronico="juliana.herrera@terra.co",
                strikes=[_crear_strike("STR-PRE-01", 30, "Inasistencia previa")],
            ),
            Cliente(
                id_cliente="CLI-003",
                nombre_completo="Carlos Bloqueado",
                telefono="+57 300 999 8877",
                correo_electronico="carlos.bloqueado@terra.co",
                strikes=[
                    _crear_strike("STR-PRE-02", 60, "Inasistencia #1"),
                    _crear_strike("STR-PRE-03", 40, "Inasistencia #2"),
                    _crear_strike("STR-PRE-04", 20, "Inasistencia #3"),
                ],
            ),
        ]

    def _crear_tarjeta(self, padre: tk.Misc) -> tk.Frame:
        return tk.Frame(
            padre,
            bg=PALETA["blanco"],
            highlightbackground=PALETA["borde"],
            highlightthickness=1,
            bd=0,
        )

    # ------------------------------------------------------------------
    # Construcción de la interfaz por roles
    # ------------------------------------------------------------------
    def _construir_interfaz(self) -> None:
        header = tk.Frame(
            self.root,
            bg=PALETA["blanco"],
            highlightbackground=PALETA["borde"],
            highlightthickness=1,
            bd=0,
        )
        header.pack(fill="x")

        fila_top = tk.Frame(header, bg=PALETA["blanco"], padx=20, pady=10)
        fila_top.pack(fill="x")

        # Logo oficial + marca Terra
        bloque_logo = tk.Frame(fila_top, bg=PALETA["blanco"])
        bloque_logo.pack(side="left")
        if self._logo_img is not None:
            tk.Label(
                bloque_logo,
                image=self._logo_img,
                bg=PALETA["blanco"],
                bd=0,
            ).pack(side="left", padx=(0, 8))
        tk.Label(
            bloque_logo,
            text="Terra",
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            font=("Georgia", 20, "bold"),
        ).pack(side="left")
        tk.Label(
            bloque_logo,
            text="  Restaurante & Bar Orgánico",
            bg=PALETA["blanco"],
            fg=PALETA["secundario"],
            font=("Segoe UI", 10),
        ).pack(side="left", pady=(5, 0))

        # Navegación de roles en la barra superior
        nav_roles = tk.Frame(fila_top, bg=PALETA["blanco"])
        nav_roles.pack(side="left", padx=(32, 12))

        self.botones_rol: dict[str, tk.Button] = {}
        for clave, titulo in (
            ("cliente", "Portal Cliente (CU03)"),
            ("admin", "Recepción & Admin (CU01)"),
        ):
            btn = tk.Button(
                nav_roles,
                text=titulo,
                font=("Segoe UI", 10, "bold"),
                relief="flat",
                bd=0,
                padx=16,
                pady=7,
                cursor="hand2",
                command=lambda c=clave: self._cambiar_rol(c),
            )
            btn.pack(side="left", padx=4)
            self.botones_rol[clave] = btn

        # Controles globales a la derecha del encabezado (siempre visibles en toda vista)
        controles_globales = tk.Frame(fila_top, bg=PALETA["blanco"])
        controles_globales.pack(side="right")

        self.lbl_reloj_cliente = tk.Label(
            controles_globales,
            text="",
            bg=PALETA["superficie"],
            fg=PALETA["secundario"],
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=4,
        )
        self.chk_correo_caido = tk.Checkbutton(
            controles_globales,
            text="Simular caída de correo (RNF05)",
            variable=self.simular_caida_correo,
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            activebackground=PALETA["blanco"],
            selectcolor=PALETA["superficie"],
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            command=self._al_cambiar_modo_correo,
        )
        self.chk_correo_caido.pack(side="left", padx=(8, 8))
        self.lbl_badge_correo = tk.Label(
            controles_globales,
            text="",
            bg=PALETA["verde_suave"],
            fg=PALETA["verde_texto"],
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=5,
        )
        self.lbl_badge_correo.pack(side="left")

        # Banner de notificaciones (toast)
        self.toast_frame = tk.Frame(self.root, bg=PALETA["crema"], padx=20, pady=4)
        self.toast_frame.pack(fill="x")
        self.lbl_toast = tk.Label(
            self.toast_frame,
            text="Bienvenido a Terra · Consulta disponibilidad para reservar tu mesa.",
            bg=PALETA["verde_suave"],
            fg=PALETA["verde_texto"],
            font=("Segoe UI", 9, "bold"),
            anchor="w",
            padx=12,
            pady=6,
        )
        self.lbl_toast.pack(fill="x")

        # Contenedor principal de vistas por rol
        self.contenedor_roles = tk.Frame(self.root, bg=PALETA["crema"])
        self.contenedor_roles.pack(fill="both", expand=True)
        self.contenedor_roles.rowconfigure(0, weight=1)
        self.contenedor_roles.columnconfigure(0, weight=1)

        self.vista_cliente = tk.Frame(self.contenedor_roles, bg=PALETA["crema"])
        self.vista_admin = tk.Frame(self.contenedor_roles, bg=PALETA["crema"])
        self.vista_cliente.grid(row=0, column=0, sticky="nsew")
        self.vista_admin.grid(row=0, column=0, sticky="nsew")

        self._construir_portal_cliente(self.vista_cliente)
        self._construir_recepcion_admin(self.vista_admin)

        self._cambiar_rol("cliente")

    # ------------------------------------------------------------------
    # ROL 1: PORTAL CLIENTE (CU03 en 3 pasos, limpio y centrado)
    # ------------------------------------------------------------------
    def _construir_portal_cliente(self, padre: tk.Frame) -> None:
        padre.rowconfigure(0, weight=1)
        padre.columnconfigure(0, weight=1)

        # Canvas con scroll vertical ligero para no recortar tarjetas en pantallas pequeñas
        canvas = tk.Canvas(padre, bg=PALETA["crema"], highlightthickness=0, bd=0)
        scroll = ttk.Scrollbar(padre, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

        envoltorio = tk.Frame(canvas, bg=PALETA["crema"])
        ventana_id = canvas.create_window((0, 0), window=envoltorio, anchor="n")

        def _ajustar_scroll(_e=None) -> None:
            canvas.configure(scrollregion=canvas.bbox("all"))

        def _ajustar_ancho(evento) -> None:
            canvas.itemconfigure(ventana_id, width=evento.width)

        envoltorio.bind("<Configure>", _ajustar_scroll)
        canvas.bind("<Configure>", _ajustar_ancho)

        # Columna central limpia (max ~780 px)
        contenedor = tk.Frame(envoltorio, bg=PALETA["crema"], pady=14)
        contenedor.pack(fill="y", expand=True)
        columna = tk.Frame(contenedor, bg=PALETA["crema"], width=780)
        columna.pack()

        # Indicador visual de pasos 1 -> 2 -> 3
        barra_pasos = tk.Frame(columna, bg=PALETA["crema"], pady=6)
        barra_pasos.pack(fill="x", pady=(0, 10))
        self._labels_pasos: dict[int, tk.Label] = {}
        for num, texto in (
            (1, "1. Buscar disponibilidad"),
            (2, "2. Tus datos y confirmación"),
            (3, "3. Reserva confirmada"),
        ):
            lbl = tk.Label(
                barra_pasos,
                text=texto,
                font=("Segoe UI", 9, "bold"),
                padx=14,
                pady=6,
            )
            lbl.pack(side="left", padx=(0, 8))
            self._labels_pasos[num] = lbl

        tk.Button(
            barra_pasos,
            text="Políticas y preguntas frecuentes",
            bg=PALETA["crema"],
            fg=PALETA["verde"],
            activebackground=PALETA["crema"],
            activeforeground=PALETA["verde_hover"],
            font=("Segoe UI", 9, "underline"),
            relief="flat",
            bd=0,
            cursor="hand2",
            command=self._abrir_modal_politicas,
        ).pack(side="right")

        self.contenedor_pasos = tk.Frame(columna, bg=PALETA["crema"], width=780)
        self.contenedor_pasos.pack(fill="both", expand=True)
        self.contenedor_pasos.columnconfigure(0, weight=1)

        self.frame_paso1 = tk.Frame(self.contenedor_pasos, bg=PALETA["crema"])
        self.frame_paso2 = tk.Frame(self.contenedor_pasos, bg=PALETA["crema"])
        self.frame_paso3 = tk.Frame(self.contenedor_pasos, bg=PALETA["crema"])
        for f in (self.frame_paso1, self.frame_paso2, self.frame_paso3):
            f.grid(row=0, column=0, sticky="nsew")

        self._construir_paso1_cliente(self.frame_paso1)
        self._construir_paso2_cliente(self.frame_paso2)
        self._construir_paso3_cliente(self.frame_paso3)
        self._ir_a_paso_cliente(1)

    def _construir_paso1_cliente(self, padre: tk.Frame) -> None:
        card = self._crear_tarjeta(padre)
        card.pack(fill="x", pady=(0, 12))
        inner = tk.Frame(card, bg=PALETA["blanco"], padx=22, pady=18)
        inner.pack(fill="x")
        for col in range(4):
            inner.columnconfigure(col, weight=1)

        tk.Label(
            inner,
            text="Reserva tu mesa en Terra",
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            font=("Georgia", 15, "bold"),
        ).grid(row=0, column=0, columnspan=4, sticky="w")
        tk.Label(
            inner,
            text="Consulta en tiempo real nuestras mesas disponibles según tu horario, zona y grupo.",
            bg=PALETA["blanco"],
            fg=PALETA["secundario"],
            font=("Segoe UI", 9),
        ).grid(row=1, column=0, columnspan=4, sticky="w", pady=(2, 14))

        # Fila de filtros
        tk.Label(inner, text="Fecha", bg=PALETA["blanco"], fg=PALETA["secundario"], font=("Segoe UI", 9, "bold")).grid(
            row=2, column=0, sticky="w"
        )
        tk.Label(inner, text="Hora", bg=PALETA["blanco"], fg=PALETA["secundario"], font=("Segoe UI", 9, "bold")).grid(
            row=2, column=1, sticky="w", padx=(10, 0)
        )
        tk.Label(inner, text="Área", bg=PALETA["blanco"], fg=PALETA["secundario"], font=("Segoe UI", 9, "bold")).grid(
            row=2, column=2, sticky="w", padx=(10, 0)
        )
        tk.Label(inner, text="Personas", bg=PALETA["blanco"], fg=PALETA["secundario"], font=("Segoe UI", 9, "bold")).grid(
            row=2, column=3, sticky="w", padx=(10, 0)
        )

        # Fecha + Calendario
        fecha_box = tk.Frame(inner, bg=PALETA["blanco"])
        fecha_box.grid(row=3, column=0, sticky="ew", pady=(4, 12))
        fecha_box.columnconfigure(0, weight=1)
        self.var_fecha_cli = tk.StringVar(value=self.RELOJ_INICIAL.strftime("%Y-%m-%d"))
        ttk.Entry(fecha_box, textvariable=self.var_fecha_cli, width=12, style="Terra.TEntry").grid(
            row=0, column=0, sticky="ew", padx=(0, 4)
        )
        ttk.Button(
            fecha_box,
            text="Calendario",
            style="Soft.TButton",
            command=self._abrir_calendario_cliente,
        ).grid(row=0, column=1)

        # Hora
        self.var_hora_cli = tk.StringVar(value="19:00")
        cmb_hora = ttk.Combobox(
            inner,
            textvariable=self.var_hora_cli,
            values=self.HORARIOS_SERVICIO,
            state="readonly",
            width=10,
            style="Terra.TCombobox",
        )
        cmb_hora.grid(row=3, column=1, sticky="ew", padx=(10, 0), pady=(4, 12))

        # Área
        self.var_area_cli = tk.StringVar(value="Todas las áreas")
        cmb_area = ttk.Combobox(
            inner,
            textvariable=self.var_area_cli,
            values=["Todas las áreas", *[a.nombre_area for a in self.areas]],
            state="readonly",
            width=16,
            style="Terra.TCombobox",
        )
        cmb_area.grid(row=3, column=2, sticky="ew", padx=(10, 0), pady=(4, 12))

        # Personas
        self.var_personas_cli = tk.IntVar(value=4)
        ttk.Spinbox(inner, from_=1, to=10, textvariable=self.var_personas_cli, width=8).grid(
            row=3, column=3, sticky="ew", padx=(10, 0), pady=(4, 12)
        )

        ttk.Button(
            inner,
            text="Buscar disponibilidad",
            style="Terra.TButton",
            command=self._cliente_buscar_disponibilidad,
        ).grid(row=4, column=0, columnspan=4, sticky="ew")

        # Contenedor dinámico de tarjetas de mesas/horarios disponibles
        self.frame_resultados_disp = tk.Frame(padre, bg=PALETA["crema"])
        self.frame_resultados_disp.pack(fill="x")

    def _construir_paso2_cliente(self, padre: tk.Frame) -> None:
        card = self._crear_tarjeta(padre)
        card.pack(fill="x")
        inner = tk.Frame(card, bg=PALETA["blanco"], padx=22, pady=18)
        inner.pack(fill="x")
        inner.columnconfigure(0, weight=1)

        tk.Label(
            inner,
            text="Confirma tu reserva",
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            font=("Georgia", 15, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 10))

        # Tarjeta resumen
        resumen_box = tk.Frame(
            inner,
            bg=PALETA["superficie"],
            highlightbackground=PALETA["borde"],
            highlightthickness=1,
            padx=14,
            pady=10,
        )
        resumen_box.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        self.lbl_resumen_paso2 = tk.Label(
            resumen_box,
            text="",
            bg=PALETA["superficie"],
            fg=PALETA["texto"],
            font=("Segoe UI", 10, "bold"),
            justify="left",
            anchor="w",
        )
        self.lbl_resumen_paso2.pack(fill="x")

        # Sección "Tus datos": precargado o nuevo comensal
        tk.Label(
            inner,
            text="Tus datos",
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            font=("Georgia", 12, "bold"),
        ).grid(row=2, column=0, sticky="w", pady=(0, 6))

        self.var_modo_cliente = tk.StringVar(value="precargado")
        radios = tk.Frame(inner, bg=PALETA["blanco"])
        radios.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        ttk.Radiobutton(
            radios,
            text="Cliente registrado",
            variable=self.var_modo_cliente,
            value="precargado",
            style="Card.TRadiobutton",
            command=self._alternar_modo_datos_cliente,
        ).pack(side="left", padx=(0, 14))
        ttk.Radiobutton(
            radios,
            text="Soy cliente nuevo",
            variable=self.var_modo_cliente,
            value="nuevo",
            style="Card.TRadiobutton",
            command=self._alternar_modo_datos_cliente,
        ).pack(side="left")

        # Subpanel cliente precargado
        self.subpanel_cli_precargado = tk.Frame(inner, bg=PALETA["blanco"])
        self.subpanel_cli_precargado.grid(row=4, column=0, sticky="ew", pady=(0, 12))
        self.subpanel_cli_precargado.columnconfigure(0, weight=1)
        self.var_cliente_cli = tk.StringVar()
        self.cmb_cliente_cli = ttk.Combobox(
            self.subpanel_cli_precargado,
            textvariable=self.var_cliente_cli,
            state="readonly",
            style="Terra.TCombobox",
        )
        self.cmb_cliente_cli.grid(row=0, column=0, sticky="ew")

        # Subpanel cliente nuevo
        self.subpanel_cli_nuevo = tk.Frame(inner, bg=PALETA["blanco"])
        self.subpanel_cli_nuevo.grid(row=4, column=0, sticky="ew", pady=(0, 12))
        for c in range(3):
            self.subpanel_cli_nuevo.columnconfigure(c, weight=1)

        self.var_nuevo_nombre = tk.StringVar()
        self.var_nuevo_tel = tk.StringVar()
        self.var_nuevo_correo = tk.StringVar()
        for col, (etiq, var) in enumerate(
            (
                ("Nombre completo", self.var_nuevo_nombre),
                ("Teléfono", self.var_nuevo_tel),
                ("Correo electrónico", self.var_nuevo_correo),
            )
        ):
            tk.Label(
                self.subpanel_cli_nuevo,
                text=etiq,
                bg=PALETA["blanco"],
                fg=PALETA["secundario"],
                font=("Segoe UI", 9, "bold"),
            ).grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 8, 0))
            ttk.Entry(self.subpanel_cli_nuevo, textvariable=var, style="Terra.TEntry").grid(
                row=1, column=col, sticky="ew", padx=(0 if col == 0 else 8, 0), pady=(3, 0)
            )
        self.subpanel_cli_nuevo.grid_remove()

        # Recuadro amarillo suave de política + checkbox RF07
        caja_politica = tk.Frame(
            inner,
            bg=PALETA["alerta_suave"],
            highlightbackground=PALETA["alerta_borde"],
            highlightthickness=1,
            padx=14,
            pady=10,
        )
        caja_politica.grid(row=5, column=0, sticky="ew", pady=(0, 12))
        tk.Label(
            caja_politica,
            text="Política de cancelación y strikes (RF04 · RF01 · RF07)",
            bg=PALETA["alerta_suave"],
            fg=PALETA["alerta_texto"],
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            caja_politica,
            text=(
                "· Tolerancia estándar de 15 minutos (< 6 personas) y 20 minutos para grupos de 6 o más.\n"
                "· La inasistencia sin cancelación oportuna genera 1 strike vigente por 6 meses (3 strikes bloquean nuevas reservas)."
            ),
            bg=PALETA["alerta_suave"],
            fg=PALETA["alerta_texto"],
            font=("Segoe UI", 9),
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(3, 6))

        self.var_acepta_politica_cli = tk.BooleanVar(value=False)
        tk.Checkbutton(
            caja_politica,
            text="He leído y acepto la política de cancelación y strikes (obligatorio, RF07)",
            variable=self.var_acepta_politica_cli,
            bg=PALETA["alerta_suave"],
            fg=PALETA["texto"],
            activebackground=PALETA["alerta_suave"],
            selectcolor=PALETA["blanco"],
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).pack(anchor="w")

        # Banner inline para rechazos de negocio en paso 2
        self.lbl_error_paso2 = tk.Label(
            inner,
            text="",
            bg=PALETA["falla_suave"],
            fg=PALETA["falla_texto"],
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=6,
            anchor="w",
            wraplength=710,
            justify="left",
        )

        # Botones de navegación
        pie = tk.Frame(inner, bg=PALETA["blanco"], pady=6)
        pie.grid(row=7, column=0, sticky="ew")
        ttk.Button(
            pie,
            text="← Volver",
            style="Soft.TButton",
            command=lambda: self._ir_a_paso_cliente(1),
        ).pack(side="left")
        ttk.Button(
            pie,
            text="Confirmar reserva",
            style="Terra.TButton",
            command=self._cliente_confirmar_reserva,
        ).pack(side="right")

    def _construir_paso3_cliente(self, padre: tk.Frame) -> None:
        card = self._crear_tarjeta(padre)
        card.pack(fill="x")
        inner = tk.Frame(card, bg=PALETA["blanco"], padx=26, pady=22)
        inner.pack(fill="x")

        # Check verde + título
        tk.Label(
            inner,
            text="✓",
            bg=PALETA["verde_suave"],
            fg=PALETA["verde"],
            font=("Segoe UI", 22, "bold"),
            width=3,
            pady=4,
        ).pack(pady=(0, 8))
        tk.Label(
            inner,
            text="¡Reserva confirmada!",
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            font=("Georgia", 18, "bold"),
        ).pack()

        self.lbl_subtitulo_paso3 = tk.Label(
            inner,
            text="",
            bg=PALETA["blanco"],
            fg=PALETA["secundario"],
            font=("Segoe UI", 10),
            pady=6,
        )
        self.lbl_subtitulo_paso3.pack()

        # Caja destacada con borde punteado para el UUID
        canvas_uuid = tk.Canvas(
            inner,
            height=96,
            bg=PALETA["verde_suave"],
            highlightthickness=0,
            bd=0,
        )
        canvas_uuid.pack(fill="x", pady=12)

        def _dibujar_borde_punteado(evento) -> None:
            canvas_uuid.delete("borde_punteado")
            canvas_uuid.create_rectangle(
                3,
                3,
                max(10, evento.width - 3),
                max(10, evento.height - 3),
                outline=PALETA["verde"],
                width=2,
                dash=(6, 4),
                tags="borde_punteado",
            )

        canvas_uuid.bind("<Configure>", _dibujar_borde_punteado)

        contenido_uuid = tk.Frame(canvas_uuid, bg=PALETA["verde_suave"])
        contenido_uuid.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(
            contenido_uuid,
            text="CÓDIGO ÚNICO DE RESERVA (UUID v4)",
            bg=PALETA["verde_suave"],
            fg=PALETA["verde_texto"],
            font=("Segoe UI", 8, "bold"),
        ).pack()
        fila_codigo = tk.Frame(contenido_uuid, bg=PALETA["verde_suave"], pady=4)
        fila_codigo.pack()
        self.lbl_uuid_paso3 = tk.Label(
            fila_codigo,
            text="",
            bg=PALETA["verde_suave"],
            fg=PALETA["texto"],
            font=("Consolas", 13, "bold"),
        )
        self.lbl_uuid_paso3.pack(side="left", padx=(0, 12))
        ttk.Button(
            fila_codigo,
            text="Copiar código",
            style="Terra.TButton",
            command=self._copiar_ultimo_uuid,
        ).pack(side="left")

        self.lbl_correo_paso3 = tk.Label(
            inner,
            text="",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=8,
            wraplength=690,
        )
        self.lbl_correo_paso3.pack(fill="x", pady=(2, 10))

        self.lbl_recordatorio_paso3 = tk.Label(
            inner,
            text="",
            bg=PALETA["superficie"],
            fg=PALETA["secundario"],
            font=("Segoe UI", 9),
            padx=12,
            pady=8,
            wraplength=690,
        )
        self.lbl_recordatorio_paso3.pack(fill="x", pady=(0, 14))

        ttk.Button(
            inner,
            text="Hacer otra reserva",
            style="Terra.TButton",
            command=self._cliente_reiniciar_flujo,
        ).pack()

    # ------------------------------------------------------------------
    # ROL 2: RECEPCIÓN & ADMIN (CU01 + Simulación + Bandeja + Auditoría)
    # ------------------------------------------------------------------
    def _construir_recepcion_admin(self, padre: tk.Frame) -> None:
        padre.rowconfigure(1, weight=1)
        padre.columnconfigure(0, weight=1)

        # Barra de simulación compacta (solo visible en Recepción & Admin)
        barra_sim = tk.Frame(
            padre,
            bg=PALETA["superficie"],
            highlightbackground=PALETA["borde"],
            highlightthickness=1,
            padx=16,
            pady=7,
        )
        barra_sim.grid(row=0, column=0, sticky="ew", padx=20, pady=(4, 6))

        tk.Label(
            barra_sim,
            text="Simulador:",
            bg=PALETA["superficie"],
            fg=PALETA["secundario"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        self.lbl_reloj_admin = tk.Label(
            barra_sim,
            text="",
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            font=("Consolas", 10, "bold"),
            padx=8,
            pady=2,
            highlightbackground=PALETA["borde"],
            highlightthickness=1,
        )
        self.lbl_reloj_admin.pack(side="left", padx=(6, 6))

        for texto_btn, delta in (
            ("+5 min", timedelta(minutes=5)),
            ("+15 min", timedelta(minutes=15)),
            ("+16 min", timedelta(minutes=16)),
            ("+20 min", timedelta(minutes=20)),
            ("+21 min", timedelta(minutes=21)),
        ):
            tk.Button(
                barra_sim,
                text=texto_btn,
                bg=PALETA["blanco"],
                fg=PALETA["texto"],
                activebackground=PALETA["borde"],
                font=("Segoe UI", 8, "bold"),
                relief="flat",
                highlightbackground=PALETA["borde"],
                highlightthickness=1,
                padx=7,
                pady=2,
                cursor="hand2",
                command=lambda d=delta: self._avanzar_reloj(d),
            ).pack(side="left", padx=2)

        tk.Button(
            barra_sim,
            text="Fijar fecha/hora...",
            bg=PALETA["blanco"],
            fg=PALETA["verde_texto"],
            activebackground=PALETA["verde_suave"],
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            highlightbackground=PALETA["borde"],
            highlightthickness=1,
            padx=8,
            pady=2,
            cursor="hand2",
            command=self._abrir_dialogo_reloj,
        ).pack(side="left", padx=(4, 2))

        tk.Button(
            barra_sim,
            text="Ir a hora de reserva",
            bg=PALETA["verde_suave"],
            fg=PALETA["verde_texto"],
            activebackground=PALETA["borde"],
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            highlightbackground=PALETA["borde"],
            highlightthickness=1,
            padx=8,
            pady=2,
            cursor="hand2",
            command=self._ir_a_hora_reserva_seleccionada,
        ).pack(side="left", padx=2)

        tk.Button(
            barra_sim,
            text="Reiniciar",
            bg=PALETA["blanco"],
            fg=PALETA["alerta_texto"],
            activebackground=PALETA["alerta_suave"],
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            highlightbackground=PALETA["borde"],
            highlightthickness=1,
            padx=8,
            pady=2,
            cursor="hand2",
            command=self._reiniciar_reloj,
        ).pack(side="left", padx=(4, 8))

        # Cuerpo dividido: Izquierda (Recepción / Bandeja) | Derecha (Auditoría + Mesas)
        cuerpo = tk.Frame(padre, bg=PALETA["crema"], padx=20, pady=4)
        cuerpo.grid(row=1, column=0, sticky="nsew")
        cuerpo.columnconfigure(0, weight=13)
        cuerpo.columnconfigure(1, weight=9)
        cuerpo.rowconfigure(0, weight=1)

        izq = tk.Frame(cuerpo, bg=PALETA["crema"])
        izq.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        izq.rowconfigure(1, weight=1)
        izq.columnconfigure(0, weight=1)

        # Sub-pestañas dentro de Recepción & Admin
        subnav = tk.Frame(izq, bg=PALETA["crema"], pady=2)
        subnav.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.botones_subadmin: dict[str, tk.Button] = {}
        for clave, titulo in (
            ("asistencia", "Control de Asistencia"),
            ("correo", "Bandeja de Correo (0)"),
        ):
            btn = tk.Button(
                subnav,
                text=titulo,
                font=("Segoe UI", 9, "bold"),
                relief="flat",
                bd=0,
                padx=12,
                pady=5,
                cursor="hand2",
                command=lambda c=clave: self._cambiar_subvista_admin(c),
            )
            btn.pack(side="left", padx=(0, 6))
            self.botones_subadmin[clave] = btn

        cont_sub = tk.Frame(izq, bg=PALETA["crema"])
        cont_sub.grid(row=1, column=0, sticky="nsew")
        cont_sub.rowconfigure(0, weight=1)
        cont_sub.columnconfigure(0, weight=1)

        self.subvistas_admin = {
            "asistencia": tk.Frame(cont_sub, bg=PALETA["crema"]),
            "correo": tk.Frame(cont_sub, bg=PALETA["crema"]),
        }
        for sv in self.subvistas_admin.values():
            sv.grid(row=0, column=0, sticky="nsew")

        self._construir_subvista_asistencia(self.subvistas_admin["asistencia"])
        self._construir_subvista_correo(self.subvistas_admin["correo"])
        self._cambiar_subvista_admin("asistencia")

        # Panel lateral derecho permanente: Auditoría en Tiempo Real + Estado de Mesas
        lateral = tk.Frame(cuerpo, bg=PALETA["crema"])
        lateral.grid(row=0, column=1, sticky="nsew")
        lateral.rowconfigure(0, weight=3)
        lateral.rowconfigure(1, weight=2)
        lateral.columnconfigure(0, weight=1)

        self._construir_panel_auditoria_permanente(lateral)
        self._construir_panel_mesas(lateral)

    def _construir_subvista_asistencia(self, padre: tk.Frame) -> None:
        padre.rowconfigure(0, weight=1)
        padre.columnconfigure(0, weight=1)

        card = self._crear_tarjeta(padre)
        card.grid(row=0, column=0, sticky="nsew")
        inner = tk.Frame(card, bg=PALETA["blanco"], padx=14, pady=12)
        inner.pack(fill="both", expand=True)
        inner.rowconfigure(2, weight=1)
        inner.columnconfigure(0, weight=1)

        tk.Label(
            inner,
            text="Recepción y Control de Asistencia (CU01)",
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            font=("Georgia", 13, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        barra_busq = tk.Frame(inner, bg=PALETA["blanco"])
        barra_busq.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        tk.Label(
            barra_busq,
            text="Buscar (UUID, nombre o teléfono):",
            bg=PALETA["blanco"],
            fg=PALETA["secundario"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=(0, 6))

        self.var_busqueda = tk.StringVar()
        ent_busq = ttk.Entry(barra_busq, textvariable=self.var_busqueda, width=26, style="Terra.TEntry")
        ent_busq.pack(side="left", padx=(0, 6))
        ent_busq.bind("<Return>", lambda _e: self._accion_buscar_reserva())

        ttk.Button(barra_busq, text="Buscar", style="Terra.TButton", command=self._accion_buscar_reserva).pack(
            side="left", padx=(0, 4)
        )
        ttk.Button(barra_busq, text="Ver todas", style="Soft.TButton", command=self._limpiar_busqueda).pack(
            side="left", padx=(0, 4)
        )
        ttk.Button(
            barra_busq,
            text="Copiar código",
            style="Soft.TButton",
            command=self._copiar_uuid_seleccionado,
        ).pack(side="right")

        marco_tabla = tk.Frame(inner, bg=PALETA["blanco"])
        marco_tabla.grid(row=2, column=0, sticky="nsew")
        marco_tabla.rowconfigure(0, weight=1)
        marco_tabla.columnconfigure(0, weight=1)

        columnas = ("uuid", "cliente", "telefono", "mesa", "personas", "hora", "tolerancia", "estado", "strikes")
        self.tree_reservas = ttk.Treeview(marco_tabla, columns=columnas, show="headings", selectmode="browse")
        encabezados = {
            "uuid": ("UUID", 74),
            "cliente": ("Cliente", 120),
            "telefono": ("Teléfono", 122),
            "mesa": ("Mesa", 62),
            "personas": ("Pax", 40),
            "hora": ("Hora", 110),
            "tolerancia": ("Tol.", 52),
            "estado": ("Estado", 148),
            "strikes": ("Strikes", 54),
        }
        for col, (titulo, ancho) in encabezados.items():
            self.tree_reservas.heading(col, text=titulo)
            alineacion = "w" if col in ("cliente", "telefono", "estado") else "center"
            self.tree_reservas.column(col, width=ancho, anchor=alineacion)

        self.tree_reservas.tag_configure("CONFIRMADA", background="#F4F9F5", foreground=PALETA["verde_texto"])
        self.tree_reservas.tag_configure("CUMPLIDA", background=PALETA["verde_suave"], foreground=PALETA["verde_texto"])
        self.tree_reservas.tag_configure("RECONCILIADA", background=PALETA["alerta_suave"], foreground=PALETA["alerta_texto"])
        self.tree_reservas.tag_configure("CANCELADA_INASISTENCIA", background=PALETA["falla_suave"], foreground=PALETA["falla_texto"])
        self.tree_reservas.tag_configure("CANCELADA_ADMIN", background=PALETA["superficie"], foreground=PALETA["secundario"])

        scroll_y = ttk.Scrollbar(marco_tabla, orient="vertical", command=self.tree_reservas.yview)
        self.tree_reservas.configure(yscrollcommand=scroll_y.set)
        self.tree_reservas.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        self.tree_reservas.bind("<<TreeviewSelect>>", self._al_seleccionar_reserva)

        barra_acciones = tk.Frame(inner, bg=PALETA["blanco"], pady=8)
        barra_acciones.grid(row=3, column=0, sticky="ew")

        self.btn_checkin = ttk.Button(
            barra_acciones,
            text="Registrar Check-in",
            style="Terra.TButton",
            command=self._accion_check_in,
            state="disabled",
        )
        self.btn_checkin.pack(side="left", padx=(0, 6))
        self.btn_reconciliar = ttk.Button(
            barra_acciones,
            text="Reconciliar inasistencia",
            style="Soft.TButton",
            command=self._accion_reconciliar,
            state="disabled",
        )
        self.btn_reconciliar.pack(side="left", padx=(0, 6))
        self.btn_ajustar_capacidad = ttk.Button(
            barra_acciones,
            text="Ajustar capacidad",
            style="Soft.TButton",
            command=self._accion_ajustar_capacidad,
            state="disabled",
        )
        self.btn_ajustar_capacidad.pack(side="left", padx=(0, 6))
        self.btn_cancelar_admin = ttk.Button(
            barra_acciones,
            text="Cancelación admin",
            style="Soft.TButton",
            command=self._accion_cancelar_admin,
            state="disabled",
        )
        self.btn_cancelar_admin.pack(side="left")

    def _construir_subvista_correo(self, padre: tk.Frame) -> None:
        padre.rowconfigure(0, weight=1)
        padre.columnconfigure(0, weight=1)

        card = self._crear_tarjeta(padre)
        card.grid(row=0, column=0, sticky="nsew")
        inner = tk.Frame(card, bg=PALETA["blanco"], padx=14, pady=12)
        inner.pack(fill="both", expand=True)
        inner.rowconfigure(2, weight=1)
        inner.columnconfigure(0, weight=1)

        tk.Label(
            inner,
            text="Bandeja de Correo y Trazabilidad SMTP (RNF05)",
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            font=("Georgia", 13, "bold"),
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            inner,
            text="Registro de notificaciones salientes. Si el correo falla, la reserva y su auditoría permanecen intactas.",
            bg=PALETA["blanco"],
            fg=PALETA["secundario"],
            font=("Segoe UI", 9),
        ).grid(row=1, column=0, sticky="w", pady=(2, 8))

        marco = tk.Frame(inner, bg=PALETA["blanco"])
        marco.grid(row=2, column=0, sticky="nsew")
        marco.rowconfigure(0, weight=1)
        marco.columnconfigure(0, weight=1)

        cols = ("fecha_hora", "destinatario", "cliente", "tipo", "uuid", "estado", "detalle")
        self.tree_correos = ttk.Treeview(marco, columns=cols, show="headings")
        for col, titulo, ancho in (
            ("fecha_hora", "Fecha/Hora", 108),
            ("destinatario", "Destinatario", 155),
            ("cliente", "Cliente", 110),
            ("tipo", "Tipo", 90),
            ("uuid", "UUID", 72),
            ("estado", "Estado", 160),
            ("detalle", "Detalle", 200),
        ):
            self.tree_correos.heading(col, text=titulo)
            self.tree_correos.column(col, width=ancho, anchor="center" if col in ("fecha_hora", "tipo", "uuid") else "w")

        self.tree_correos.tag_configure("ENVIADO", background=PALETA["verde_suave"], foreground=PALETA["verde_texto"])
        self.tree_correos.tag_configure("FALLIDO", background=PALETA["falla_suave"], foreground=PALETA["falla_texto"])

        scroll = ttk.Scrollbar(marco, orient="vertical", command=self.tree_correos.yview)
        self.tree_correos.configure(yscrollcommand=scroll.set)
        self.tree_correos.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

    def _construir_panel_auditoria_permanente(self, padre: tk.Frame) -> None:
        card = self._crear_tarjeta(padre)
        card.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        inner = tk.Frame(card, bg=PALETA["blanco"], padx=12, pady=10)
        inner.pack(fill="both", expand=True)
        inner.rowconfigure(2, weight=1)
        inner.columnconfigure(0, weight=1)

        tk.Label(
            inner,
            text="Registro de Auditoría en Tiempo Real (RF06)",
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            font=("Georgia", 11, "bold"),
        ).grid(row=0, column=0, sticky="w")

        filtros = tk.Frame(inner, bg=PALETA["blanco"], pady=4)
        filtros.grid(row=1, column=0, sticky="ew")
        ttk.Radiobutton(
            filtros,
            text="Bitácora global (más reciente arriba)",
            variable=self.var_modo_auditoria,
            value="global",
            style="Card.TRadiobutton",
            command=self._refrescar_auditoria,
        ).pack(side="left", padx=(0, 10))
        ttk.Radiobutton(
            filtros,
            text="Solo reserva seleccionada",
            variable=self.var_modo_auditoria,
            value="seleccionada",
            style="Card.TRadiobutton",
            command=self._refrescar_auditoria,
        ).pack(side="left")

        marco = tk.Frame(inner, bg=PALETA["blanco"])
        marco.grid(row=2, column=0, sticky="nsew")
        marco.rowconfigure(0, weight=1)
        marco.columnconfigure(0, weight=1)

        cols = ("fecha_hora", "uuid", "tipo", "motivo", "detalle")
        self.tree_auditoria = ttk.Treeview(marco, columns=cols, show="headings")
        for col, titulo, ancho in (
            ("fecha_hora", "Hora", 106),
            ("uuid", "Reserva", 68),
            ("tipo", "Operación", 118),
            ("motivo", "Motivo", 128),
            ("detalle", "Detalle", 160),
        ):
            self.tree_auditoria.heading(col, text=titulo)
            self.tree_auditoria.column(col, width=ancho, anchor="center" if col in ("fecha_hora", "uuid") else "w")

        scroll = ttk.Scrollbar(marco, orient="vertical", command=self.tree_auditoria.yview)
        self.tree_auditoria.configure(yscrollcommand=scroll.set)
        self.tree_auditoria.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

    def _construir_panel_mesas(self, padre: tk.Frame) -> None:
        card = self._crear_tarjeta(padre)
        card.grid(row=1, column=0, sticky="nsew")
        inner = tk.Frame(card, bg=PALETA["blanco"], padx=12, pady=10)
        inner.pack(fill="both", expand=True)
        inner.rowconfigure(1, weight=1)
        inner.columnconfigure(0, weight=1)

        tk.Label(
            inner,
            text="Estado de Mesas (hora del reloj simulado)",
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            font=("Georgia", 11, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))

        cols = ("area", "mesa", "aforo", "estado")
        self.tree_mesas = ttk.Treeview(inner, columns=cols, show="headings", height=5)
        for col, titulo, ancho in (
            ("area", "Área", 120),
            ("mesa", "Mesa", 70),
            ("aforo", "Aforo", 68),
            ("estado", "Estado", 150),
        ):
            self.tree_mesas.heading(col, text=titulo)
            self.tree_mesas.column(col, width=ancho, anchor="center" if col in ("mesa", "aforo") else "w")

        self.tree_mesas.tag_configure("DISPONIBLE", background=PALETA["verde_suave"], foreground=PALETA["verde_texto"])
        self.tree_mesas.tag_configure("OCUPADA", background=PALETA["falla_suave"], foreground=PALETA["falla_texto"])
        self.tree_mesas.grid(row=1, column=0, sticky="nsew")

    # ------------------------------------------------------------------
    # Navegación entre roles y subvistas
    # ------------------------------------------------------------------
    def _cambiar_rol(self, rol: str) -> None:
        self.rol_actual = rol
        if rol == "cliente":
            self.vista_cliente.tkraise()
            self.lbl_reloj_cliente.pack(side="left", before=self.chk_correo_caido)
        else:
            self.vista_admin.tkraise()
            self.lbl_reloj_cliente.pack_forget()
            self._refrescar_todo()

        for nombre, btn in self.botones_rol.items():
            if nombre == rol:
                btn.configure(bg=PALETA["verde"], fg="#FFFFFF", activebackground=PALETA["verde_hover"])
            else:
                btn.configure(bg=PALETA["superficie"], fg=PALETA["texto"], activebackground=PALETA["borde"])

    def _cambiar_subvista_admin(self, clave: str) -> None:
        self.subvista_admin = clave
        self.subvistas_admin[clave].tkraise()
        for nombre, btn in self.botones_subadmin.items():
            if nombre == clave:
                btn.configure(bg=PALETA["verde"], fg="#FFFFFF", activebackground=PALETA["verde_hover"])
            else:
                btn.configure(bg=PALETA["superficie"], fg=PALETA["texto"], activebackground=PALETA["borde"])

    def _ir_a_paso_cliente(self, paso: int) -> None:
        self.paso_cliente = paso
        frames = {1: self.frame_paso1, 2: self.frame_paso2, 3: self.frame_paso3}
        frames[paso].tkraise()
        for num, lbl in self._labels_pasos.items():
            if num == paso:
                lbl.configure(bg=PALETA["verde"], fg="#FFFFFF")
            elif num < paso:
                lbl.configure(bg=PALETA["verde_suave"], fg=PALETA["verde_texto"])
            else:
                lbl.configure(bg=PALETA["superficie"], fg=PALETA["secundario"])

    # ------------------------------------------------------------------
    # Toast, reloj simulado y calendario
    # ------------------------------------------------------------------
    def _mostrar_toast(self, mensaje: str, nivel: str = "exito", duracion_ms: int = 6500) -> None:
        estilos = {
            "exito": (PALETA["verde_suave"], PALETA["verde_texto"]),
            "advertencia": (PALETA["alerta_suave"], PALETA["alerta_texto"]),
            "error": (PALETA["falla_suave"], PALETA["falla_texto"]),
        }
        bg, fg = estilos.get(nivel, estilos["exito"])
        self.lbl_toast.configure(text=mensaje, bg=bg, fg=fg)
        if self._toast_after_id is not None:
            self.root.after_cancel(self._toast_after_id)
        self._toast_after_id = self.root.after(duracion_ms, self._restaurar_toast)

    def _restaurar_toast(self) -> None:
        self._toast_after_id = None
        if self.rol_actual == "cliente":
            txt = f"Terra · Fecha actual: {self.ahora:%Y-%m-%d %H:%M}"
        else:
            txt = f"Reloj simulado en {self.ahora:%Y-%m-%d %H:%M} · Bitácora y tablas sincronizadas."
        self.lbl_toast.configure(text=txt, bg=PALETA["superficie"], fg=PALETA["secundario"])

    def _avanzar_reloj(self, delta: timedelta) -> None:
        self.ahora += delta
        self._refrescar_todo()
        self._mostrar_toast(f"Reloj simulado avanzado a {self.ahora:%Y-%m-%d %H:%M}.", nivel="advertencia")

    def _reiniciar_reloj(self) -> None:
        self.ahora = self.RELOJ_INICIAL
        self._refrescar_todo()
        self._mostrar_toast(f"Reloj reiniciado a {self.ahora:%Y-%m-%d %H:%M}.", nivel="advertencia")

    def _ir_a_hora_reserva_seleccionada(self) -> None:
        reserva = self._obtener_reserva_seleccionada()
        if reserva is None:
            return
        self.ahora = reserva.fecha_hora
        self._refrescar_todo()
        self._mostrar_toast(
            f"Reloj simulado fijado en la hora de la reserva {reserva.uuid[:8]} ({self.ahora:%Y-%m-%d %H:%M}).",
            nivel="exito",
        )

    def _abrir_calendario_cliente(self) -> None:
        try:
            fecha_actual = datetime.strptime(self.var_fecha_cli.get().strip(), "%Y-%m-%d").date()
        except ValueError:
            fecha_actual = self.ahora.date()

        SelectorCalendario(
            parent=self.root,
            fecha_inicial=fecha_actual,
            hoy_simulado=self.ahora.date(),
            al_seleccionar=lambda f: self.var_fecha_cli.set(f.strftime("%Y-%m-%d")),
            titulo="Elige la fecha de tu reserva",
        )

    def _abrir_dialogo_reloj(self) -> None:
        dialogo = tk.Toplevel(self.root)
        dialogo.title("Fijar fecha y hora del reloj simulado")
        dialogo.resizable(False, False)
        dialogo.configure(bg=PALETA["blanco"])
        dialogo.transient(self.root)
        dialogo.grab_set()

        marco = tk.Frame(dialogo, bg=PALETA["blanco"], padx=18, pady=16)
        marco.pack(fill="both", expand=True)

        var_fecha = tk.StringVar(value=self.ahora.strftime("%Y-%m-%d"))
        var_hora = tk.StringVar(value=f"{self.ahora.hour:02d}")
        var_min = tk.StringVar(value=f"{self.ahora.minute:02d}")

        tk.Label(marco, text="Fecha (YYYY-MM-DD):", bg=PALETA["blanco"], fg=PALETA["secundario"], font=("Segoe UI", 9, "bold")).grid(
            row=0, column=0, sticky="w", pady=6
        )
        fila_f = tk.Frame(marco, bg=PALETA["blanco"])
        fila_f.grid(row=0, column=1, sticky="ew", pady=6)
        ttk.Entry(fila_f, textvariable=var_fecha, width=13, style="Terra.TEntry").pack(side="left", padx=(0, 6))

        def abrir_cal() -> None:
            try:
                f_ini = datetime.strptime(var_fecha.get().strip(), "%Y-%m-%d").date()
            except ValueError:
                f_ini = self.ahora.date()
            SelectorCalendario(
                parent=dialogo,
                fecha_inicial=f_ini,
                hoy_simulado=self.ahora.date(),
                al_seleccionar=lambda f: var_fecha.set(f.strftime("%Y-%m-%d")),
                titulo="Fecha del reloj simulado",
            )

        ttk.Button(fila_f, text="Calendario", style="Soft.TButton", command=abrir_cal).pack(side="left")

        tk.Label(marco, text="Hora y minuto:", bg=PALETA["blanco"], fg=PALETA["secundario"], font=("Segoe UI", 9, "bold")).grid(
            row=1, column=0, sticky="w", pady=6
        )
        fila_hm = tk.Frame(marco, bg=PALETA["blanco"])
        fila_hm.grid(row=1, column=1, sticky="w", pady=6)
        ttk.Spinbox(fila_hm, from_=0, to=23, textvariable=var_hora, width=4, format="%02.0f").pack(side="left")
        tk.Label(fila_hm, text=" : ", bg=PALETA["blanco"], font=("Segoe UI", 10, "bold")).pack(side="left")
        ttk.Spinbox(fila_hm, from_=0, to=59, textvariable=var_min, width=4, format="%02.0f").pack(side="left")

        lbl_err = tk.Label(marco, text="", bg=PALETA["blanco"], fg=PALETA["falla_texto"], font=("Segoe UI", 9))
        lbl_err.grid(row=2, column=0, columnspan=2, sticky="w")

        def aplicar() -> None:
            try:
                f = datetime.strptime(var_fecha.get().strip(), "%Y-%m-%d").date()
                h = int(var_hora.get())
                m = int(var_min.get())
                if not (0 <= h <= 23 and 0 <= m <= 59):
                    raise ValueError
                self.ahora = datetime(f.year, f.month, f.day, h, m)
            except ValueError:
                lbl_err.configure(text="Fecha u hora inválida.")
                return
            dialogo.destroy()
            self._refrescar_todo()
            self._mostrar_toast(f"Reloj simulado fijado en {self.ahora:%Y-%m-%d %H:%M}.", nivel="advertencia")

        ttk.Button(marco, text="Aplicar fecha/hora", style="Terra.TButton", command=aplicar).grid(
            row=3, column=0, columnspan=2, pady=(10, 0), sticky="ew"
        )

    def _al_cambiar_modo_correo(self) -> None:
        if self.simular_caida_correo.get():
            self.servicio_correo.ultimo_hubo_falla = True
            self.servicio_correo.ultimo_estado = "ServicioCorreo CAÍDO (RNF05)"
            self._mostrar_toast(
                "Simulación RNF05 activa: las notificaciones fallarán sin abortar reservas ni auditoría.",
                nivel="advertencia",
            )
        else:
            self.servicio_correo.ultimo_hubo_falla = False
            self.servicio_correo.ultimo_estado = "Correo operativo"
            self._mostrar_toast("ServicioCorreo restablecido a modo operativo.", nivel="exito")
        self._actualizar_badge_correo()

    def _actualizar_badge_correo(self) -> None:
        if self.servicio_correo.ultimo_hubo_falla or self.simular_caida_correo.get():
            self.lbl_badge_correo.configure(
                text=f"SMTP: {self.servicio_correo.ultimo_estado}",
                bg=PALETA["falla_suave"],
                fg=PALETA["falla_texto"],
            )
        else:
            self.lbl_badge_correo.configure(
                text=f"SMTP: {self.servicio_correo.ultimo_estado}",
                bg=PALETA["verde_suave"],
                fg=PALETA["verde_texto"],
            )

    def _abrir_modal_politicas(self) -> None:
        modal = tk.Toplevel(self.root)
        modal.title("Políticas y Preguntas Frecuentes — Terra")
        modal.geometry("540x360")
        modal.configure(bg=PALETA["blanco"])
        modal.transient(self.root)
        modal.grab_set()

        marco = tk.Frame(modal, bg=PALETA["blanco"], padx=20, pady=18)
        marco.pack(fill="both", expand=True)

        tk.Label(
            marco,
            text="Políticas de Reserva — Terra",
            bg=PALETA["blanco"],
            fg=PALETA["texto"],
            font=("Georgia", 14, "bold"),
        ).pack(anchor="w", pady=(0, 10))

        preguntas = (
            ("¿Cuál es la tolerancia de llegada? (RF04)",
             "15 minutos para reservas menores a 6 personas y 20 minutos para grupos de 6 o más personas."),
            ("¿Cómo funcionan los strikes por inasistencia? (RF01)",
             "Si no llegas dentro del tiempo de tolerancia, la mesa se libera y se registra 1 strike vigente por 6 meses. Al acumular 3 strikes activos, las nuevas reservas quedan bloqueadas."),
            ("¿Puedo reservar dos mesas a la misma hora? (RF02)",
             "Sí, únicamente en mesas diferentes y siempre que tengas 0 strikes activos."),
            ("¿Puedo recuperar una reserva tras un retraso? (RF10 / RF13)",
             "Tienes una ventana única de 15 minutos posteriores al vencimiento de la tolerancia para solicitar reconciliación en recepción, sujeto a disponibilidad de la mesa."),
        )
        for titulo, desc in preguntas:
            tk.Label(marco, text=titulo, bg=PALETA["blanco"], fg=PALETA["verde_texto"], font=("Segoe UI", 9, "bold"), anchor="w").pack(
                fill="x", pady=(6, 1)
            )
            tk.Label(marco, text=desc, bg=PALETA["blanco"], fg=PALETA["secundario"], font=("Segoe UI", 9), wraplength=490, justify="left", anchor="w").pack(
                fill="x"
            )

        ttk.Button(marco, text="Entendido", style="Terra.TButton", command=modal.destroy).pack(pady=(14, 0), anchor="e")

    # ------------------------------------------------------------------
    # Flujo de 3 pasos del Portal Cliente (CU03 vía ReservaController)
    # ------------------------------------------------------------------
    def _cliente_buscar_disponibilidad(self) -> None:
        for w in self.frame_resultados_disp.winfo_children():
            w.destroy()

        fecha_txt = self.var_fecha_cli.get().strip()
        hora_txt = self.var_hora_cli.get().strip()
        try:
            fecha_base_consulta = datetime.strptime(f"{fecha_txt} {hora_txt}", "%Y-%m-%d %H:%M")
        except ValueError:
            self._mostrar_toast("Fecha u hora inválida. Selecciona una fecha válida (YYYY-MM-DD).", nivel="error")
            return

        try:
            personas = int(self.var_personas_cli.get())
        except (ValueError, tk.TclError):
            self._mostrar_toast("Ingresa un número válido de personas (1 a 10).", nivel="error")
            return

        area_filtro = self.var_area_cli.get()
        areas_objetivo = (
            self.areas
            if area_filtro == "Todas las áreas"
            else [a for a in self.areas if a.nombre_area == area_filtro]
        )

        # Franjas candidatas alrededor de la hora elegida (respetando horario 12:00-22:00)
        horarios_candidatos: list[datetime] = []
        for delta_min in (0, 30, 60):
            cand = fecha_base_consulta + timedelta(minutes=delta_min)
            if cand.strftime("%H:%M") in self.HORARIOS_SERVICIO:
                horarios_candidatos.append(cand)

        tarjetas_mesas: list[tuple[AreaFisica, Mesa, list[datetime]]] = []
        for area in areas_objetivo:
            mesas_hora_elegida = self.reserva_controller.validar_disponibilidad(
                area=area,
                fecha_hora=fecha_base_consulta,
                personas=personas,
            )
            # Evaluar también horarios cercanos por si la mesa está libre en esos turnos
            mapa_horarios_mesa: dict[int, list[datetime]] = {m.numero_mesa: [fecha_base_consulta] for m in mesas_hora_elegida}
            for cand in horarios_candidatos[1:]:
                disp_cand = self.reserva_controller.validar_disponibilidad(
                    area=area,
                    fecha_hora=cand,
                    personas=personas,
                )
                for m in disp_cand:
                    mapa_horarios_mesa.setdefault(m.numero_mesa, []).append(cand)

            for m in area.mesas:
                slots = mapa_horarios_mesa.get(m.numero_mesa)
                if slots:
                    tarjetas_mesas.append((area, m, sorted(slots)))

        if not tarjetas_mesas:
            aviso = self._crear_tarjeta(self.frame_resultados_disp)
            aviso.pack(fill="x")
            tk.Label(
                aviso,
                text=(
                    f"No encontramos mesas disponibles para {personas} persona(s) el {fecha_txt} desde las {hora_txt}.\n"
                    "Prueba cambiando la hora, el área o el tamaño del grupo."
                ),
                bg=PALETA["alerta_suave"],
                fg=PALETA["alerta_texto"],
                font=("Segoe UI", 10, "bold"),
                padx=16,
                pady=14,
                justify="left",
                anchor="w",
            ).pack(fill="x")
            self._mostrar_toast(f"Sin mesas disponibles para {personas} personas a las {hora_txt}.", nivel="advertencia")
            return

        tk.Label(
            self.frame_resultados_disp,
            text=f"Mesas y horarios disponibles para {personas} persona(s) — elige un horario para continuar:",
            bg=PALETA["crema"],
            fg=PALETA["texto"],
            font=("Georgia", 11, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        for area, mesa, slots in tarjetas_mesas:
            tarjeta = self._crear_tarjeta(self.frame_resultados_disp)
            tarjeta.pack(fill="x", pady=(0, 8))
            fila = tk.Frame(tarjeta, bg=PALETA["blanco"], padx=16, pady=12)
            fila.pack(fill="x")

            info = tk.Frame(fila, bg=PALETA["blanco"])
            info.pack(side="left", fill="x", expand=True)
            tk.Label(
                info,
                text=f"Mesa {mesa.numero_mesa} · {area.nombre_area}",
                bg=PALETA["blanco"],
                fg=PALETA["texto"],
                font=("Georgia", 11, "bold"),
            ).pack(anchor="w")
            tk.Label(
                info,
                text=f"Capacidad: {mesa.capacidad_minima} a {mesa.capacidad_maxima} personas · Tolerancia {self.politica.obtener_tolerancia(personas)} min",
                bg=PALETA["blanco"],
                fg=PALETA["secundario"],
                font=("Segoe UI", 9),
            ).pack(anchor="w")

            btns_hora = tk.Frame(fila, bg=PALETA["blanco"])
            btns_hora.pack(side="right")
            for slot in slots:
                es_principal = slot == fecha_base_consulta
                tk.Button(
                    btns_hora,
                    text=slot.strftime("%H:%M"),
                    bg=PALETA["verde"] if es_principal else PALETA["verde_suave"],
                    fg="#FFFFFF" if es_principal else PALETA["verde_texto"],
                    activebackground=PALETA["verde_hover"],
                    activeforeground="#FFFFFF",
                    font=("Segoe UI", 9, "bold"),
                    relief="flat",
                    padx=12,
                    pady=6,
                    cursor="hand2",
                    command=lambda a=area, m=mesa, s=slot, p=personas: self._cliente_seleccionar_mesa_horario(a, m, s, p),
                ).pack(side="left", padx=3)

        self._mostrar_toast(f"{len(tarjetas_mesas)} opción(es) de mesa disponibles.", nivel="exito")

    def _cliente_seleccionar_mesa_horario(
        self,
        area: AreaFisica,
        mesa: Mesa,
        fecha_hora: datetime,
        personas: int,
    ) -> None:
        self._seleccion_paso2 = (area, mesa, fecha_hora, personas)
        tolerancia = self.politica.obtener_tolerancia(personas)
        self.lbl_resumen_paso2.configure(
            text=(
                f"Fecha: {fecha_hora:%Y-%m-%d}   ·   Hora: {fecha_hora:%H:%M}   ·   Personas: {personas}\n"
                f"Mesa {mesa.numero_mesa} · {area.nombre_area}   ·   Tolerancia de llegada: {tolerancia} min"
            )
        )
        self.lbl_error_paso2.grid_remove()
        self.var_acepta_politica_cli.set(False)
        self._actualizar_clientes_combo()
        self._alternar_modo_datos_cliente()
        self._ir_a_paso_cliente(2)

    def _alternar_modo_datos_cliente(self) -> None:
        if self.var_modo_cliente.get() == "precargado":
            self.subpanel_cli_nuevo.grid_remove()
            self.subpanel_cli_precargado.grid()
        else:
            self.subpanel_cli_precargado.grid_remove()
            self.subpanel_cli_nuevo.grid()

    def _cliente_confirmar_reserva(self) -> None:
        if self._seleccion_paso2 is None:
            self._ir_a_paso_cliente(1)
            return
        area, mesa, fecha_hora, personas = self._seleccion_paso2

        if self.var_modo_cliente.get() == "precargado":
            cliente = self.clientes[max(0, self.cmb_cliente_cli.current())]
        else:
            nombre = self.var_nuevo_nombre.get().strip()
            tel = self.var_nuevo_tel.get().strip()
            correo = self.var_nuevo_correo.get().strip()
            if not nombre or not tel or not correo:
                self.lbl_error_paso2.configure(
                    text="Por favor completa tu nombre completo, teléfono y correo electrónico."
                )
                self.lbl_error_paso2.grid(row=6, column=0, sticky="ew", pady=(0, 8))
                return
            cliente = Cliente(
                id_cliente=f"CLI-{len(self.clientes) + 1:03d}",
                nombre_completo=nombre,
                telefono=tel,
                correo_electronico=correo,
                strikes=[],
            )
            self.clientes.append(cliente)
            self._actualizar_clientes_combo()
            self.cmb_cliente_cli.current(len(self.clientes) - 1)
            self.var_modo_cliente.set("precargado")
            self._alternar_modo_datos_cliente()
            self.var_nuevo_nombre.set("")
            self.var_nuevo_tel.set("")
            self.var_nuevo_correo.set("")

        acepta = bool(self.var_acepta_politica_cli.get())
        try:
            reserva = self.reserva_controller.crear_reserva_rapida(
                cliente=cliente,
                mesa=mesa,
                fecha_hora=fecha_hora,
                personas=personas,
                acepta_politica=acepta,
                ahora=self.ahora,
            )
        except ValueError as exc:
            self.lbl_error_paso2.configure(text=f"No se pudo completar la reserva: {exc}")
            self.lbl_error_paso2.grid(row=6, column=0, sticky="ew", pady=(0, 8))
            self._mostrar_toast(str(exc), nivel="error")
            return

        # Sincronizar con Recepción, Auditoría y Bandeja de Correo
        self.lbl_error_paso2.grid_remove()
        self.reservas_sesion.insert(0, reserva)
        self.reserva_activa = reserva
        self.ultima_reserva_confirmada = reserva
        self._refrescar_todo()

        # Actualizar Paso 3
        self.lbl_subtitulo_paso3.configure(
            text=(
                f"{cliente.nombre_completo} · Mesa {mesa.numero_mesa} ({area.nombre_area}) · "
                f"{fecha_hora:%Y-%m-%d %H:%M} · {personas} persona(s)"
            )
        )
        self.lbl_uuid_paso3.configure(text=reserva.uuid)

        if self.servicio_correo.ultimo_hubo_falla:
            self.lbl_correo_paso3.configure(
                text="Aviso SMTP (RNF05): El servicio de correo está temporalmente caído, pero tu reserva y auditoría quedaron confirmadas y registradas.",
                bg=PALETA["alerta_suave"],
                fg=PALETA["alerta_texto"],
            )
            self._mostrar_toast(
                f"Reserva {reserva.uuid[:8]} confirmada (correo pendiente por RNF05).",
                nivel="advertencia",
            )
        else:
            self.lbl_correo_paso3.configure(
                text=f"Confirmación enviada a {cliente.correo_electronico}.",
                bg=PALETA["verde_suave"],
                fg=PALETA["verde_texto"],
            )
            self._mostrar_toast(
                f"¡Reserva {reserva.uuid[:8]} confirmada! Correo enviado a {cliente.correo_electronico}.",
                nivel="exito",
            )

        self.lbl_recordatorio_paso3.configure(
            text=(
                f"Recuerda presentar tu código en recepción. Tolerancia asignada: {reserva.tolerancia_minutos} min "
                "(15 min estándar / 20 min grupos de 6+)."
            )
        )
        self._ir_a_paso_cliente(3)

    def _cliente_reiniciar_flujo(self) -> None:
        self._seleccion_paso2 = None
        for w in self.frame_resultados_disp.winfo_children():
            w.destroy()
        self._ir_a_paso_cliente(1)
        self._cliente_buscar_disponibilidad()

    # ------------------------------------------------------------------
    # Acciones CU01 y Búsqueda Flexible (RecepcionController)
    # ------------------------------------------------------------------
    def _obtener_reserva_seleccionada(self) -> Reserva | None:
        seleccion = self.tree_reservas.selection()
        if not seleccion:
            self._mostrar_toast("Selecciona una reserva en la tabla de Recepción.", nivel="advertencia")
            return None
        return self.recepcion_controller.buscar_reserva(seleccion[0])

    @staticmethod
    def _normalizar_digitos(texto: str) -> str:
        return re.sub(r"\D", "", texto)

    def _buscar_coincidencias_flexibles(self, criterio: str) -> list[Reserva]:
        consulta = criterio.strip().lower()
        digitos_consulta = self._normalizar_digitos(criterio)
        coincidencias: list[Reserva] = []
        for r in self.reservas_sesion:
            uuid_lower = r.uuid.lower()
            if uuid_lower == consulta or uuid_lower.startswith(consulta):
                coincidencias.append(r)
                continue
            if r.cliente is not None:
                if consulta in r.cliente.nombre_completo.lower():
                    coincidencias.append(r)
                    continue
                if digitos_consulta and digitos_consulta in self._normalizar_digitos(r.cliente.telefono):
                    coincidencias.append(r)
                    continue
                if consulta in r.cliente.telefono.lower():
                    coincidencias.append(r)
        return coincidencias

    def _accion_buscar_reserva(self) -> None:
        criterio = self.var_busqueda.get().strip()
        if not criterio:
            self._refrescar_tabla_reservas()
            self._mostrar_toast("Mostrando todas las reservas.", nivel="exito")
            return

        encontrada = self.recepcion_controller.buscar_reserva(criterio)
        if encontrada is not None:
            self._refrescar_tabla_reservas(filtro=[encontrada])
            self._seleccionar_en_tabla(encontrada)
            nombre = encontrada.cliente.nombre_completo if encontrada.cliente else "—"
            self._mostrar_toast(f"Reserva encontrada: {encontrada.uuid[:8]} ({nombre}).", nivel="exito")
            return

        coincidencias = self._buscar_coincidencias_flexibles(criterio)
        if not coincidencias:
            self._refrescar_tabla_reservas(filtro=[])
            self._mostrar_toast(f"No se encontraron reservas que coincidan con '{criterio}'.", nivel="error")
            return

        primera = self.recepcion_controller.buscar_reserva(coincidencias[0].uuid) or coincidencias[0]
        self._refrescar_tabla_reservas(filtro=coincidencias)
        self._seleccionar_en_tabla(primera)
        self._mostrar_toast(f"Se encontraron {len(coincidencias)} coincidencia(s) para '{criterio}'.", nivel="exito")

    def _seleccionar_en_tabla(self, reserva: Reserva) -> None:
        if self.tree_reservas.exists(reserva.uuid):
            self.tree_reservas.selection_set(reserva.uuid)
            self.tree_reservas.focus(reserva.uuid)
            self.tree_reservas.see(reserva.uuid)
        self.reserva_activa = reserva
        self._refrescar_auditoria()
        self._actualizar_estado_botones_recepcion()

    def _limpiar_busqueda(self) -> None:
        self.var_busqueda.set("")
        self._refrescar_tabla_reservas()
        self._mostrar_toast("Listado completo de reservas restaurado.", nivel="exito")

    def _al_seleccionar_reserva(self, _evento) -> None:
        seleccion = self.tree_reservas.selection()
        if not seleccion:
            self.reserva_activa = None
            self._refrescar_auditoria()
            self._actualizar_estado_botones_recepcion()
            return
        encontrada = self.recepcion_controller.buscar_reserva(seleccion[0])
        if encontrada is not None:
            self.reserva_activa = encontrada
            self._refrescar_auditoria()
        self._actualizar_estado_botones_recepcion()

    def _actualizar_estado_botones_recepcion(self) -> None:
        seleccion = self.tree_reservas.selection()
        reserva = self.recepcion_controller.buscar_reserva(seleccion[0]) if seleccion else None

        if reserva is None:
            self.btn_checkin.configure(state="disabled")
            self.btn_reconciliar.configure(state="disabled")
            self.btn_ajustar_capacidad.configure(state="disabled")
            self.btn_cancelar_admin.configure(state="disabled")
            return

        if reserva.estado == EstadoReserva.CONFIRMADA:
            self.btn_checkin.configure(state="normal")
            self.btn_ajustar_capacidad.configure(state="normal")
            self.btn_cancelar_admin.configure(state="normal")
            self.btn_reconciliar.configure(state="disabled")
        elif reserva.estado == EstadoReserva.CANCELADA_INASISTENCIA:
            self.btn_checkin.configure(state="disabled")
            self.btn_ajustar_capacidad.configure(state="disabled")
            self.btn_cancelar_admin.configure(state="disabled")
            puede_reconciliar = reserva.evaluar_reconciliacion(self.ahora)
            self.btn_reconciliar.configure(state="normal" if puede_reconciliar else "disabled")
        else:
            # Estados finales: CUMPLIDA, RECONCILIADA, CANCELADA_ADMIN
            self.btn_checkin.configure(state="disabled")
            self.btn_reconciliar.configure(state="disabled")
            self.btn_ajustar_capacidad.configure(state="disabled")
            self.btn_cancelar_admin.configure(state="disabled")

    def _accion_check_in(self) -> None:
        reserva = self._obtener_reserva_seleccionada()
        if reserva is None:
            return

        # Validación de check-in anticipado (habilitado 30 min antes de la hora reservada)
        if self.ahora < reserva.fecha_hora - timedelta(minutes=30):
            fecha_txt = reserva.fecha_hora.strftime("%Y-%m-%d")
            hora_txt = reserva.fecha_hora.strftime("%H:%M")
            self._mostrar_toast(
                (
                    f"Aún no es hora del check-in: la reserva es para el {fecha_txt} a las {hora_txt}. "
                    "El check-in se habilita 30 minutos antes (puedes usar 'Ir a hora de reserva' para simular su llegada)."
                ),
                nivel="advertencia",
                duracion_ms=8500,
            )
            return

        ok = self.recepcion_controller.procesar_check_in(reserva=reserva, ahora=self.ahora)
        self.reserva_activa = reserva
        self._refrescar_todo()
        if ok:
            self._mostrar_toast(f"Check-in exitoso (RF03): {reserva.uuid[:8]} -> {reserva.estado.value}.", nivel="exito")
        else:
            strikes = reserva.cliente.contar_strikes_activos(self.ahora) if reserva.cliente else 0
            self._mostrar_toast(
                f"Check-in no completado: estado {reserva.estado.value} (strikes activos: {strikes}).",
                nivel="error",
            )

    def _accion_reconciliar(self) -> None:
        reserva = self._obtener_reserva_seleccionada()
        if reserva is None:
            return
        if reserva.estado in {
            EstadoReserva.CUMPLIDA,
            EstadoReserva.RECONCILIADA,
            EstadoReserva.CANCELADA_ADMIN,
        } or reserva.estado != EstadoReserva.CANCELADA_INASISTENCIA:
            self._mostrar_toast(
                f"No es posible reconciliar una reserva en estado {reserva.estado.value}.",
                nivel="advertencia",
            )
            self._actualizar_estado_botones_recepcion()
            return
        if not reserva.evaluar_reconciliacion(self.ahora):
            self._mostrar_toast(
                f"La ventana de 15 min para reconciliar la reserva {reserva.uuid[:8]} ya venció (RF13).",
                nivel="advertencia",
            )
            self._actualizar_estado_botones_recepcion()
            return
        motivo = simpledialog.askstring(
            "Reconciliar inasistencia (RF10)",
            "Motivo de la demora del cliente:",
            parent=self.root,
        )
        if not motivo or not motivo.strip():
            return
        ok = self.recepcion_controller.reconciliar_asistencia(
            reserva=reserva,
            motivo_demora=motivo.strip(),
            ahora=self.ahora,
        )
        self.reserva_activa = reserva
        self._refrescar_todo()
        if ok:
            nivel = "advertencia" if self.servicio_correo.ultimo_hubo_falla else "exito"
            self._mostrar_toast(
                f"Reconciliación exitosa: {reserva.uuid[:8]} -> RECONCILIADA · {self.servicio_correo.ultimo_estado}",
                nivel=nivel,
            )
        else:
            self._mostrar_toast(
                "No fue posible reconciliar (estado inválido, ventana de 15 min vencida o mesa ocupada).",
                nivel="error",
            )

    def _accion_ajustar_capacidad(self) -> None:
        reserva = self._obtener_reserva_seleccionada()
        if reserva is None:
            return
        if reserva.estado in {
            EstadoReserva.CUMPLIDA,
            EstadoReserva.RECONCILIADA,
            EstadoReserva.CANCELADA_ADMIN,
        } or reserva.estado != EstadoReserva.CONFIRMADA:
            self._mostrar_toast(
                f"No se puede ajustar capacidad en estado {reserva.estado.value}.",
                nivel="advertencia",
            )
            self._actualizar_estado_botones_recepcion()
            return
        extra = simpledialog.askinteger(
            "Ajustar capacidad (RF14)",
            "Cantidad de personas adicionales:",
            minvalue=1,
            maxvalue=10,
            parent=self.root,
        )
        if extra is None:
            return
        area = self._mapa_mesas_area.get(reserva.mesa.numero_mesa, self.areas[0])
        ok = self.recepcion_controller.ajustar_capacidad(
            reserva=reserva,
            area=area,
            personas_extra=extra,
        )
        self.reserva_activa = reserva
        self._refrescar_todo()
        if ok:
            self._mostrar_toast(
                f"Capacidad ajustada: {reserva.cantidad_personas} personas en Mesa {reserva.mesa.numero_mesa}.",
                nivel="exito",
            )
        else:
            self._mostrar_toast(
                f"Sin capacidad para {reserva.cantidad_personas + extra} pax en {area.nombre_area}; cupo conservado ({reserva.cantidad_personas}).",
                nivel="advertencia",
            )

    def _accion_cancelar_admin(self) -> None:
        reserva = self._obtener_reserva_seleccionada()
        if reserva is None:
            return
        if reserva.estado in {
            EstadoReserva.CUMPLIDA,
            EstadoReserva.RECONCILIADA,
            EstadoReserva.CANCELADA_ADMIN,
        } or reserva.estado != EstadoReserva.CONFIRMADA:
            self._mostrar_toast(
                f"La reserva en estado {reserva.estado.value} no admite cancelación administrativa.",
                nivel="advertencia",
            )
            self._actualizar_estado_botones_recepcion()
            return
        motivo = simpledialog.askstring(
            "Cancelación administrativa (RF11)",
            "Motivo de la cancelación administrativa:",
            parent=self.root,
        )
        if not motivo or not motivo.strip():
            return
        self.recepcion_controller.cancelar_admin(
            reserva=reserva,
            motivo=motivo.strip(),
            ahora=self.ahora,
        )
        self.reserva_activa = reserva
        self._refrescar_todo()
        self._mostrar_toast(
            f"Cancelación administrativa completada para {reserva.uuid[:8]} (0 strikes generados).",
            nivel="advertencia",
        )

    # ------------------------------------------------------------------
    # Portapapeles y refresco integral
    # ------------------------------------------------------------------
    def _copiar_al_portapapeles(self, codigo: str) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(codigo)
        self.root.update_idletasks()
        self._mostrar_toast(f"Código UUID copiado al portapapeles: {codigo}", nivel="exito")

    def _copiar_ultimo_uuid(self) -> None:
        if self.ultima_reserva_confirmada is not None:
            self._copiar_al_portapapeles(self.ultima_reserva_confirmada.uuid)

    def _copiar_uuid_seleccionado(self) -> None:
        reserva = self._obtener_reserva_seleccionada()
        if reserva is not None:
            self._copiar_al_portapapeles(reserva.uuid)

    def _actualizar_clientes_combo(self) -> None:
        idx_previo = max(0, self.cmb_cliente_cli.current())
        valores = [
            f"{c.nombre_completo} · {c.telefono} · {c.contar_strikes_activos(self.ahora)} strikes"
            for c in self.clientes
        ]
        self.cmb_cliente_cli["values"] = valores
        if valores:
            self.cmb_cliente_cli.current(min(idx_previo, len(valores) - 1))

    def _refrescar_todo(self) -> None:
        self.lbl_reloj_cliente.configure(text=f"Fecha actual: {self.ahora:%Y-%m-%d %H:%M}")
        self.lbl_reloj_admin.configure(text=self.ahora.strftime("%Y-%m-%d %H:%M"))
        self._actualizar_badge_correo()
        self._actualizar_clientes_combo()
        self._refrescar_tabla_reservas()
        self._refrescar_bandeja_correo()
        self._refrescar_auditoria()
        self._refrescar_mesas()
        self._actualizar_estado_botones_recepcion()

    def _refrescar_tabla_reservas(self, filtro: list[Reserva] | None = None) -> None:
        seleccion_actual = self.reserva_activa.uuid if self.reserva_activa is not None else None
        for item in self.tree_reservas.get_children():
            self.tree_reservas.delete(item)

        lista = filtro if filtro is not None else self.reservas_sesion
        for r in lista:
            nombre_cli = r.cliente.nombre_completo if r.cliente is not None else "—"
            tel_cli = r.cliente.telefono if r.cliente is not None else "—"
            strikes_cli = r.cliente.contar_strikes_activos(self.ahora) if r.cliente is not None else 0
            self.tree_reservas.insert(
                "",
                "end",
                iid=r.uuid,
                tags=(r.estado.value,),
                values=(
                    r.uuid[:8],
                    nombre_cli,
                    tel_cli,
                    f"Mesa {r.mesa.numero_mesa}",
                    r.cantidad_personas,
                    r.fecha_hora.strftime("%Y-%m-%d %H:%M"),
                    f"{r.tolerancia_minutos} min",
                    r.estado.value,
                    strikes_cli,
                ),
            )
        if seleccion_actual and self.tree_reservas.exists(seleccion_actual):
            self.tree_reservas.selection_set(seleccion_actual)
            self.tree_reservas.focus(seleccion_actual)
            self.tree_reservas.see(seleccion_actual)
        self._actualizar_estado_botones_recepcion()

    def _refrescar_bandeja_correo(self) -> None:
        for item in self.tree_correos.get_children():
            self.tree_correos.delete(item)
        for correo in self.servicio_correo.historial:
            tag = "FALLIDO" if "FALLIDO" in correo["estado"] else "ENVIADO"
            self.tree_correos.insert(
                "",
                "end",
                tags=(tag,),
                values=(
                    correo["fecha_hora"],
                    correo["destinatario"],
                    correo["cliente"],
                    correo["tipo"],
                    correo["uuid_reserva"][:8],
                    correo["estado"],
                    correo["detalle"],
                ),
            )
        total = len(self.servicio_correo.historial)
        self.botones_subadmin["correo"].configure(text=f"Bandeja de Correo ({total})")

    def _refrescar_auditoria(self) -> None:
        for item in self.tree_auditoria.get_children():
            self.tree_auditoria.delete(item)

        registros: list[tuple[datetime, str, str, str, str]] = []
        if self.var_modo_auditoria.get() == "seleccionada" and self.reserva_activa is not None:
            for reg in reversed(self.reserva_activa.auditorias):
                registros.append(
                    (
                        reg.fecha_hora,
                        self.reserva_activa.uuid[:8],
                        reg.tipo_operacion,
                        reg.motivo,
                        reg.detalle_cambio,
                    )
                )
        else:
            eventos = []
            for pos_reserva, r in enumerate(self.reservas_sesion):
                for idx, reg in enumerate(r.auditorias):
                    eventos.append((reg.fecha_hora, -pos_reserva, idx, r.uuid[:8], reg))
            eventos.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
            for fecha_hora, _, _, uuid_corto, reg in eventos:
                registros.append((fecha_hora, uuid_corto, reg.tipo_operacion, reg.motivo, reg.detalle_cambio))

        for fecha_hora, uuid_corto, tipo, motivo, detalle in registros:
            self.tree_auditoria.insert(
                "",
                "end",
                values=(
                    fecha_hora.strftime("%Y-%m-%d %H:%M"),
                    uuid_corto,
                    tipo,
                    motivo,
                    detalle,
                ),
            )

    def _refrescar_mesas(self) -> None:
        for item in self.tree_mesas.get_children():
            self.tree_mesas.delete(item)
        for area in self.areas:
            for mesa in area.mesas:
                libre = mesa.esta_disponible(self.ahora, mesa.capacidad_minima)
                tag = "DISPONIBLE" if libre else "OCUPADA"
                estado_txt = "Disponible" if libre else f"Ocupada ({self.ahora:%H:%M})"
                self.tree_mesas.insert(
                    "",
                    "end",
                    tags=(tag,),
                    values=(
                        area.nombre_area,
                        f"Mesa {mesa.numero_mesa}",
                        f"{mesa.capacidad_minima}-{mesa.capacidad_maxima}",
                        estado_txt,
                    ),
                )


def main() -> None:
    """Punto de entrada de la interfaz gráfica Terra."""
    root = tk.Tk()
    TerraMVPApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
