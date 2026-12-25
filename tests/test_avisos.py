"""Los comandos sobre un tablero en español: formato en disco, listas, avance, cierre y revisión."""
import datetime
import unittest

from tests.comun import CUERPO, CasoTablero


def dia(n):
    return datetime.date(2026, 3, n)


class Nuevo(CasoTablero):
    def test_id_correlativo_y_formato(self):
        rc, out, err = self.nuevo("huerto", "recetario", "Uno", "--campo", "cosecha=calabaza, albahaca")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.splitlines(), ["20260308-01",
                                            "_avisos/pendientes/20260308-01_de-huerto_para-recetario.md"])
        rc, out, _ = self.nuevo("huerto", "blog", "Dos")
        self.assertEqual(rc, 0)
        self.assertEqual(out.splitlines()[0], "20260308-02")
        self.assertEqual(sorted(p.name for p in self.pend.iterdir()),
                         ["20260308-01_de-huerto_para-recetario.md", "20260308-02_de-huerto_para-blog.md"])
        t = self.texto(self.pend, "20260308-01")
        self.assertTrue(t.startswith("---\nid: 20260308-01\nfecha: 2026-03-08\nde: huerto\npara: recetario\n"
                                     "estado: pendiente\nresumen: Uno\ncosecha: calabaza, albahaca\n---\n\n"
                                     "## Qué hacer\n"))
        self.assertIn(CUERPO, t)
        self.assertTrue(t.endswith("\n## Bitácora\n- 2026-03-08 · creado por huerto\n"))
        self.assertNotIn(b"\r", next(self.pend.iterdir()).read_bytes())

    def test_otro_dia_vuelve_a_01_y_salta_ids_cerrados(self):
        self.nuevo()
        self.assertEqual(self.avisos("cerrar", "20260308-01")[0], 0)
        self.assertEqual(self.nuevo()[1].splitlines()[0], "20260308-02")  # el 01 vive en hechos/: sigue ocupado
        self.assertEqual(self.nuevo(dia=dia(9))[1].splitlines()[0], "20260309-01")

    def test_con_bitacora_propia_no_la_duplica(self):
        self.escribir("cuerpo.md", CUERPO + "\n## Bitácora\n- 2026-03-08 · creado por huerto (sesión 3)\n")
        self.assertEqual(self.nuevo()[0], 0)
        t = self.texto(self.pend, "20260308-01")
        self.assertEqual(t.count("## Bitácora"), 1)
        self.assertNotIn("· creado por huerto\n", t)

    def test_nombre_invalido_falla(self):
        for de, para in (("huert", "recetario"), ("huerto", "RECETARIO")):
            rc, _, err = self.nuevo(de, para)
            self.assertEqual(rc, 2)
            self.assertIn("no es un nombre válido; usa uno de: recetario, huerto, blog", err)
        self.assertEqual(list(self.pend.iterdir()), [])

    def test_resumen_largo_falla(self):
        self.assertEqual(self.nuevo("huerto", "recetario", "x" * 120)[0], 0)
        rc, _, err = self.nuevo("huerto", "recetario", "x" * 121)
        self.assertEqual(rc, 2)
        self.assertIn("121 caracteres", err)
        self.assertEqual(len(list(self.pend.iterdir())), 1)

    def test_fuente_inexistente_falla(self):
        self.assertEqual(self.nuevo("huerto", "recetario", "Uno", "--fuente", "no/existe.txt")[0], 2)
        (self.raiz / "huerto").mkdir()
        (self.raiz / "huerto" / "cosecha.txt").write_text("x", encoding="utf-8")
        rc, _, err = self.nuevo("huerto", "recetario", "Uno", "--fuente", "huerto/cosecha.txt",
                                "--campo", "cosecha=calabaza")
        self.assertEqual(rc, 0, err)
        # la fuente va al final, aunque se haya escrito antes que el campo
        self.assertIn("cosecha: calabaza\nfuente: huerto/cosecha.txt\n---", self.texto(self.pend, "20260308-01"))
        (self.raiz / "huerto" / "cosecha.txt").unlink()
        self.assertIn("la fuente no existe: huerto/cosecha.txt", self.avisos("revisar")[1])


class Listas(CasoTablero):
    PROYECTOS = "recetario,blog,huerto,taller"

    def test_pendientes_breve_vacio_y_resumen(self):
        self.assertEqual(self.avisos("pendientes", "--breve")[:2], (0, "0 avisos pendientes\n"))
        self.nuevo("huerto", "recetario", "Nuevo", dia=dia(7))
        self.nuevo("blog", "recetario", "Viejo", dia=dia(3))
        self.nuevo("huerto", "blog", "Otro", "--campo", "zona=norte", "--campo", "agua=poca", dia=dia(5))
        rc, out, _ = self.avisos("pendientes", "--para", "recetario", "--breve")
        self.assertEqual(rc, 0)
        self.assertEqual(out.splitlines(), ["20260303-01 · blog → recetario · Viejo · hace 5 días",
                                            "20260307-01 · huerto → recetario · Nuevo · hace 1 día"])
        self.assertEqual(self.avisos("pendientes", "--para", "taller", "--breve")[:2],
                         (0, "0 avisos pendientes para taller\n"))
        rc, out, _ = self.avisos("pendientes")
        self.assertEqual(rc, 0)
        self.assertEqual(out.splitlines()[2:6], ["20260305-01 · huerto → blog · Otro · hace 3 días",
                                                 "    zona: norte", "    agua: poca",
                                                 "    bitácora: 2026-03-05 · creado por huerto"])
        self.assertEqual(self.avisos("resumen")[1].splitlines(),
                         ["recetario: 2 (el más viejo del 03-mar)", "blog: 1 (el más viejo del 05-mar)", "total: 3"])


