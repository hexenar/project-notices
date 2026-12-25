"""Ayudas comunes: un tablero en una carpeta temporal y el programa corrido en el mismo proceso o en varios."""
import contextlib
import datetime
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import notices  # noqa: E402

DIA = datetime.date(2026, 3, 8)
CUERPO = ("## Qué hacer\n"
          "1. Lee la lista de la cosecha en `huerto/cosecha.csv`.\n"
          "2. Propón a la persona el cambio para cada elemento.\n"
          "3. Cierra el aviso con `notices.py cerrar <id>`.\n"
          "\n"
          "## Elementos\n"
          "| Elemento | Acción | Destino | Detalle |\n"
          "|---|---|---|---|\n"
          "| Crema de calabaza | AGREGAR | sopas | Usa 2 calabazas |\n")

# Avisa cuando ya cargó el programa y espera la señal: así todos los procesos arrancan a la vez de verdad.
HIJO = ("import sys; sys.path.insert(0, sys.argv[1]); import notices; print('listo', flush=True); "
        "sys.stdin.readline(); sys.exit(notices.main(sys.argv[2:]))")


class Caso(unittest.TestCase):
    """Cada prueba corre dentro de su carpeta temporal y sin la variable NOTICES_ROOT de quien la lanza."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="notices-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(str(self.tmp))
        entorno = {k: v for k, v in os.environ.items() if k != notices.VARIABLE_RAIZ}
        parche = mock.patch.dict(os.environ, entorno, clear=True)
        parche.start()
        self.addCleanup(parche.stop)
        self.addCleanup(setattr, notices, "IDIOMA", "es")

    def correr(self, *argv, dia=DIA):
        """(código, stdout, stderr) de `main` en este mismo proceso, con la fecha fija."""
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(notices, "hoy", return_value=dia), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                codigo = notices.main([str(a) for a in argv])
            except SystemExit as ex:               # argparse sale así con la ayuda y los errores de uso
                codigo = ex.code
        return codigo, out.getvalue(), err.getvalue()

    def escribir(self, nombre, texto):
        p = self.tmp / nombre
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(texto.encode("utf-8"))
        return p


class CasoTablero(Caso):
    """Con un tablero en español ya creado, en una ruta con espacio y acento."""

    PROYECTOS = "recetario,huerto,blog"

    def setUp(self):
        super().setUp()
        self.raiz = self.tmp / "Mis cosas de maíz"
        self.raiz.mkdir()
        self.assertEqual(self.correr("--raiz", self.raiz, "iniciar", "--proyectos", self.PROYECTOS)[0], 0)
        self.base = self.raiz / "_avisos"
        self.pend, self.hechos = self.base / "pendientes", self.base / "hechos"
        self.cuerpo = self.escribir("cuerpo.md", CUERPO)

    def avisos(self, *argv, dia=DIA):
        return self.correr("--raiz", self.raiz, *argv, dia=dia)

    def argumentos(self, de="huerto", para="recetario", resumen="Sobra calabaza", *extra):
        return ["nuevo", "--de", de, "--para", para, "--resumen", resumen, "--cuerpo", str(self.cuerpo)] + list(extra)

    def nuevo(self, *args, dia=DIA):
        return self.avisos(*self.argumentos(*args), dia=dia)

    def texto(self, carpeta, ident):
        (p,) = [p for p in carpeta.iterdir() if p.name.startswith(ident + "_")]
        return p.read_text(encoding="utf-8")

    def a_la_vez(self, tandas):
        """Corre cada lista de argumentos en su propio proceso, todos a la vez: [(código, stdout, stderr)]."""
        procesos = [subprocess.Popen([sys.executable, "-B", "-c", HIJO, str(RAIZ), "--raiz", str(self.raiz)] + args,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    for args in tandas]
        for p in procesos:
            self.assertEqual(p.stdout.readline().strip(), b"listo")
        for p in procesos:
            p.stdin.write(b"\n")
            p.stdin.flush()
        salidas = [p.communicate(timeout=30) for p in procesos]
        return [(p.returncode, o.decode("utf-8"), e.decode("utf-8")) for p, (o, e) in zip(procesos, salidas)]
