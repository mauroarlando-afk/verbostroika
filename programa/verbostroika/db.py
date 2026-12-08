"""Base de datos de VERBOSTROIKA: SQLite, sin dependencias externas.

El texto completo se guarda una sola vez, como bloques estructurados
(orador + párrafo). El texto plano se deriva cuando hace falta, así el
archivo no pesa el doble.
"""

from __future__ import annotations

import gzip
import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from . import config
from .texto import aplanar, bloques_a_texto, contar_palabras, copete

ESQUEMA = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;

CREATE TABLE IF NOT EXISTS discursos (
    id              INTEGER PRIMARY KEY,
    fuente          TEXT NOT NULL DEFAULT 'kremlin',
    url             TEXT NOT NULL,
    titulo_en       TEXT NOT NULL,
    titulo_es       TEXT,
    fecha           TEXT NOT NULL,
    hora            TEXT,
    publicado       TEXT,
    actualizado     TEXT,
    lugar           TEXT,
    tipo            TEXT,
    orador          TEXT,
    es_putin        INTEGER NOT NULL DEFAULT 1,
    foto            TEXT,
    bloques         TEXT,
    bloques_es      TEXT,
    copete_en       TEXT,
    copete_es       TEXT,
    palabras        INTEGER NOT NULL DEFAULT 0,
    palabras_putin  INTEGER NOT NULL DEFAULT 0,
    motor_es        TEXT,
    fecha_es        TEXT,
    temas           TEXT,
    tema_principal  TEXT,
    version_temas   TEXT,
    etiquetas       TEXT,
    enriquecido     TEXT,   -- cuándo se leyó su página en kremlin.ru
    nuevo           INTEGER NOT NULL DEFAULT 0,
    busqueda_plana  TEXT,
    creado          TEXT,
    modificado      TEXT
);

CREATE INDEX IF NOT EXISTS ix_fecha ON discursos (fecha DESC);
CREATE INDEX IF NOT EXISTS ix_tema  ON discursos (tema_principal);
CREATE INDEX IF NOT EXISTS ix_tipo  ON discursos (tipo);
CREATE INDEX IF NOT EXISTS ix_putin ON discursos (es_putin);
CREATE INDEX IF NOT EXISTS ix_nuevo ON discursos (nuevo);

CREATE TABLE IF NOT EXISTS ingesta (
    clave TEXT PRIMARY KEY,
    valor TEXT
);

