import math
import random
import tkinter as tk
from tkinter import messagebox, ttk

try:
    import winsound
except ImportError:
    winsound = None

from database import DatabaseManager

PALETA_RUEDA = [
    "#3B82F6",  # Azul eléctrico
    "#06B6D4",  # Cian brillante
    "#10B981",  # Esmeralda
    "#F59E0B",  # Ámbar
    "#8B5CF6",  # Violeta
    "#EC4899",  # Magenta
    "#F97316",  # Naranja vivo
    "#14B8A6",  # Turquesa
]


class RuletaApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Ruleta Interactiva — Números, Nombres y Grupos")
        self.geometry("1040x680")
        self.minsize(920, 620)
        self.configure(bg="#0B1120")

        try:
            self.db = DatabaseManager()
            estado_db = f"SQL Server: {self.db.database} (Conectado)"
        except Exception as exc:
            messagebox.showerror(
                "Error de conexión a SQL Server",
                f"No se pudo conectar a SQL Server.\nVerifica que el servicio esté encendido y que exista RuletaDB.\n\nDetalle: {exc}",
            )
            self.destroy()
            return

        self.estado_db_texto = estado_db
        self.protocol("WM_DELETE_WINDOW", self._al_cerrar)

        self.modo_var = tk.StringVar(value="nombres")
        self.objetivo_var = tk.StringVar(value="individual")  # 'individual' o 'grupo'
        self.excluir_ganadores_var = tk.BooleanVar(value=False)
        self.excluidos_por_clave: dict[tuple[str, str], set[str]] = {}

        self.angulo_actual = 0.0
        self.girando = False
        self.velocidad_angular = 0.0
        self._paso_sonido = 0
        self.indice_ganador: int | None = None
        self.mostrar_anuncio_central = False
        self.opciones_ruleta: list[tuple[str, str]] = []
        self._elementos_cache: list[tuple[int, str]] = []
        self._grupos_cache: list[tuple[int, str, list[str]]] = []

        self._configurar_estilos()
        self._construir_ui()
        self.refrescar_todo()

    def _al_cerrar(self):
        if hasattr(self, "db") and self.db:
            self.db.cerrar()
        self.destroy()

    def _sonar_tick(self):
        if winsound is not None:
            try:
                winsound.Beep(780, 18)
            except Exception:
                pass

    def _sonar_ganador(self):
        if winsound is not None:
            try:
                winsound.Beep(880, 90)
                winsound.Beep(1175, 140)
            except Exception:
                pass

    def _configurar_estilos(self):
        estilo = ttk.Style(self)
        estilo.theme_use("clam")

        bg_oscuro = "#0B1120"
        card_oscuro = "#111827"
        texto_claro = "#F8FAFC"
        texto_suave = "#94A3B8"
        acento = "#06B6D4"

        estilo.configure("TFrame", background=bg_oscuro)
        estilo.configure("Card.TFrame", background=card_oscuro, relief="flat")
        estilo.configure("TLabel", background=bg_oscuro, foreground=texto_claro, font=("Segoe UI", 10))
        estilo.configure("Card.TLabel", background=card_oscuro, foreground=texto_claro, font=("Segoe UI", 10))
        estilo.configure(
            "Titulo.TLabel",
            background=bg_oscuro,
            foreground="#38BDF8",
            font=("Segoe UI", 17, "bold"),
        )
        estilo.configure(
            "EstadoDB.TLabel",
            background=bg_oscuro,
            foreground="#34D399",
            font=("Segoe UI", 9, "bold"),
        )
        estilo.configure(
            "Resultado.TLabel",
            background=card_oscuro,
            foreground="#FBBF24",
            font=("Segoe UI", 15, "bold"),
        )
        estilo.configure(
            "SubResultado.TLabel",
            background=card_oscuro,
            foreground=texto_suave,
            font=("Segoe UI", 9),
        )
        estilo.configure("TRadiobutton", background=bg_oscuro, foreground=texto_claro, font=("Segoe UI", 10))
        estilo.map("TRadiobutton", background=[("active", bg_oscuro)])

        estilo.configure("TCheckbutton", background=card_oscuro, foreground=texto_claro, font=("Segoe UI", 9, "bold"))
        estilo.map("TCheckbutton", background=[("active", card_oscuro)])

        estilo.configure(
            "TButton",
            background="#1E293B",
            foreground=texto_claro,
            borderwidth=0,
            font=("Segoe UI", 9, "bold"),
            padding=6,
        )
        estilo.map(
            "TButton",
            background=[("active", "#334155"), ("disabled", "#0F172A")],
            foreground=[("disabled", "#64748B")],
        )

        estilo.configure(
            "Accion.TButton",
            background=acento,
            foreground="#06283D",
            borderwidth=0,
            font=("Segoe UI", 11, "bold"),
            padding=9,
        )
        estilo.map(
            "Accion.TButton",
            background=[("active", "#22D3EE"), ("disabled", "#155E75")],
        )

        estilo.configure(
            "Aceptar.TButton",
            background="#FBBF24",
            foreground="#111827",
            borderwidth=0,
            font=("Segoe UI", 11, "bold"),
            padding=9,
        )
        estilo.map(
            "Aceptar.TButton",
            background=[("active", "#FDE047")],
        )

        estilo.configure("TNotebook", background=bg_oscuro, borderwidth=0)
        estilo.configure(
            "TNotebook.Tab",
            background="#1E293B",
            foreground=texto_suave,
            padding=(12, 6),
            font=("Segoe UI", 10, "bold"),
        )
        estilo.map(
            "TNotebook.Tab",
            background=[("selected", acento)],
            foreground=[("selected", "#06283D")],
        )

        estilo.configure(
            "Treeview",
            background=card_oscuro,
            foreground=texto_claro,
            fieldbackground=card_oscuro,
            borderwidth=0,
            rowheight=24,
            font=("Segoe UI", 9),
        )
        estilo.configure(
            "Treeview.Heading",
            background="#1E293B",
            foreground="#38BDF8",
            font=("Segoe UI", 9, "bold"),
        )
        estilo.map("Treeview", background=[("selected", "#0284C7")])

    def _construir_ui(self):
        top_bar = ttk.Frame(self, padding=(20, 14, 20, 8))
        top_bar.pack(fill="x")

        bloque_titulo = ttk.Frame(top_bar)
        bloque_titulo.pack(side="left")
        ttk.Label(bloque_titulo, text="Ruleta de Sorteo", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(bloque_titulo, text=self.estado_db_texto, style="EstadoDB.TLabel").pack(anchor="w")

        controles_top = ttk.Frame(top_bar)
        controles_top.pack(side="right")

        ttk.Label(controles_top, text="Modo:").pack(side="left", padx=(0, 6))
        ttk.Radiobutton(
            controles_top, text="Nombres", variable=self.modo_var, value="nombres", command=self.refrescar_todo
        ).pack(side="left", padx=4)
        ttk.Radiobutton(
            controles_top, text="Números", variable=self.modo_var, value="numeros", command=self.refrescar_todo
        ).pack(side="left", padx=(4, 14))

        ttk.Label(controles_top, text="Sortear:").pack(side="left", padx=(0, 6))
        ttk.Radiobutton(
            controles_top, text="Individual", variable=self.objetivo_var, value="individual", command=self._al_cambiar_objetivo
        ).pack(side="left", padx=4)
        ttk.Radiobutton(
            controles_top, text="Grupo al azar", variable=self.objetivo_var, value="grupo", command=self._al_cambiar_objetivo
        ).pack(side="left", padx=4)

        main_pane = ttk.Frame(self, padding=(20, 6, 20, 18))
        main_pane.pack(fill="both", expand=True)
        main_pane.columnconfigure(0, weight=3)
        main_pane.columnconfigure(1, weight=2)
        main_pane.rowconfigure(0, weight=1)

        left_card = ttk.Frame(main_pane, style="Card.TFrame", padding=16)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        self.canvas = tk.Canvas(left_card, width=440, height=440, bg="#111827", highlightthickness=0)
        self.canvas.pack(expand=True)

        self.btn_girar = ttk.Button(left_card, text="GIRAR RULETA", style="Accion.TButton", command=self.iniciar_giro)
        self.btn_girar.pack(pady=(6, 8))

        fila_exclusion = ttk.Frame(left_card, style="Card.TFrame")
        fila_exclusion.pack(pady=(0, 8))

        ttk.Checkbutton(
            fila_exclusion,
            text="Excluir ganadores ya sorteados",
            variable=self.excluir_ganadores_var,
            command=self._al_cambiar_exclusion,
        ).pack(side="left", padx=(0, 10))

        ttk.Button(fila_exclusion, text="Restaurar todos", command=self.restaurar_excluidos).pack(side="left")

        self.lbl_resultado = ttk.Label(left_card, text="Listo para sortear", style="Resultado.TLabel")
        self.lbl_resultado.pack()

        self.lbl_detalle = ttk.Label(
            left_card,
            text="Selecciona un modo y pulsa Girar Ruleta",
            style="SubResultado.TLabel",
            wraplength=440,
            justify="center",
        )
        self.lbl_detalle.pack(pady=(2, 0))

        self.btn_aceptar = ttk.Button(
            left_card,
            text="Aceptar y continuar",
            style="Aceptar.TButton",
            command=self.aceptar_y_continuar,
        )
        self.btn_aceptar.pack(pady=(8, 0))
        self.btn_aceptar.pack_forget()

        right_notebook = ttk.Notebook(main_pane)
        right_notebook.grid(row=0, column=1, sticky="nsew")

        self.tab_elementos = ttk.Frame(right_notebook, padding=12)
        self.tab_grupos = ttk.Frame(right_notebook, padding=12)
        self.tab_historial = ttk.Frame(right_notebook, padding=12)

        right_notebook.add(self.tab_elementos, text="Elementos")
        right_notebook.add(self.tab_grupos, text="Grupos")
        right_notebook.add(self.tab_historial, text="Historial")

        self._construir_tab_elementos()
        self._construir_tab_grupos()
        self._construir_tab_historial()

    def _construir_tab_elementos(self):
        ttk.Label(self.tab_elementos, text="Agregar nombre o número al modo activo:").pack(anchor="w")

        fila_add = ttk.Frame(self.tab_elementos)
        fila_add.pack(fill="x", pady=(6, 10))

        self.entry_elemento = ttk.Entry(fila_add)
        self.entry_elemento.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.entry_elemento.bind("<Return>", lambda _e: self.agregar_elemento())

        ttk.Button(fila_add, text="Agregar", command=self.agregar_elemento).pack(side="left")

        self.listbox_elementos = tk.Listbox(
            self.tab_elementos,
            height=16,
            font=("Segoe UI", 10),
            bg="#0F172A",
            fg="#F8FAFC",
            selectbackground="#06B6D4",
            selectforeground="#06283D",
            highlightthickness=0,
            relief="flat",
        )
        self.listbox_elementos.pack(fill="both", expand=True)

        ttk.Button(self.tab_elementos, text="Eliminar seleccionado", command=self.eliminar_elemento).pack(
            fill="x", pady=(8, 0)
        )

    def _construir_tab_grupos(self):
        ttk.Label(self.tab_grupos, text="Nombre del nuevo grupo:").pack(anchor="w")
        self.entry_grupo = ttk.Entry(self.tab_grupos)
        self.entry_grupo.pack(fill="x", pady=(4, 8))

        ttk.Label(self.tab_grupos, text="Selecciona integrantes del modo activo:").pack(anchor="w")
        self.listbox_candidatos = tk.Listbox(
            self.tab_grupos,
            selectmode="multiple",
            height=6,
            font=("Segoe UI", 9),
            exportselection=False,
            bg="#0F172A",
            fg="#F8FAFC",
            selectbackground="#06B6D4",
            selectforeground="#06283D",
            highlightthickness=0,
            relief="flat",
        )
        self.listbox_candidatos.pack(fill="x", pady=(4, 6))

        ttk.Button(self.tab_grupos, text="Crear grupo manual", command=self.crear_grupo).pack(fill="x", pady=(0, 6))

        fila_auto = ttk.Frame(self.tab_grupos)
        fila_auto.pack(fill="x", pady=(0, 10))
        ttk.Label(fila_auto, text="Tamaño auto:").pack(side="left", padx=(0, 6))
        self.spin_tamano_grupo = tk.Spinbox(
            fila_auto,
            from_=2,
            to=25,
            width=4,
            bg="#0F172A",
            fg="#F8FAFC",
            buttonbackground="#1E293B",
            relief="flat",
        )
        self.spin_tamano_grupo.delete(0, tk.END)
        self.spin_tamano_grupo.insert(0, "3")
        self.spin_tamano_grupo.pack(side="left", padx=(0, 8))
        ttk.Button(fila_auto, text="Generar grupos", command=self.generar_grupos_auto).pack(
            side="left", fill="x", expand=True
        )

        ttk.Label(self.tab_grupos, text="Grupos creados:").pack(anchor="w")
        self.listbox_grupos = tk.Listbox(
            self.tab_grupos,
            height=6,
            font=("Segoe UI", 9),
            bg="#0F172A",
            fg="#F8FAFC",
            selectbackground="#06B6D4",
            selectforeground="#06283D",
            highlightthickness=0,
            relief="flat",
        )
        self.listbox_grupos.pack(fill="both", expand=True, pady=(4, 6))

        ttk.Button(self.tab_grupos, text="Eliminar grupo seleccionado", command=self.eliminar_grupo).pack(fill="x")

    def _construir_tab_historial(self):
        columnas = ("modo", "tipo", "resultado", "fecha")
        self.tree_historial = ttk.Treeview(self.tab_historial, columns=columnas, show="headings", height=16)
        self.tree_historial.heading("modo", text="Modo")
        self.tree_historial.heading("tipo", text="Tipo")
        self.tree_historial.heading("resultado", text="Resultado")
        self.tree_historial.heading("fecha", text="Fecha")

        self.tree_historial.column("modo", width=70, anchor="center")
        self.tree_historial.column("tipo", width=75, anchor="center")
        self.tree_historial.column("resultado", width=120, anchor="w")
        self.tree_historial.column("fecha", width=110, anchor="center")

        self.tree_historial.pack(fill="both", expand=True)

        ttk.Button(self.tab_historial, text="Limpiar historial", command=self.limpiar_historial).pack(
            fill="x", pady=(8, 0)
        )

    def _clave_actual(self) -> tuple[str, str]:
        return (self.modo_var.get(), self.objetivo_var.get())

    def _al_cambiar_objetivo(self):
        self.indice_ganador = None
        self.mostrar_anuncio_central = False
        self.btn_aceptar.pack_forget()
        self.btn_girar.config(state="normal")
        self.refrescar_ruleta()

    def _al_cambiar_exclusion(self):
        self.indice_ganador = None
        self.mostrar_anuncio_central = False
        self.btn_aceptar.pack_forget()
        self.btn_girar.config(state="normal")
        self.refrescar_ruleta()

    def restaurar_excluidos(self):
        self.excluidos_por_clave[self._clave_actual()] = set()
        self.indice_ganador = None
        self.mostrar_anuncio_central = False
        self.btn_aceptar.pack_forget()
        self.btn_girar.config(state="normal")
        self.lbl_detalle.config(text="Se restauraron todos los participantes para este modo.")
        self.refrescar_ruleta()

    def refrescar_todo(self):
        self.indice_ganador = None
        self.mostrar_anuncio_central = False
        self.btn_aceptar.pack_forget()
        self.btn_girar.config(state="normal")
        self._cargar_elementos_ui()
        self._cargar_grupos_ui()
        self._cargar_historial_ui()
        self.refrescar_ruleta()

    def _cargar_elementos_ui(self):
        modo = self.modo_var.get()
        elementos = self.db.obtener_elementos(modo)
        self._elementos_cache = elementos

        self.listbox_elementos.delete(0, tk.END)
        self.listbox_candidatos.delete(0, tk.END)
        for _eid, valor in elementos:
            self.listbox_elementos.insert(tk.END, valor)
            self.listbox_candidatos.insert(tk.END, valor)

    def _cargar_grupos_ui(self):
        modo = self.modo_var.get()
        grupos = self.db.obtener_grupos(modo)
        self._grupos_cache = grupos

        self.listbox_grupos.delete(0, tk.END)
        for _gid, nombre, miembros in grupos:
            resumen = ", ".join(miembros[:3]) + ("..." if len(miembros) > 3 else "")
            self.listbox_grupos.insert(tk.END, f"{nombre} ({len(miembros)}): {resumen}")

    def _cargar_historial_ui(self):
        for fila in self.tree_historial.get_children():
            self.tree_historial.delete(fila)
        for modo, tipo, resultado, fecha in self.db.obtener_historial():
            self.tree_historial.insert("", tk.END, values=(modo, tipo, resultado, fecha))

    def refrescar_ruleta(self):
        modo = self.modo_var.get()
        objetivo = self.objetivo_var.get()
        excluidos = self.excluidos_por_clave.setdefault((modo, objetivo), set())

        if objetivo == "grupo":
            grupos = self.db.obtener_grupos(modo)
            base = [(nombre, ", ".join(miembros)) for _gid, nombre, miembros in grupos]
        else:
            elementos = self.db.obtener_elementos(modo)
            base = [(valor, f"Modo {modo}") for _eid, valor in elementos]

        if self.excluir_ganadores_var.get():
            self.opciones_ruleta = [
                (etiqueta, detalle)
                for etiqueta, detalle in base
                if etiqueta not in excluidos
            ]
        else:
            self.opciones_ruleta = base

        self._dibujar_ruleta()

    def _etiqueta_sector(self, etiqueta: str, total_sectores: int) -> str:
        texto = etiqueta.strip()
        if total_sectores <= 12:
            max_len = 14
        elif total_sectores <= 22:
            max_len = 10
        elif total_sectores <= 35:
            partes = texto.split()
            if len(partes) >= 2:
                conectores = {"DE", "DEL", "LA", "LAS", "LOS", "Y"}
                candidatos = [p for p in partes[1:] if p.upper() not in conectores]
                apellido = candidatos[0] if candidatos else partes[-1]
                texto = f"{partes[0].capitalize()} {apellido.capitalize()}"
            max_len = 11
        else:
            partes = texto.split()
            if len(partes) >= 2:
                texto = f"{partes[0][:5].capitalize()} {partes[-1][0].upper()}."
            max_len = 7

        return texto if len(texto) <= max_len else texto[: max_len - 1] + "…"

    def _tamano_fuente_sector(self, total_sectores: int) -> int:
        if total_sectores <= 10:
            return 10
        if total_sectores <= 18:
            return 8
        if total_sectores <= 32:
            return 7
        return 6

    def _dibujar_ruleta(self):
        self.canvas.delete("all")
        cx, cy, radio = 220, 224, 178

        if not self.opciones_ruleta:
            self.canvas.create_oval(
                cx - radio, cy - radio, cx + radio, cy + radio,
                fill="#1E293B", outline="#475569", width=2
            )
            self.canvas.create_text(
                cx, cy,
                text="Sin elementos\npara sortear",
                fill="#94A3B8",
                font=("Segoe UI", 12, "bold"),
            )
            return

        n = len(self.opciones_ruleta)
        angulo_sector = 360.0 / n
        tam_fuente = self._tamano_fuente_sector(n)
        if n >= 36:
            radio_texto = radio * 0.77
            borde_normal = 1.0
        elif n >= 20:
            radio_texto = radio * 0.67
            borde_normal = 1.5
        else:
            radio_texto = radio * 0.63
            borde_normal = 2.0

        for i, (etiqueta, _detalle) in enumerate(self.opciones_ruleta):
            inicio = self.angulo_actual + i * angulo_sector
            color = PALETA_RUEDA[i % len(PALETA_RUEDA)]

            self.canvas.create_arc(
                cx - radio,
                cy - radio,
                cx + radio,
                cy + radio,
                start=inicio,
                extent=angulo_sector,
                fill=color,
                outline="#0F172A",
                width=borde_normal,
            )

            angulo_medio_rad = math.radians(inicio + angulo_sector / 2.0)
            tx = cx + radio_texto * math.cos(angulo_medio_rad)
            ty = cy - radio_texto * math.sin(angulo_medio_rad)

            self.canvas.create_text(
                tx,
                ty,
                text=self._etiqueta_sector(etiqueta, n),
                fill="#FFFFFF",
                font=("Segoe UI", tam_fuente, "bold"),
            )

        if (
            not self.girando
            and self.indice_ganador is not None
            and 0 <= self.indice_ganador < n
        ):
            idx = self.indice_ganador
            inicio_ganador = self.angulo_actual + idx * angulo_sector
            color_ganador = PALETA_RUEDA[idx % len(PALETA_RUEDA)]
            etiqueta_ganador, _detalle_ganador = self.opciones_ruleta[idx]

            self.canvas.create_arc(
                cx - radio,
                cy - radio,
                cx + radio,
                cy + radio,
                start=inicio_ganador,
                extent=angulo_sector,
                fill=color_ganador,
                outline="#FDE047",
                width=4,
            )

            angulo_medio_ganador = math.radians(inicio_ganador + angulo_sector / 2.0)
            gx = cx + radio_texto * math.cos(angulo_medio_ganador)
            gy = cy - radio_texto * math.sin(angulo_medio_ganador)

            self.canvas.create_text(
                gx,
                gy,
                text=self._etiqueta_sector(etiqueta_ganador, n),
                fill="#FFFFFF",
                font=("Segoe UI", tam_fuente + 1, "bold"),
            )

        aro_ext = radio + 10
        self.canvas.create_oval(
            cx - aro_ext, cy - aro_ext, cx + aro_ext, cy + aro_ext,
            outline="#334155", width=3
        )
        num_puntos = 24
        for p in range(num_puntos):
            ang = math.radians(p * (360.0 / num_puntos))
            px = cx + aro_ext * math.cos(ang)
            py = cy - aro_ext * math.sin(ang)
            color_punto = "#FBBF24" if p % 2 == 0 else "#38BDF8"
            self.canvas.create_oval(px - 3, py - 3, px + 3, py + 3, fill=color_punto, outline="")

        self.canvas.create_oval(
            cx - 18, cy - 18, cx + 18, cy + 18,
            fill="#0F172A", outline="#F8FAFC", width=2
        )

        self.canvas.create_polygon(
            cx - 14, cy - radio - 20,
            cx + 14, cy - radio - 20,
            cx, cy - radio + 5,
            fill="#EF4444",
            outline="#F8FAFC",
            width=1,
        )

        # Alerta / notificación grande en el centro al detenerse con ganador
        if (
            not self.girando
            and self.mostrar_anuncio_central
            and self.indice_ganador is not None
            and 0 <= self.indice_ganador < n
        ):
            etiqueta_ganador, detalle_ganador = self.opciones_ruleta[self.indice_ganador]
            es_grupo = self.objetivo_var.get() == "grupo"

            if es_grupo:
                miembros = [m.strip() for m in detalle_ganador.split(",") if m.strip()]
                visibles = miembros[:8]
                box_w = 204
                box_h = max(145, 58 + len(visibles) * 24 + (20 if len(miembros) > 8 else 0))
                x1, y1 = cx - box_w, cy - box_h // 2
                x2, y2 = cx + box_w, cy + box_h // 2

                # Marco exterior brillante y tarjeta central oscura
                self.canvas.create_rectangle(
                    x1 - 4, y1 - 4, x2 + 4, y2 + 4,
                    fill="#060913", outline="#FDE047", width=4
                )
                self.canvas.create_rectangle(
                    x1, y1, x2, y2,
                    fill="#0F172A", outline="#38BDF8", width=2
                )
                self.canvas.create_text(
                    cx, y1 + 18,
                    text=f"¡GRUPO GANADOR: {etiqueta_ganador.upper()}!",
                    fill="#38BDF8",
                    font=("Segoe UI", 12, "bold"),
                )

                inicio_y = y1 + 44
                tam_miembro = 13 if len(visibles) <= 5 else 11
                for idx_m, miembro in enumerate(visibles):
                    texto_m = miembro if len(miembro) <= 38 else miembro[:37] + "…"
                    self.canvas.create_text(
                        cx,
                        inicio_y + idx_m * 24,
                        text=f"★ {texto_m}",
                        fill="#FBBF24",
                        font=("Segoe UI", tam_miembro, "bold"),
                    )
                if len(miembros) > 8:
                    self.canvas.create_text(
                        cx,
                        inicio_y + len(visibles) * 24,
                        text=f"(+{len(miembros) - 8} integrantes más)",
                        fill="#CBD5E1",
                        font=("Segoe UI", 10, "bold"),
                    )
            else:
                box_w, box_h = 198, 126
                x1, y1 = cx - box_w, cy - box_h // 2
                x2, y2 = cx + box_w, cy + box_h // 2

                self.canvas.create_rectangle(
                    x1 - 4, y1 - 4, x2 + 4, y2 + 4,
                    fill="#060913", outline="#FDE047", width=4
                )
                self.canvas.create_rectangle(
                    x1, y1, x2, y2,
                    fill="#0F172A", outline="#38BDF8", width=2
                )

                palabras = etiqueta_ganador.strip().split()
                if etiqueta_ganador.strip().isdigit():
                    lineas = [f"#{etiqueta_ganador.strip()}"]
                    tam_ganador = 34
                elif len(palabras) >= 2:
                    mitad = max(1, len(palabras) // 2)
                    lineas = [" ".join(palabras[:mitad]), " ".join(palabras[mitad:])]
                    tam_ganador = 15 if max(len(lineas[0]), len(lineas[1])) <= 18 else 13
                else:
                    lineas = [etiqueta_ganador.strip()[:16]]
                    tam_ganador = 18

                self.canvas.create_text(
                    cx, y1 + 22,
                    text="¡GANADOR!",
                    fill="#38BDF8",
                    font=("Segoe UI", 12, "bold"),
                )
                self.canvas.create_text(
                    cx, cy + 12,
                    text="\n".join(lineas),
                    fill="#FBBF24",
                    font=("Segoe UI", tam_ganador, "bold"),
                    justify="center",
                )

    def agregar_elemento(self):
        valor = self.entry_elemento.get()
        if not valor.strip():
            return
        if self.db.agregar_elemento(self.modo_var.get(), valor):
            self.entry_elemento.delete(0, tk.END)
            self._cargar_elementos_ui()
            self.refrescar_ruleta()
        else:
            messagebox.showwarning("Duplicado", "Ese elemento ya existe en este modo.")

    def eliminar_elemento(self):
        seleccion = self.listbox_elementos.curselection()
        if not seleccion:
            return
        elemento_id, _valor = self._elementos_cache[seleccion[0]]
        self.db.eliminar_elemento(elemento_id)
        self._cargar_elementos_ui()
        self._cargar_grupos_ui()
        self.refrescar_ruleta()

    def crear_grupo(self):
        nombre = self.entry_grupo.get()
        indices = self.listbox_candidatos.curselection()
        if not nombre.strip():
            messagebox.showwarning("Falta nombre", "Escribe un nombre para el grupo.")
            return
        if not indices:
            messagebox.showwarning("Sin miembros", "Selecciona al menos un elemento para el grupo.")
            return

        ids_seleccionados = [self._elementos_cache[i][0] for i in indices]
        if self.db.crear_grupo(nombre, self.modo_var.get(), ids_seleccionados):
            self.entry_grupo.delete(0, tk.END)
            self.listbox_candidatos.selection_clear(0, tk.END)
            self._cargar_grupos_ui()
            self.refrescar_ruleta()
        else:
            messagebox.showwarning("Error", "Ya existe un grupo con ese nombre.")

    def generar_grupos_auto(self):
        try:
            tamano = int(self.spin_tamano_grupo.get())
        except ValueError:
            messagebox.showwarning("Valor inválido", "Ingresa un tamaño de grupo numérico.")
            return

        creados = self.db.generar_grupos_aleatorios(self.modo_var.get(), tamano)
        if creados == 0:
            messagebox.showinfo("Sin elementos", "No hay elementos en este modo para formar grupos.")
            return
        self._cargar_grupos_ui()
        self.refrescar_ruleta()
        messagebox.showinfo("Grupos generados", f"Se crearon {creados} grupos aleatorios en SQL Server.")

    def eliminar_grupo(self):
        seleccion = self.listbox_grupos.curselection()
        if not seleccion:
            return
        grupo_id = self._grupos_cache[seleccion[0]][0]
        self.db.eliminar_grupo(grupo_id)
        self._cargar_grupos_ui()
        self.refrescar_ruleta()

    def limpiar_historial(self):
        if not self.tree_historial.get_children():
            return
        if messagebox.askyesno("Confirmar", "¿Deseas borrar todo el historial de sorteos?"):
            self.db.limpiar_historial()
            self._cargar_historial_ui()

    def aceptar_y_continuar(self):
        self.mostrar_anuncio_central = False
        self.indice_ganador = None
        self.btn_aceptar.pack_forget()
        self.btn_girar.config(state="normal")
        self.lbl_resultado.config(text="Listo para sortear")
        self.lbl_detalle.config(text="Pulsa Girar Ruleta para el siguiente sorteo.")
        self._dibujar_ruleta()

    def iniciar_giro(self):
        if self.girando:
            return
        if self.excluir_ganadores_var.get():
            self.refrescar_ruleta()
        if not self.opciones_ruleta:
            messagebox.showinfo(
                "Sin opciones disponibles",
                "No quedan elementos disponibles con la exclusión activa (o falta agregar elementos). Usa 'Restaurar todos' para reiniciar.",
            )
            return

        self.mostrar_anuncio_central = False
        self.indice_ganador = None
        self.btn_aceptar.pack_forget()
        self._paso_sonido = 0
        self.girando = True
        self.btn_girar.config(state="disabled")
        self.velocidad_angular = random.uniform(24.0, 34.0)
        self._animar_giro()

    def _animar_giro(self):
        if self.velocidad_angular > 0.25:
            self.angulo_actual = (self.angulo_actual + self.velocidad_angular) % 360.0
            self.velocidad_angular *= 0.982
            self._paso_sonido += 1
            if self._paso_sonido % 4 == 0:
                self._sonar_tick()
            self._dibujar_ruleta()
            self.after(20, self._animar_giro)
        else:
            self.girando = False
            self.btn_girar.config(state="normal")
            self._resolver_ganador()

    def _resolver_ganador(self):
        n = len(self.opciones_ruleta)
        angulo_sector = 360.0 / n
        angulo_relativo = (90.0 - self.angulo_actual) % 360.0
        indice_ganador = int(angulo_relativo // angulo_sector) % n

        self.indice_ganador = indice_ganador
        self.mostrar_anuncio_central = True
        self._dibujar_ruleta()
        self._sonar_ganador()

        etiqueta, detalle = self.opciones_ruleta[indice_ganador]
        self.excluidos_por_clave.setdefault(self._clave_actual(), set()).add(etiqueta)

        self.lbl_resultado.config(text=f"Ganador: {etiqueta}")
        texto_detalle = f"Integrantes: {detalle}" if self.objetivo_var.get() == "grupo" else ""
        if self.excluir_ganadores_var.get():
            restantes = max(0, len(self.opciones_ruleta) - 1)
            aviso = f"Excluido temporalmente ({restantes} restantes)"
            texto_detalle = f"{texto_detalle}  |  {aviso}" if texto_detalle else aviso
        self.lbl_detalle.config(text=texto_detalle)

        self.db.registrar_sorteo(self.modo_var.get(), self.objetivo_var.get(), etiqueta)
        self._cargar_historial_ui()

        self.btn_girar.config(state="disabled")
        self.btn_aceptar.pack(pady=(8, 0))


if __name__ == "__main__":
    app = RuletaApp()
    if app.winfo_exists():
        app.mainloop()
