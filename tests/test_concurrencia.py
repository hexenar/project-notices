"""Varias sesiones a la vez, y números que ya están repetidos en el disco."""
import importlib.util
import os
import shutil
import subprocess
import sys
import time
import types
import unittest
from unittest import mock

from tests.comun import RAIZ, CasoTablero, notices


class Candado(CasoTablero):
    PROYECTOS = "origen," + ",".join("p%d" % n for n in range(12))

    def test_nuevo_en_paralelo_no_repite_numero(self):
        for _ in range(2):
            salidas = self.a_la_vez([self.argumentos("origen", "p%d" % n) for n in range(12)])
            self.assertEqual([rc for rc, _, _ in salidas], [0] * 12, salidas)
        numeros = sorted(p.name[9:11] for p in self.pend.iterdir())
        self.assertEqual(numeros, ["%02d" % n for n in range(1, 25)])

    def test_avance_en_paralelo_no_pierde_lineas(self):
        ident = self.nuevo("origen", "p0")[1].splitlines()[0]
        for tanda in range(3):
            notas = ["nota %d-%d" % (tanda, n) for n in range(2)]
            salidas = self.a_la_vez([["avance", ident, "--nota", nota] for nota in notas])
            self.assertEqual([rc for rc, _, _ in salidas], [0, 0], salidas)
        t = self.texto(self.pend, ident)
        for tanda in range(3):
            for n in range(2):
                self.assertEqual(t.count("· nota %d-%d\n" % (tanda, n)), 1, t)

    def test_avance_y_cierre_a_la_vez_dejan_un_solo_archivo(self):
        ident = self.nuevo("origen", "p0")[1].splitlines()[0]
        avance, cierre = self.a_la_vez([["avance", ident, "--nota", "casi"], ["cerrar", ident]])
        self.assertEqual(cierre[0], 0, cierre)
        self.assertEqual(list(self.pend.iterdir()), [])
        self.assertEqual("· casi\n" in self.texto(self.hechos, ident), avance[0] == 0)

    def test_espera_con_tope(self):
        self.nuevo("origen", "p0")
        with mock.patch.object(notices, "ESPERA_CANDADO", 0.1), notices.candado(self.raiz):
            for argv in (self.argumentos("origen", "p1"), ["avance", "20260308-01", "--nota", "x"],
                         ["cerrar", "20260308-01"]):
                rc, _, err = self.avisos(*argv)
                self.assertEqual(rc, 2)
                self.assertIn("otra sesión está escribiendo en el tablero", err)
            self.assertEqual(self.avisos("pendientes")[0], 0)       # leer no espera
        self.assertEqual(self.avisos("cerrar", "20260308-01")[0], 0)

    def test_un_proceso_muerto_suelta_el_candado(self):
        codigo = ("import sys, time; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import notices\n"
                  "with notices.candado(Path(sys.argv[2])):\n"
                  "    print('listo', flush=True); time.sleep(60)")
        p = subprocess.Popen([sys.executable, "-B", "-c", codigo, str(RAIZ), str(self.raiz)], stdout=subprocess.PIPE)
        self.addCleanup(p.stdout.close)
        self.assertEqual(p.stdout.readline().strip(), b"listo")
        p.kill()
        p.wait()
        t0 = time.monotonic()
        self.assertEqual(self.nuevo("origen", "p0")[0], 0)
        self.assertLess(time.monotonic() - t0, 5)

    def test_leer_no_escribe_en_el_tablero(self):
        for argv in (["pendientes"], ["resumen"], ["revisar"]):
            self.avisos(*argv)
        self.assertFalse((self.base / notices.CANDADO).exists())

    def test_rama_de_windows(self):
        """Con un `msvcrt` de mentira: comprueba qué se le pide, no el candado de Windows."""
        pedidos = []

        def locking(fd, modo, n):
            pedidos.append((modo, n))
            if len(pedidos) == 1:
                raise PermissionError(13, "ocupado")
        falso = types.SimpleNamespace(LK_NBLCK=2, LK_UNLCK=0, locking=locking)
        spec = importlib.util.spec_from_file_location("notices_windows", str(RAIZ / "notices.py"))
        modulo = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, {"fcntl": None, "msvcrt": falso}), \
                mock.patch.object(sys, "dont_write_bytecode", True):
            spec.loader.exec_module(modulo)
        with modulo.candado(self.raiz):
            self.assertEqual(pedidos, [(2, 1), (2, 1)])
        self.assertEqual(pedidos[-1], (0, 1))


class NumeroRepetido(CasoTablero):
    def test_ver_avance_y_cerrar_se_detienen(self):
        self.nuevo("huerto", "recetario")
        uno = next(self.pend.iterdir())
        otro = self.pend / uno.name.replace("recetario", "blog")
        for destino in (otro, self.hechos / uno.name):
            shutil.copy(str(uno), str(destino))
            antes = {p: p.read_bytes() for c in (self.pend, self.hechos) for p in c.iterdir()}
            for argv in (["ver", "20260308-01"], ["avance", "20260308-01", "--nota", "x"], ["cerrar", "20260308-01"]):
                rc, out, err = self.avisos(*argv)
                self.assertEqual((rc, out), (2, ""))
                for p in (uno, destino):
                    self.assertIn(p.relative_to(self.raiz).as_posix(), err)
            self.assertEqual({p: p.read_bytes() for c in (self.pend, self.hechos) for p in c.iterdir()}, antes)
            rc, out, _ = self.avisos("revisar")
            self.assertEqual(rc, 1)
            self.assertIn("ERROR id repetido 20260308-01: ", out)
            os.unlink(str(destino))
        self.assertEqual(self.avisos("cerrar", "20260308-01")[0], 0)


if __name__ == "__main__":
    unittest.main()