CREATE TABLE IF NOT EXISTS registro (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    cuando  TEXT NOT NULL,
    clase   TEXT NOT NULL,
    detalle TEXT
);
"""

# La tabla de búsqueda guarda su propia copia del texto. Una tabla "sin
# contenido" ocuparía la mitad pero no admite borrar ni actualizar filas, y acá
# cada traducción reemplaza el texto indexado. A cambio de ese espacio, la
# búsqueda devuelve además el fragmento donde apareció lo buscado.
ESQUEMA_FTS = """
CREATE VIRTUAL TABLE IF NOT EXISTS indice USING fts5(
    titulo, texto,
    tokenize="unicode61 remove_diacritics 2"
);
"""

CAMPOS_LISTA = (
    "d.id,d.url,d.titulo_en,d.titulo_es,d.fecha,d.hora,d.lugar,d.tipo,"
    "d.orador,d.palabras,d.palabras_putin,d.temas,d.tema_principal,d.nuevo,"
    "d.foto,d.copete_en,d.copete_es,"
    "CASE WHEN d.bloques_es IS NOT NULL AND length(d.bloques_es)>2 "
    "THEN 1 ELSE 0 END AS traducido"
)


def ahora() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class Base:
    def __init__(self, ruta=None):
        config._asegurar_carpetas()
        self.ruta = str(ruta or config.ARCHIVO_BD)
        self._descomprimir_si_hace_falta()
        self.con = sqlite3.connect(self.ruta, timeout=30.0)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(ESQUEMA)
        self._migrar_enriquecido()
        self.fts = True
        try:
            self.con.executescript(ESQUEMA_FTS)
            self._migrar_indice()
        except sqlite3.OperationalError:
            self.fts = False
        self.con.commit()

    def _migrar_enriquecido(self) -> None:
        """Agrega la columna «enriquecido» a las bases viejas.

        Antes no había forma de saber si la página de un discurso ya se
        había leído: se deducía mirando si tenía lugar o etiquetas. Cuando
        la página del Kremlin no trae ninguno de los dos (que es lo más
        común), el discurso quedaba pendiente para siempre y se volvía a
        pedir una y otra vez. Con esta columna se anota la visita, haya
        traído algo o no.
        """
        columnas = {f[1] for f in self.con.execute(
            "PRAGMA table_info(discursos)")}
        if "enriquecido" in columnas:
            return
        self.con.execute("ALTER TABLE discursos ADD COLUMN enriquecido TEXT")
        # Los que ya tienen lugar o etiquetas de verdad, se dan por visitados.
        self.con.execute(
            "UPDATE discursos SET enriquecido=? "
            "WHERE (lugar IS NOT NULL AND lugar != '') "
            "   OR (etiquetas IS NOT NULL AND etiquetas NOT IN ('', '[]'))",
            (ahora(),))
        self.con.commit()

    def _migrar_indice(self) -> None:
        """Las primeras versiones armaban el índice 'sin contenido', que no
        admite borrar filas y rompía al guardar una traducción. Si la base
        viene de esa versión, se rehace el índice una sola vez."""
        fila = self.con.execute(
            "SELECT sql FROM sqlite_master WHERE name='indice'"
        ).fetchone()
        if not fila or "content=''" not in (fila["sql"] or "").replace('"', "'"):
            return
        self.reindexar_todo()

    def reindexar_todo(self) -> int:
        """Rehace el índice del buscador para todos los discursos.

        Hace falta cuando los discursos entraron sin pasar por `actualizar`
        (por ejemplo al rearmar la base desde la copia publicada): ahí el
        índice queda vacío y el buscador no encuentra nada."""
        self.con.executescript(
            "DROP TABLE IF EXISTS indice;\n" + ESQUEMA_FTS
        )
        filas = self.con.execute(
            "SELECT id, titulo_en, titulo_es, bloques, bloques_es FROM discursos"
        ).fetchall()
        for f in filas:
            bl = json.loads(f["bloques"] or "[]")
            bl_es = json.loads(f["bloques_es"] or "[]")
            cuerpo = bloques_a_texto(bl)
            if bl_es:
                cuerpo += "\n" + bloques_a_texto(bl_es)
            self.con.execute(
                "INSERT INTO indice (rowid, titulo, texto) VALUES (?,?,?)",
                (f["id"], f"{f['titulo_en'] or ''} {f['titulo_es'] or ''}", cuerpo),
            )
        self.con.commit()
        return len(filas)

    def _descomprimir_si_hace_falta(self) -> None:
        """El archivo se entrega comprimido para que el traspaso sea liviano.
        La primera vez que se abre, se descomprime solo."""
        destino = Path(self.ruta)
        comprimido = Path(str(destino) + ".gz")
        if destino.exists() or not comprimido.exists():
            return
        print(
            f"Descomprimiendo el archivo por primera vez "
            f"({comprimido.stat().st_size // 1048576} MB). Tarda un minuto…",
            flush=True,
        )
        parcial = Path(str(destino) + ".parcial")
        try:
            with gzip.open(comprimido, "rb") as entrada, open(parcial, "wb") as salida:
                shutil.copyfileobj(entrada, salida, 4 * 1024 * 1024)
            parcial.replace(destino)
            comprimido.unlink()
            print("Listo: el archivo quedó descomprimido.", flush=True)
        except Exception as e:
            if parcial.exists():
                parcial.unlink()
            print(f"No se pudo descomprimir el archivo: {e}", flush=True)

    def cerrar(self) -> None:
        try:
            self.con.commit()
        finally:
            self.con.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.cerrar()

    # ------------------------------------------------------------------ apoyo
    def anotar(self, clase: str, detalle: str = "") -> None:
        self.con.execute(
            "INSERT INTO registro (cuando, clase, detalle) VALUES (?,?,?)",
            (ahora(), clase, detalle),
        )
        self.con.commit()

    def marca(self, clave: str, valor: Any = None) -> Any:
        if valor is None:
            fila = self.con.execute(
                "SELECT valor FROM ingesta WHERE clave=?", (clave,)
            ).fetchone()
            return fila["valor"] if fila else None
        self.con.execute(
            "INSERT INTO ingesta (clave, valor) VALUES (?,?) "
            "ON CONFLICT(clave) DO UPDATE SET valor=excluded.valor",
            (clave, str(valor)),
        )
        self.con.commit()
        return valor

    def ids_existentes(self) -> set[int]:
        return {f[0] for f in self.con.execute("SELECT id FROM discursos")}

    def existe(self, id_: int) -> bool:
        return (
            self.con.execute("SELECT 1 FROM discursos WHERE id=?", (id_,)).fetchone()
            is not None
        )

    # -------------------------------------------------------------- escritura
    def _indexar(self, id_: int) -> None:
        fila = self.con.execute(
            "SELECT titulo_en,titulo_es,bloques,bloques_es,lugar "
            "FROM discursos WHERE id=?",
            (id_,),
        ).fetchone()
        if not fila:
            return
        bl = json.loads(fila["bloques"] or "[]")
        bl_es = json.loads(fila["bloques_es"] or "[]")
        titulo = f"{fila['titulo_en']} {fila['titulo_es'] or ''}"
        cuerpo = bloques_a_texto(bl)
        if bl_es:
            cuerpo += "\n" + bloques_a_texto(bl_es)
        if self.fts:
            self.con.execute("DELETE FROM indice WHERE rowid=?", (id_,))
            self.con.execute(
                "INSERT INTO indice (rowid, titulo, texto) VALUES (?,?,?)",
                (id_, titulo, cuerpo),
            )
            self.con.execute(
                "UPDATE discursos SET busqueda_plana=NULL WHERE id=?", (id_,)
            )
        else:
            self.con.execute(
                "UPDATE discursos SET busqueda_plana=? WHERE id=?",
                (aplanar(f"{titulo} {fila['lugar'] or ''} {cuerpo}"), id_),
            )

    def guardar_discurso(self, d: dict, marcar_nuevo: bool = False) -> bool:
        """Inserta o actualiza un discurso. Devuelve True si fue un alta."""
        alta = not self.existe(d["id"])
        bloques = d.get("bloques") or []
        texto = bloques_a_texto(bloques)
        campos: dict[str, Any] = {
            "id": d["id"],
            "fuente": d.get("fuente", "kremlin"),
            "url": d["url"],
            "titulo_en": d["titulo_en"],
            "titulo_es": d.get("titulo_es"),
            "fecha": d["fecha"],
            "hora": d.get("hora"),
            "publicado": d.get("publicado"),
            "actualizado": d.get("actualizado"),
            "lugar": d.get("lugar"),
            "tipo": d.get("tipo"),
            "orador": d.get("orador"),
            # Putin presidente, no Putin primer ministro: ver
            # config.era_presidente. Si el discurso cae en los cuatro años de
            # Medvédev no entra al archivo, lo diga quien lo diga.
            "es_putin": 1 if (d.get("es_putin", True)
                              and config.era_presidente(d["fecha"])) else 0,
            "foto": d.get("foto"),
            "bloques": json.dumps(bloques, ensure_ascii=False, separators=(",", ":")),
            "copete_en": d.get("copete_en") or copete(bloques),
            "palabras": d.get("palabras") or contar_palabras(texto),
            "palabras_putin": d.get("palabras_putin", 0),
            "temas": json.dumps(d.get("temas") or [], ensure_ascii=False),
            "tema_principal": d.get("tema_principal"),
            "version_temas": d.get("version_temas"),
            "etiquetas": json.dumps(d.get("etiquetas") or [], ensure_ascii=False),
            "modificado": ahora(),
        }
        if alta:
            campos["creado"] = ahora()
            campos["nuevo"] = 1 if marcar_nuevo else 0
            cols = ",".join(campos)
            hue = ",".join("?" * len(campos))
            self.con.execute(
                f"INSERT INTO discursos ({cols}) VALUES ({hue})", list(campos.values())
            )
        else:
            # Al volver a leer una página del feed no hay que pisar lo que el
            # feed no trae: el título en español, el tipo, el lugar y las
            # etiquetas se consiguen por otro lado y costaron trabajo.
            conservar = ("titulo_es", "tipo", "lugar", "etiquetas")
            previo = self.con.execute(
                f"SELECT {','.join(conservar)} FROM discursos WHERE id=?",
                (d["id"],),
            ).fetchone()
            for campo in conservar:
                nuevo = campos.get(campo)
                anterior = previo[campo] if previo else None
                vacio = nuevo in (None, "", "[]")
                if vacio and anterior not in (None, "", "[]"):
                    campos[campo] = anterior
            asigna = ",".join(f"{c}=?" for c in campos if c != "id")
            vals = [v for c, v in campos.items() if c != "id"] + [campos["id"]]
            self.con.execute(f"UPDATE discursos SET {asigna} WHERE id=?", vals)
        self._indexar(d["id"])
        return alta

    def actualizar(self, id_: int, **campos) -> None:
        if not campos:
            return
        if "bloques_es" in campos and isinstance(campos["bloques_es"], list):
            bl = campos["bloques_es"]
            campos["copete_es"] = copete(bl)
            campos["bloques_es"] = json.dumps(
                bl, ensure_ascii=False, separators=(",", ":")
            )
        campos["modificado"] = ahora()
        asigna = ",".join(f"{c}=?" for c in campos)
        self.con.execute(
            f"UPDATE discursos SET {asigna} WHERE id=?", list(campos.values()) + [id_]
        )
        self._indexar(id_)
        self.con.commit()

    def poner_tipo(self, id_: int, tipo: str) -> None:
        self.con.execute(
            "UPDATE discursos SET tipo=? WHERE id=? AND (tipo IS NULL OR tipo='')",
            (tipo, id_),
        )

    # ---------------------------------------------------------------- lectura
    def uno(self, id_: int) -> dict | None:
        fila = self.con.execute("SELECT * FROM discursos WHERE id=?", (id_,)).fetchone()
        if not fila:
            return None
        d = dict(fila)
        for campo in ("bloques", "bloques_es", "temas", "etiquetas"):
            try:
                d[campo] = json.loads(d.get(campo) or "[]")
            except ValueError:
                d[campo] = []
        d.pop("busqueda_plana", None)
        d["traducido"] = bool(d["bloques_es"])
        return d

    def buscar(
        self,
        q: str = "",
        tema: str = "",
        anio: str = "",
        tipo: str = "",
        solo_putin: bool = True,
        solo_nuevos: bool = False,
        solo_traducidos: bool = False,
        orden: str = "fecha_desc",
        pagina: int = 1,
        por_pagina: int = 24,
    ) -> dict:
        donde: list[str] = []
        args: list[Any] = []
        if solo_putin:
            donde.append("d.es_putin=1")
        if tema:
            donde.append("d.temas LIKE ?")
            args.append(f'%"{tema}"%')
        if anio:
            donde.append("substr(d.fecha,1,4)=?")
            args.append(str(anio))
        if tipo:
            donde.append("d.tipo=?")
            args.append(tipo)
        if solo_nuevos:
            donde.append("d.nuevo=1")
        if solo_traducidos:
            donde.append("d.bloques_es IS NOT NULL AND length(d.bloques_es)>2")

        junta = ""
        orden_sql = {
            "fecha_desc": "d.fecha DESC, d.id DESC",
            "fecha_asc": "d.fecha ASC, d.id ASC",
            "largo_desc": "d.palabras DESC",
            "titulo": "d.titulo_en COLLATE NOCASE ASC",
        }.get(orden, "d.fecha DESC, d.id DESC")

        q = (q or "").strip()
        usado_fts = False
        expr = expresion_fts(q) if q else ""
        if q and self.fts and expr:
            try:
                self.con.execute(
                    "SELECT rowid FROM indice WHERE indice MATCH ? LIMIT 1", (expr,)
                ).fetchone()
                junta = "JOIN indice i ON i.rowid=d.id"
                donde.append("i.indice MATCH ?")
                args.append(expr)
                usado_fts = True
                if orden in ("relevancia", "fecha_desc"):
                    orden_sql = (
                        "bm25(i.indice, 10.0, 1.0)"
                        if orden == "relevancia"
                        else orden_sql
                    )
            except sqlite3.OperationalError:
                usado_fts = False
        if q and not usado_fts:
            piezas = _partir_respetando_comillas(q)
            negados = [p[1:] for p in piezas if p.startswith("-") and len(p) > 1]
            positivos = [p for p in piezas if not p.startswith("-")]
            if self.fts and not positivos and negados:
                # "todo menos X": se resuelve por diferencia contra el índice.
                for n in negados:
                    donde.append(
                        "d.id NOT IN (SELECT rowid FROM indice WHERE indice MATCH ?)"
                    )
                    args.append(f'"{n}"*')
                usado_fts = False
            else:
                for parte in positivos:
                    for p in aplanar(parte).split():
                        donde.append(
                            "(COALESCE(d.busqueda_plana,'') LIKE ? "
                            "OR COALESCE(d.titulo_en,'') LIKE ? "
                            "OR COALESCE(d.titulo_es,'') LIKE ?)"
                        )
                        args += [f"%{p}%"] * 3
                for parte in negados:
                    donde.append(
                        "(COALESCE(d.busqueda_plana,'') NOT LIKE ? "
                        "AND COALESCE(d.titulo_en,'') NOT LIKE ?)"
                    )
                    args += [f"%{aplanar(parte)}%", f"%{parte}%"]

        sql_donde = (" WHERE " + " AND ".join(donde)) if donde else ""
        total = self.con.execute(
            f"SELECT COUNT(*) FROM discursos d {junta}{sql_donde}", args
        ).fetchone()[0]
        pagina = max(1, int(pagina))
        campos = CAMPOS_LISTA
        if usado_fts:
            campos += (
                ", snippet(i.indice, 1, '<<<', '>>>', '…', 14) AS fragmento"
            )
        filas = self.con.execute(
            f"SELECT {campos} FROM discursos d {junta}{sql_donde} "
            f"ORDER BY {orden_sql} LIMIT ? OFFSET ?",
            args + [por_pagina, (pagina - 1) * por_pagina],
        ).fetchall()
        items = []
        for f in filas:
            d = dict(f)
            try:
                d["temas"] = json.loads(d["temas"] or "[]")
            except ValueError:
                d["temas"] = []
            d["copete"] = d.pop("copete_es", None) or d.pop("copete_en", None) or ""
            d.pop("copete_en", None)
            d.pop("copete_es", None)
            items.append(d)
        return {
            "total": total,
            "pagina": pagina,
            "por_pagina": por_pagina,
            "paginas": max(1, -(-total // por_pagina)),
            "items": items,
            "busqueda_avanzada": usado_fts,
        }

    def vecinos(self, id_: int, solo_putin: bool = True) -> dict:
        fila = self.con.execute(
            "SELECT fecha FROM discursos WHERE id=?", (id_,)
        ).fetchone()
        if not fila:
            return {"anterior": None, "siguiente": None}
        filtro = " AND es_putin=1" if solo_putin else ""
        ant = self.con.execute(
            f"SELECT id,titulo_en,titulo_es FROM discursos "
            f"WHERE (fecha<? OR (fecha=? AND id<?)){filtro} "
            f"ORDER BY fecha DESC, id DESC LIMIT 1",
            (fila["fecha"], fila["fecha"], id_),
        ).fetchone()
        sig = self.con.execute(
            f"SELECT id,titulo_en,titulo_es FROM discursos "
            f"WHERE (fecha>? OR (fecha=? AND id>?)){filtro} "
            f"ORDER BY fecha ASC, id ASC LIMIT 1",
            (fila["fecha"], fila["fecha"], id_),
        ).fetchone()
        return {
            "anterior": dict(ant) if ant else None,
            "siguiente": dict(sig) if sig else None,
        }

    def conteo_por_tema(self, solo_putin: bool = True) -> dict[str, int]:
        sql = "SELECT temas FROM discursos" + (" WHERE es_putin=1" if solo_putin else "")
        cuenta: dict[str, int] = {}
        for (crudo,) in self.con.execute(sql):
            try:
                for t in json.loads(crudo or "[]"):
                    cuenta[t["id"]] = cuenta.get(t["id"], 0) + 1
            except (ValueError, TypeError, KeyError):
                continue
        return cuenta

    def conteo_por_anio(self, solo_putin: bool = True) -> list[dict]:
        sql = (
            "SELECT substr(fecha,1,4) AS anio, COUNT(*) AS n FROM discursos"
            + (" WHERE es_putin=1" if solo_putin else "")
            + " GROUP BY anio ORDER BY anio DESC"
        )
        return [dict(f) for f in self.con.execute(sql)]

    def conteo_por_tipo(self, solo_putin: bool = True) -> list[dict]:
        sql = (
            "SELECT COALESCE(tipo,'') AS tipo, COUNT(*) AS n FROM discursos"
            + (" WHERE es_putin=1" if solo_putin else "")
            + " GROUP BY tipo ORDER BY n DESC"
        )
        return [dict(f) for f in self.con.execute(sql) if f["n"]]

    def estado(self) -> dict:
        c = self.con.execute(
            "SELECT COUNT(*) t, SUM(es_putin) p,"
            " SUM(CASE WHEN bloques_es IS NOT NULL AND length(bloques_es)>2"
            "     THEN 1 ELSE 0 END) tr,"
            " SUM(nuevo) nv, MIN(fecha) d1, MAX(fecha) d2, SUM(palabras) pal"
            " FROM discursos"
        ).fetchone()
        return {
            "total": c["t"] or 0,
            "de_putin": c["p"] or 0,
            "traducidos": c["tr"] or 0,
            "nuevos": c["nv"] or 0,
            "desde": c["d1"],
            "hasta": c["d2"],
            "palabras": c["pal"] or 0,
            "ultima_actualizacion": self.marca("ultima_actualizacion"),
            "ingesta_completa": self.marca("ingesta_completa") == "1",
            "ingesta_pagina": self.marca("ingesta_pagina"),
            "ingesta_paginas": self.marca("ingesta_paginas"),
            "busqueda_avanzada": self.fts,
        }

    def pendientes_de_traducir(
        self, limite: int = 50, max_palabras: int = 12000, orden: str = "fecha"
    ) -> list[dict]:
        orden_sql = "fecha DESC" if orden == "fecha" else "palabras ASC"
        filas = self.con.execute(
            f"SELECT id,titulo_en,palabras FROM discursos "
            f"WHERE es_putin=1 AND (bloques_es IS NULL OR length(bloques_es)<=2) "
            f"AND palabras<=? AND palabras>0 ORDER BY {orden_sql} LIMIT ?",
            (max_palabras, limite),
        ).fetchall()
        return [dict(f) for f in filas]

    def sin_titulo_es(self, ids: Iterable[int]) -> list[dict]:
        ids = [int(i) for i in ids]
        if not ids:
            return []
        hue = ",".join("?" * len(ids))
        filas = self.con.execute(
            f"SELECT id,titulo_en FROM discursos WHERE id IN ({hue}) "
            f"AND (titulo_es IS NULL OR length(titulo_es)=0)",
            ids,
        ).fetchall()
        return [dict(f) for f in filas]

    def sin_clasificar(self, version: str, limite: int = 2000) -> list[int]:
        return [
            f[0]
            for f in self.con.execute(
                "SELECT id FROM discursos WHERE version_temas IS NOT ? LIMIT ?",
                (version, limite),
            )
        ]

    def marcar_visto(self, id_: int) -> None:
        self.con.execute("UPDATE discursos SET nuevo=0 WHERE id=?", (id_,))
        self.con.commit()

    def marcar_todo_visto(self) -> int:
        cur = self.con.execute("UPDATE discursos SET nuevo=0 WHERE nuevo=1")
        self.con.commit()
        return cur.rowcount

    def nuevos(self, limite: int = 50) -> list[dict]:
        filas = self.con.execute(
            f"SELECT {CAMPOS_LISTA} FROM discursos d WHERE d.nuevo=1 "
            f"ORDER BY d.fecha DESC LIMIT ?",
            (limite,),
        ).fetchall()
        return [dict(f) for f in filas]


def expresion_fts(q: str) -> str:
    """Traduce la búsqueda del usuario a FTS5.

    Respeta "frase exacta" y el signo menos para excluir una palabra.
    """
    partes: list[str] = []
    for bruto in _partir_respetando_comillas(q):
        negado = bruto.startswith("-") and len(bruto) > 1
        if negado:
            bruto = bruto[1:]
        limpio = bruto.replace('"', " ").strip()
        if not limpio:
            continue
        pieza = f'"{limpio}"' if " " in limpio else f'"{limpio}"*'
        partes.append(f"NOT {pieza}" if negado else pieza)
    positivos = [p for p in partes if not p.startswith("NOT ")]
    if not positivos:
        # FTS5 no sabe buscar "todo menos esto": sin ningún término positivo
        # no hay consulta válida, así que se resuelve por el otro camino.
        return ""
    salida = positivos[0]
    for p in positivos[1:]:
        salida += f" AND {p}"
    for p in partes:
        if p.startswith("NOT "):
            salida += f" {p}"
    return salida


def _partir_respetando_comillas(q: str) -> list[str]:
    fuera: list[str] = []
    actual = ""
    dentro = False
    for ch in q:
        if ch == '"':
            dentro = not dentro
            if not dentro and actual.strip():
                fuera.append(actual.strip())
                actual = ""
            continue
        if ch.isspace() and not dentro:
            if actual.strip():
                fuera.append(actual.strip())
            actual = ""
            continue
        actual += ch
    if actual.strip():
        fuera.append(actual.strip())
    return fuera
