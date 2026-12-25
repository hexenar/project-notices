"""Crear el tablero, encontrarlo, su lista de proyectos y los campos adicionales."""
import os
import re
import unittest

from tests.comun import DIA, RAIZ, Caso, CasoTablero, notices


class Iniciar(Caso):
    def test_crea_carpetas_lista_guia_y_fragmento(self):
        rc, out, err = self.correr("iniciar", "--proyectos", "recetario, huerto")
        self.assertEqual(rc, 0, err)
        base = self.tmp / "_avisos"
        self.assertEqual(sorted(p.name for p in base.iterdir()), ["LEEME.md", "hechos", "pendientes", "proyectos.txt"])
        self.assertTrue((base / "proyectos.txt").read_text(encoding="utf-8").endswith("\nrecetario\nhuerto\n"))
        self.assertIn('python3 "%s" --raiz "%s"' % (RAIZ / "notices.py", self.tmp), out.replace("python ", "python3 "))
        for comando in ("pendientes --para <proyecto> --breve", "ver <id>", "cerrar <id> --nota"):
            self.assertIn("`notices.py " + comando, out)

    def test_no_pisa_un_tablero(self):
        self.correr("iniciar", "--proyectos", "recetario")
        for p in (self.tmp / "_avisos").glob("*.*"):
            p.write_text("mío", encoding="utf-8")
        for argv in (["iniciar"], ["iniciar", "--lang", "es", "--proyectos", "blog"], ["init"]):
            rc, _, err = self.correr(*argv)
            self.assertEqual(rc, 2)
            self.assertIn("ya hay un tablero", err)
        self.assertEqual({p.read_text(encoding="utf-8") for p in (self.tmp / "_avisos").glob("*.*")}, {"mío"})

    def test_sin_lang_no_crea_otro_tablero_junto_al_que_ya_esta(self):
        self.correr("init", "--lang", "en")
        rc, _, err = self.correr("init")
        self.assertEqual(rc, 2)
        self.assertIn("there is already a board", err)
        self.assertFalse((self.tmp / "_avisos").exists())

    def test_no_busca_hacia_arriba(self):
        self.correr("iniciar")
        dentro = self.tmp / "aparte"
        dentro.mkdir()
        os.chdir(str(dentro))
        self.assertEqual(self.correr("iniciar")[0], 0)
        self.assertTrue((dentro / "_avisos").is_dir())

    def test_raiz_o_proyectos_malos_no_crean_nada(self):
        self.assertEqual(self.correr("iniciar", "--raiz", self.tmp / "no-existe")[0], 2)
        for lista, mensaje in (("huerto,Mi Blog", "«Mi Blog» no es un nombre de proyecto"),
                               ("huerto,blog,huerto", "«huerto» está repetido")):
            rc, _, err = self.correr("iniciar", "--proyectos", lista)
            self.assertEqual(rc, 2)
            self.assertIn("--proyectos: ", err)
            self.assertIn(mensaje, err)
        self.assertEqual(list(self.tmp.iterdir()), [])


class Guia(Caso):
    def test_la_guia_cumple_sus_reglas(self):
        for idioma, tabla in notices.TEXTOS.items():
            self.assertEqual(self.correr("init", "--lang", idioma)[0], 0)
            texto = (self.tmp / tabla["carpeta"] / tabla["guia"]).read_text(encoding="utf-8")
            numerados = notices.pasos(texto.split("\n"))
            self.assertGreater(len(numerados), 20)
            for n, paso in numerados:
                self.assertEqual(notices.frases_largas(paso), [], (idioma, n, paso))
            for linea in re.sub(r"(?s)```.*?```", "", texto).split("\n"):   # y la prosa, fuera de tablas y bloques
                if not linea.startswith("|"):
                    self.assertEqual(notices.frases_largas(linea), [], (idioma, linea))

    def test_el_ejemplo_de_la_guia_pasa_revisar(self):
        for idioma, tabla in notices.TEXTOS.items():
            self.correr("init", "--lang", idioma, "--projects", "huerto,recetario,garden,cookbook")
            aviso = re.search(r"(?s)```\n(---\n.*?)```", tabla["t_guia"]).group(1)
            fm = notices.partir(aviso)[0]
            c = tabla["campos"]
            self.escribir(fm[c["fuente"]], "x")
            nombre = tabla["archivo"].format(id=fm["id"], de=fm[c["de"]], para=fm[c["para"]])
            self.escribir("%s/%s/%s" % (tabla["carpeta"], tabla["pendientes"], nombre), aviso)
            rc, out, _ = self.correr("--lang", idioma, "check")
            self.assertEqual(rc, 0, out)


