"""Los dos idiomas de punta a punta, con los nombres propios y con los del otro."""
import string
import unittest

from tests.comun import CUERPO, Caso, notices

CUERPO_EN = ("## What to do\n1. Read the harvest list.\n2. %s.\n\n## Items\n"
             "| Item | Action | Destination | Detail |\n|---|---|---|---|\n| Squash soup | ADD | soups | 2 squashes |\n")


class DePuntaAPunta(Caso):
    def test_ingles(self):
        cuerpo = self.escribir("body.md", CUERPO_EN % "Propose the change")
        rc, out, _ = self.correr("init", "--lang", "en", "--projects", "cookbook,garden,blog")
        self.assertEqual(rc, 0)
        self.assertIn("## Notices between projects", out)
        base = self.tmp / "_notices"
        self.assertEqual(sorted(p.name for p in base.iterdir()), ["README.md", "done", "pending", "projects.txt"])
        rc, out, err = self.correr("new", "--from", "garden", "--to", "cookbook", "--summary", "Too much squash",
                                   "--body", cuerpo, "--field", "harvest=squash", "--source", "body.md")
        self.assertEqual(rc, 0, err)
        nombre = "20260308-01_from-garden_to-cookbook.md"
        self.assertEqual(out, "20260308-01\n_notices/pending/%s\n" % nombre)
        self.assertEqual(self.correr("list")[1],
                         "20260308-01 · garden → cookbook · Too much squash · 0 days ago\n    harvest: squash\n"
                         "    source: body.md\n    log: 2026-03-08 · created by garden\n")
        self.assertEqual(self.correr("list", "--to", "blog", "--brief")[1], "0 pending notices for blog\n")
        self.assertEqual(self.correr("summary")[1], "cookbook: 1 (oldest from 08-Mar)\ntotal: 1\n")
        self.assertEqual(self.correr("note", "20260308-01", "--note", "half done")[0], 0)
        self.assertEqual(self.correr("check")[:2], (0, "1 notices checked · 0 ERROR · 0 WARNING\n"))
        self.assertEqual(self.correr("close", "20260308-01", "--note", "all done")[1],
                         "closed 20260308-01 → _notices/done/%s\n" % nombre)
        self.assertEqual(self.correr("show", "20260308-01")[1],
                         "---\nid: 20260308-01\ndate: 2026-03-08\nfrom: garden\nto: cookbook\nstatus: done\n"
                         "summary: Too much squash\nharvest: squash\nsource: body.md\nclosed: 2026-03-08\n---\n\n"
                         + CUERPO_EN % "Propose the change"
                         + "\n## Log\n- 2026-03-08 · created by garden\n- 2026-03-08 · half done\n"
                           "- 2026-03-08 · closed: all done\n")
        self.assertEqual(self.correr("close", "20260308-01")[0], 1)
        self.assertEqual(self.correr("check")[0], 0)

    def test_ingles_hallazgos(self):
        self.correr("init", "--lang", "en", "--projects", "garden,blog")
        cuerpo = self.escribir("body.md", CUERPO_EN % " ".join(["word"] * 21))
        self.correr("new", "--from", "garden", "--to", "blog", "--summary", "Long", "--body", cuerpo)
        rc, out, _ = self.correr("check")
        self.assertEqual(rc, 1)
        self.assertEqual(out, "WARNING _notices/pending/20260308-01_from-garden_to-blog.md: What to do, step 2: "
                              "sentence of 21 words; the maximum is 20\n1 notices checked · 0 ERROR · 1 WARNING\n")
        rc, _, err = self.correr("new", "--from", "nobody", "--to", "blog", "--summary", "x", "--body", cuerpo)
        self.assertEqual(rc, 2)
        self.assertIn("--from 'nobody' is not a valid name; use one of: garden, blog", err)

    def test_los_nombres_de_un_idioma_valen_en_el_otro(self):
        cuerpo = self.escribir("cuerpo.md", CUERPO)
        for lang, base in (("es", "_avisos"), ("en", "_notices")):
            raiz = self.tmp / lang
            raiz.mkdir()
            otro = {"es": "en", "en": "es"}[lang]
            c, o = notices.TEXTOS[otro]["comandos"], notices.TEXTOS[otro]["opciones"]
            pasos = [[c["iniciar"], "--lang", lang, o["proyectos"], "huerto,blog"],
                     [c["nuevo"], o["de"], "huerto", o["para"], "blog", o["resumen"], "Uno", o["cuerpo"], cuerpo,
                      o["campo"], "zona=norte", o["fuente"], base],
                     [c["pendientes"], o["para"], "blog", o["breve"]], [c["resumen"]], [c["ver"], "20260308-01"],
                     [c["avance"], "20260308-01", o["nota"], "va"], [c["cerrar"], "20260308-01", o["nota"], "ya"],
                     [c["revisar"]]]
            self.assertEqual(len({p[0] for p in pasos}), len(c))
            for argv in pasos:
                rc, _, err = self.correr(argv[0], o["raiz"], raiz, *argv[1:])
                self.assertEqual(rc, 0, (argv, err))
            self.assertTrue((raiz / base).is_dir())

    def test_la_ayuda_sale_en_el_idioma_del_tablero(self):
        self.assertIn("Tablero de avisos", self.correr("--help")[1])
        self.assertIn("Notice board", self.correr("--lang", "en", "--help")[1])
        self.correr("init", "--lang", "en")
        self.assertIn("Notice board", self.correr("--help")[1])
        for comando in notices.TEXTOS["es"]["comandos"].values():
            rc, out, _ = self.correr(comando, "--help")
            self.assertEqual(rc, 0)
            self.assertIn("--root", out)


def huecos(texto):
    return sorted(campo for _, campo, _, _ in string.Formatter().parse(texto) if campo is not None)


class Tabla(Caso):
    def test_mismas_claves_y_mismos_huecos(self):
        es = notices.TEXTOS["es"]
        for idioma, tabla in notices.TEXTOS.items():
            self.assertEqual(set(tabla), set(es), idioma)
            for clave, valor in tabla.items():
                self.assertIs(type(valor), type(es[clave]), (idioma, clave))
                if isinstance(valor, str):
                    self.assertEqual(huecos(valor), huecos(es[clave]), (idioma, clave))
                elif isinstance(valor, dict):
                    self.assertEqual(set(valor), set(es[clave]), (idioma, clave))
                    self.assertEqual(len(set(valor.values())), len(valor), (idioma, clave))


if __name__ == "__main__":
    unittest.main()
