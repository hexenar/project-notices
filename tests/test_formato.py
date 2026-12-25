"""Lo que se conserva y lo que se cuenta: palabras por frase, campos ajenos, codificación y copias a medias."""
import unittest
from unittest import mock

from tests.comun import CUERPO, Caso, CasoTablero, notices


class Frases(Caso):
    LARGA = " ".join(["palabra"] * 12)

    def test_un_punto_dentro_de_una_palabra_no_corta(self):
        for medio in ("v1.2", "0.5", "blog.example", "¿qué?no"):
            self.assertEqual(notices.frases_largas("%s %s %s." % (self.LARGA, medio, self.LARGA)), [25], medio)

    def test_punto_interrogacion_y_admiracion_si_cortan(self):
        for signo in ".?!":
            self.assertEqual(notices.frases_largas("%s%s %s%s" % (self.LARGA, signo, self.LARGA, signo)), [])

    def test_un_paso_partido_en_renglones_se_cuenta_entero(self):
        lineas = ["1. " + self.LARGA, "   " + self.LARGA + ".", "   - punto aparte", "2. Corto.", "", "Suelto."]
        self.assertEqual(notices.pasos(lineas), [["1", "%s %s." % (self.LARGA, self.LARGA)], ["2", "Corto."]])


class LoAjenoSeConserva(CasoTablero):
    def test_renglones_que_el_programa_no_entiende(self):
        self.nuevo()
        p = next(self.pend.iterdir())
        cabecera = "etiquetas:\n  - cocina\n  - otoño\n# nota al margen\n"
        p.write_bytes(p.read_bytes().replace(b"---\n\n##", cabecera.encode("utf-8") + b"---\n\n##"))
        self.assertEqual(self.avisos("avance", "20260308-01", "--nota", "va")[0], 0)
        self.assertIn(cabecera + "---\n", self.texto(self.pend, "20260308-01"))
        self.assertEqual(self.avisos("cerrar", "20260308-01")[0], 0)
        self.assertIn("estado: hecho\nresumen: Sobra calabaza\n" + cabecera + "cerrado: 2026-03-08\n---\n",
                      self.texto(self.hechos, "20260308-01"))

    def test_un_cierre_cortado_no_deja_dos_copias(self):
        self.nuevo()
        reemplazar = notices.os.replace

        def cortar(origen, destino):
            if "hechos" in str(destino):
                raise OSError("disco lleno")
            reemplazar(origen, destino)
        with mock.patch.object(notices.os, "replace", cortar):
            self.assertEqual(self.avisos("cerrar", "20260308-01")[0], 2)
        self.assertEqual((len(list(self.pend.iterdir())), len(list(self.hechos.iterdir()))), (1, 0))
        self.assertEqual(self.avisos("cerrar", "20260308-01")[0], 0)

    def test_un_aviso_cerrado_mientras_se_lista_no_rompe_la_lista(self):
        self.nuevo("huerto", "recetario", "Uno")
        self.nuevo("huerto", "blog", "Dos")
        leer = notices.leer_texto

        def desaparece(p):
            if "20260308-01_" in str(p):
                raise FileNotFoundError(str(p))
            return leer(p)
        with mock.patch.object(notices, "leer_texto", desaparece):
            self.assertEqual(self.avisos("pendientes", "--breve")[:2],
                             (0, "20260308-02 · huerto → blog · Dos · hace 0 días\n"))
            self.assertEqual(self.avisos("revisar")[:2], (0, "1 avisos revisados · 0 ERROR · 0 AVISO\n"))


class Codificacion(CasoTablero):
    def test_marca_inicial_y_crlf_de_windows(self):
        larga = CUERPO.replace("1. Lee", "1. %s lee" % " ".join(["palabra"] * 25)).replace("\n", "\r\n")
        self.cuerpo.write_bytes(b"\xef\xbb\xbf" + larga.encode("utf-8"))
        self.assertEqual(self.nuevo()[0], 0)
        datos = next(self.pend.iterdir()).read_bytes()
        self.assertNotIn(b"\xef\xbb\xbf", datos)
        self.assertNotIn(b"\r", datos)
        self.assertEqual(self.avisos("revisar")[0], 1)

    def test_lo_que_no_es_utf8_es_error_2(self):
        self.cuerpo.write_bytes("## Qué hacer\n".encode("latin-1"))
        rc, _, err = self.nuevo()
        self.assertEqual(rc, 2)
        self.assertIn("no está en UTF-8", err)
        self.assertEqual(list(self.pend.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
