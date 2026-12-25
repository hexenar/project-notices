"""Los dos tableros de ejemplo: limpios, equivalentes y con la guía que crea `iniciar`."""
import unittest

from tests.comun import RAIZ, Caso, notices


class Ejemplos(Caso):
    CARPETAS = {"es": "ejemplo", "en": "example"}

    def test_limpios_y_con_tres_pendientes(self):
        for idioma, carpeta in self.CARPETAS.items():
            rc, out, _ = self.correr("--raiz", RAIZ / carpeta, "revisar")
            self.assertEqual((rc, out.split()[0]), (0, "4"), out)
            self.assertEqual(self.correr("--raiz", RAIZ / carpeta, "resumen")[1].splitlines()[-1], "total: 3")
            self.assertEqual(notices.IDIOMA, idioma)

    def test_guia_al_dia(self):
        for idioma, carpeta in self.CARPETAS.items():
            tabla = notices.TEXTOS[idioma]
            self.correr("init", "--lang", idioma)
            ruta = "%s/%s" % (tabla["carpeta"], tabla["guia"])
            self.assertEqual((RAIZ / carpeta / ruta).read_text(encoding="utf-8"),
                             (self.tmp / ruta).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