class Buscar(Caso):
    def setUp(self):
        super().setUp()
        self.casa = self.tmp / "casa"
        self.otra = self.tmp / "otra"
        for raiz, proyecto in ((self.casa, "huerto"), (self.otra, "blog")):
            raiz.mkdir()
            self.correr("--raiz", raiz, "iniciar", "--proyectos", proyecto)
            self.escribir("%s/_avisos/pendientes/20260308-01_de-x_para-%s.md" % (raiz.name, proyecto),
                          "---\nid: 20260308-01\npara: %s\n---\n" % proyecto)

    def visto(self, *argv):
        rc, out, err = self.correr(*argv, "resumen")
        self.assertEqual(rc, 0, err)
        return out.split(":")[0]

    def test_hacia_arriba_variable_y_opcion(self):
        hondo = self.casa / "a" / "b"
        hondo.mkdir(parents=True)
        os.chdir(str(hondo))
        self.assertEqual(self.visto(), "huerto")
        os.environ[notices.VARIABLE_RAIZ] = str(self.otra)
        self.assertEqual(self.visto(), "blog")
        self.assertEqual(self.visto("--raiz", self.casa), "huerto")
        self.assertEqual(self.correr("resumen", "--root", self.casa)[1].split(":")[0], "huerto")

    def test_sin_tablero_sugiere_init(self):
        os.chdir(str(self.tmp))
        for argv, pista in ((["resumen"], "notices.py iniciar"), (["--lang", "en", "summary"], "notices.py init"),
                            (["--raiz", self.tmp, "ver", "20260308-01"], "notices.py iniciar")):
            rc, _, err = self.correr(*argv)
            self.assertEqual(rc, 2)
            self.assertIn(pista, err)
        # con una raíz dada no se sube, aunque arriba haya un tablero
        (self.casa / "a").mkdir()
        self.assertEqual(self.correr("--raiz", self.casa / "a", "resumen")[0], 2)

    def test_con_los_dos_tableros_manda_lang(self):
        self.assertEqual(self.correr("init", "--root", self.casa, "--lang", "en", "--projects", "garden")[0], 0)
        self.assertIn("avisos revisados", self.correr("--raiz", self.casa, "check")[1])
        self.assertIn("notices checked", self.correr("--raiz", self.casa, "check", "--lang", "en")[1])


class Proyectos(CasoTablero):
    def lista(self, texto):
        (self.base / "proyectos.txt").write_text(texto, encoding="utf-8")

    def test_descripcion_comentarios_y_orden(self):
        self.lista("# los míos\n\nhuerto | Siembra | y riego\n  blog\nrecetario |\n")
        self.nuevo("huerto", "recetario")
        self.nuevo("huerto", "blog")
        self.assertEqual([ln.split(":")[0] for ln in self.avisos("resumen")[1].splitlines()],
                         ["blog", "recetario", "total"])
        self.assertEqual(self.avisos("revisar")[0], 0)

    def test_lista_mala_vacia_o_ausente(self):
        for texto, mensaje in (("huerto\nMi Blog | x\n", "_avisos/proyectos.txt, renglón 2: «Mi Blog»"),
                               ("huerto\nblog\nhuerto | x\n", "renglón 3: el proyecto «huerto» está repetido"),
                               ("# nada\n", "la lista de proyectos está vacía")):
            self.lista(texto)
            rc, _, err = self.nuevo()
            self.assertEqual(rc, 2)
            self.assertIn(mensaje, err)
        (self.base / "proyectos.txt").unlink()
        rc, _, err = self.avisos("revisar")
        self.assertEqual(rc, 2)
        self.assertIn("falta _avisos/proyectos.txt", err)


class Campos(CasoTablero):
    def test_repetible_y_en_su_orden(self):
        self.nuevo("huerto", "blog", "Uno", "--campo", "zona=norte", "--field", "año=2026", "--campo", "liga=a=b: c")
        self.assertIn("resumen: Uno\nzona: norte\naño: 2026\nliga: a=b: c\n---\n", self.texto(self.pend, "20260308-01"))

    def test_rechaza_claves_reservadas_malas_o_repetidas(self):
        for valores, mensaje in ((["estado=hecho"], "campo del programa"), (["Fuente=x"], "campo del programa"),
                                 (["cerrado=x"], "campo del programa"), (["sin igual"], "clave=valor"),
                                 (["con espacio=x"], "clave=valor"), (["a:b=x"], "clave=valor"), (["=x"], "clave=valor"),
                                 (["zona="], "--campo zona está vacío"), (["zona=a\nb: c"], "saltos de línea"),
                                 (["zona=a", "zona=b"], "«zona» está repetido")):
            rc, _, err = self.nuevo("huerto", "blog", "Uno", *[x for v in valores for x in ("--campo", v)])
            self.assertEqual(rc, 2, valores)
            self.assertIn(mensaje, err)
        self.assertEqual(list(self.pend.iterdir()), [])


class Errores(CasoTablero):
    def test_codigo_2(self):
        for argv in ([], ["nada"], ["ver"], ["avance", "20260308-01"], ["ver", "1"], ["ver", "20260308-01"],
                     ["cerrar", "20260308-01"], ["revisar", "--lang", "fr"], ["pendientes", "--par", "blog"]):
            self.assertEqual(self.avisos(*argv)[0], 2, argv)

    def test_version(self):
        self.assertEqual(self.correr("--version")[:2], (0, "notices.py %s\n" % notices.VERSION))
        self.assertEqual(notices.VERSION, "1.0.0")
        self.assertEqual(DIA.year, 2026)


if __name__ == "__main__":
    unittest.main()
