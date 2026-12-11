import random
import pyodbc

SERVER_NAME = r"DESKTOP-233OE32\SQLEXPRESS01"
DATABASE_NAME = "RuletaDB"


class DatabaseManager:
    def __init__(self, server: str = SERVER_NAME, database: str = DATABASE_NAME):
        self.server = server
        self.database = database
        self.conn = self._conectar()
        self.conn.autocommit = False

    def _conectar(self):
        drivers = [
            "ODBC Driver 18 for SQL Server",
            "ODBC Driver 17 for SQL Server",
            "SQL Server",
        ]
        disponibles = set(pyodbc.drivers())
        driver_elegido = next((d for d in drivers if d in disponibles), None)
        if not driver_elegido:
            raise RuntimeError(
                "No se encontró un driver ODBC de SQL Server instalado. "
                f"Drivers detectados: {sorted(disponibles)}"
            )

        cadena = (
            f"DRIVER={{{driver_elegido}}};"
            f"SERVER={self.server};"
            f"DATABASE={self.database};"
            "Trusted_Connection=yes;"
            "TrustServerCertificate=yes;"
        )
        return pyodbc.connect(cadena)

    def obtener_elementos(self, modo: str) -> list[tuple[int, str]]:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT id, valor FROM dbo.elementos WHERE modo = ? ORDER BY id ASC;",
            (modo,),
        )
        return [(int(row[0]), str(row[1])) for row in cur.fetchall()]

    def agregar_elemento(self, modo: str, valor: str) -> bool:
        valor_limpio = valor.strip()
        if not valor_limpio:
            return False
        try:
            cur = self.conn.cursor()
            cur.execute(
                "INSERT INTO dbo.elementos (modo, valor) VALUES (?, ?);",
                (modo, valor_limpio),
            )
            self.conn.commit()
            return True
        except pyodbc.IntegrityError:
            self.conn.rollback()
            return False

    def eliminar_elemento(self, elemento_id: int):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM dbo.elementos WHERE id = ?;", (elemento_id,))
        self.conn.commit()

    def crear_grupo(self, nombre: str, modo: str, elemento_ids: list[int]) -> bool:
        nombre_limpio = nombre.strip()
        if not nombre_limpio or not elemento_ids:
            return False
        try:
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT INTO dbo.grupos (nombre, modo)
                OUTPUT INSERTED.id
                VALUES (?, ?);
                """,
                (nombre_limpio, modo),
            )
            grupo_id = int(cur.fetchone()[0])

            for eid in elemento_ids:
                cur.execute(
                    """
                    IF NOT EXISTS (
                        SELECT 1 FROM dbo.grupo_miembros WHERE grupo_id = ? AND elemento_id = ?
                    )
                    INSERT INTO dbo.grupo_miembros (grupo_id, elemento_id) VALUES (?, ?);
                    """,
                    (grupo_id, eid, grupo_id, eid),
                )
            self.conn.commit()
            return True
        except pyodbc.IntegrityError:
            self.conn.rollback()
            return False

    def generar_grupos_aleatorios(
        self, modo: str, tamano_grupo: int, prefijo: str = "Grupo"
    ) -> int:
        if tamano_grupo < 1:
            return 0
        elementos = self.obtener_elementos(modo)
        if not elementos:
            return 0

        ids = [eid for eid, _val in elementos]
        random.shuffle(ids)

        bloques = [ids[i : i + tamano_grupo] for i in range(0, len(ids), tamano_grupo)]
        if len(bloques) > 1 and len(bloques[-1]) == 1:
            sobrante = bloques.pop()
            for idx, eid in enumerate(sobrante):
                bloques[idx % len(bloques)].append(eid)

        creados = 0
        base_num = len(self.obtener_grupos(modo)) + 1
        for offset, bloque in enumerate(bloques):
            nombre_grupo = f"{prefijo} {base_num + offset}"
            if self.crear_grupo(nombre_grupo, modo, bloque):
                creados += 1
        return creados

    def obtener_grupos(self, modo: str) -> list[tuple[int, str, list[str]]]:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT id, nombre FROM dbo.grupos WHERE modo = ? ORDER BY id ASC;",
            (modo,),
        )
        grupos = [(int(r[0]), str(r[1])) for r in cur.fetchall()]

        resultado = []
        for gid, gnombre in grupos:
            cur.execute(
                """
                SELECT e.valor
                FROM dbo.grupo_miembros gm
                JOIN dbo.elementos e ON e.id = gm.elemento_id
                WHERE gm.grupo_id = ?
                ORDER BY e.id ASC;
                """,
                (gid,),
            )
            miembros = [str(m[0]) for m in cur.fetchall()]
            resultado.append((gid, gnombre, miembros))
        return resultado

    def eliminar_grupo(self, grupo_id: int):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM dbo.grupos WHERE id = ?;", (grupo_id,))
        self.conn.commit()

    def registrar_sorteo(self, modo: str, tipo_sorteo: str, resultado: str):
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.historial_sorteos (modo, tipo_sorteo, resultado)
            VALUES (?, ?, ?);
            """,
            (modo, tipo_sorteo, resultado),
        )
        self.conn.commit()

    def obtener_historial(self, limite: int = 20) -> list[tuple[str, str, str, str]]:
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT TOP (?)
                modo,
                tipo_sorteo,
                resultado,
                CONVERT(VARCHAR(19), creado_en, 120)
            FROM dbo.historial_sorteos
            ORDER BY id DESC;
            """,
            (limite,),
        )
        return [(str(r[0]), str(r[1]), str(r[2]), str(r[3])) for r in cur.fetchall()]

    def limpiar_historial(self):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM dbo.historial_sorteos;")
        self.conn.commit()

    def cerrar(self):
        if self.conn:
            self.conn.close()