class AvanceYCierre(CasoTablero):
    def test_avance_al_final_de_la_bitacora(self):
        self.escribir("cuerpo.md", CUERPO + "\n## Bitácora\n- 2026-03-08 · creado por huerto\n\n## Notas\nnada\n")
        self.nuevo()
        rc, _, err = self.avisos("avance", "20260308-01", "--nota", "primera mitad hecha", dia=dia(9))
        self.assertEqual(rc, 0, err)
        t = self.texto(self.pend, "20260308-01")
        self.assertIn("## Bitácora\n- 2026-03-08 · creado por huerto\n- 2026-03-09 · primera mitad hecha\n\n"
                      "## Notas\n", t)
        self.assertIn("estado: pendiente\n", t)
        self.assertEqual(self.avisos("avance", "20260308-09", "--nota", "x")[0], 2)

    def test_cerrar_mueve_marca_y_no_repite(self):
        self.nuevo()
        rc, _, err = self.avisos("cerrar", "20260308-01", "--nota", "3 de 5 hechos", dia=dia(10))
        self.assertEqual(rc, 0, err)
        self.assertEqual(list(self.pend.iterdir()), [])
        t = self.texto(self.hechos, "20260308-01")
        self.assertIn("estado: hecho\nresumen:", t)
        self.assertIn("cerrado: 2026-03-10\n---\n", t)
        self.assertTrue(t.endswith("- 2026-03-08 · creado por huerto\n- 2026-03-10 · cerrado: 3 de 5 hechos\n"))
        self.assertEqual(len(list(self.hechos.iterdir())), 1)       # sin temporales
        rc, _, err = self.avisos("cerrar", "20260308-01")
        self.assertEqual(rc, 1)
        self.assertIn("ya está cerrado", err)
        self.assertEqual(self.avisos("avance", "20260308-01", "--nota", "tarde")[0], 2)
        self.assertEqual(self.avisos("ver", "20260308-01")[:2], (0, t))

    def test_cerrar_sin_nota(self):
        self.nuevo()
        self.assertEqual(self.avisos("cerrar", "20260308-01")[0], 0)
        self.assertTrue(self.texto(self.hechos, "20260308-01").endswith("- 2026-03-08 · cerrado: sin nota\n"))


class Revisar(CasoTablero):
    def test_limpio_sale_0(self):
        self.assertEqual(self.avisos("revisar")[:2], (0, "0 avisos revisados · 0 ERROR · 0 AVISO\n"))
        self.nuevo()
        self.nuevo("huerto", "blog", "Otro")
        self.avisos("cerrar", "20260308-02")
        # Lo que no es un aviso se ignora: copias de respaldo y nombres sin `AAAAMMDD-NN_`.
        for nombre in ("20260308-01_de-huerto_para-recetario.md.bak-20260308",
                       "20260308-01_de-huerto_para-recetario.md~", "notas.md"):
            (self.pend / nombre).write_text("basura", encoding="utf-8")
        self.assertEqual(self.avisos("revisar")[:2], (0, "2 avisos revisados · 0 ERROR · 0 AVISO\n"))

    def con_paso_2(self, paso):
        self.escribir("cuerpo.md", CUERPO.replace("2. Propón a la persona el cambio para cada elemento.", paso))
        self.assertEqual(self.nuevo()[0], 0)
        return self.avisos("revisar")[:2]

    def test_frase_de_25_palabras_es_aviso(self):
        rc, out = self.con_paso_2("2. %s." % " ".join(["palabra"] * 25))
        self.assertEqual(rc, 1)
        self.assertEqual(out, "AVISO _avisos/pendientes/20260308-01_de-huerto_para-recetario.md: "
                              "Qué hacer, paso 2: frase de 25 palabras; el máximo es 20\n"
                              "1 avisos revisados · 0 ERROR · 1 AVISO\n")

    def test_comillas_invertidas_cuentan_como_una_palabra(self):
        codigo = "`%s`" % " ".join(["x"] * 30)
        self.assertEqual(self.con_paso_2("2. Corre %s en la terminal. %s." % (codigo, " ".join(["corta"] * 19)))[0], 0)

    def cambiar(self, *cambios):
        p = next(self.pend.iterdir())
        t = p.read_text(encoding="utf-8")
        for viejo, nuevo in cambios:
            self.assertIn(viejo, t)
            t = t.replace(viejo, nuevo)
        p.write_text(t, encoding="utf-8")
        return p

    def test_estado_incoherente_es_error(self):
        self.nuevo()
        p = self.cambiar(("estado: pendiente", "estado: hecho"))
        rc, out, _ = self.avisos("revisar")
        self.assertEqual(rc, 1)
        self.assertIn("ERROR _avisos/pendientes/%s: estado «hecho» en pendientes/; debe ser «pendiente»" % p.name, out)

    def test_id_nombre_fecha_y_campos(self):
        self.nuevo()
        self.cambiar(("id: 20260308-01", "id: 20260308-07"), ("para: recetario", "para: receta"),
                     ("de: huerto\n", ""), ("fecha: 2026-03-08", "fecha: 20260308"))
        rc, out, _ = self.avisos("revisar")
        self.assertEqual(rc, 1)
        self.assertIn("falta el campo «de»", out)
        self.assertIn("el id 20260308-07 no coincide", out)
        self.assertIn("«para: receta» no es un nombre válido", out)
        self.assertIn("fecha inválida '20260308'", out)


if __name__ == "__main__":
    unittest.main()
