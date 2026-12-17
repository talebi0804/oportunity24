import datetime
import unittest
from scripts.update_boe import category,parse

class TestBoe(unittest.TestCase):
    def test_employment(self):
        self.assertEqual(category("2B","Convocatoria para proveer una plaza"),"empleo")
        self.assertEqual(category("2B","Se convoca proceso selectivo por turno libre"),"empleo")
        self.assertIsNone(category("2B","Se convoca provisión por libre designación"))
        self.assertIsNone(category("2B","Modificación de convocatoria para proveer una plaza"))
        self.assertIsNone(category("2B","Se convoca proceso selectivo por promoción interna"))
    def test_grants(self):
        self.assertEqual(category("5B","Extracto por el que se convocan becas"),"becas")
        self.assertEqual(category("3","Se convocan ayudas a la investigación"),"ayudas")
        self.assertIsNone(category("5B","Extracto de modificación por el que se convocan ayudas"))
        self.assertIsNone(category("5B","Resolución por la que se modifica la convocatoria de subvenciones"))
    def test_xml(self):
        xml=b"""<response><status><code>200</code></status><data><sumario><metadatos><fecha_publicacion>20261217</fecha_publicacion></metadatos><diario><seccion codigo="2B"><departamento><epigrafe><item><identificador>BOE-A-2026-1</identificador><titulo>Convocatoria para proveer una plaza</titulo><url_html>https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-1</url_html></item><item><identificador>BOE-A-2026-2</identificador><titulo>Convocatoria para proveer una plaza</titulo><url_html>https://example.com</url_html></item></epigrafe></departamento></seccion></diario></sumario></data></response>"""
        items=parse(xml,datetime.date(2026,12,17))
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]["published"],"2026-12-17")
        with self.assertRaises(ValueError):
            parse(xml,datetime.date(2026,12,16))
    def test_not_published(self):
        self.assertEqual(parse(b"<response><status><code>404</code></status></response>",datetime.date(2026,12,17)),[])
        with self.assertRaises(ValueError):
            parse(b"<response><status><code>500</code></status></response>",datetime.date(2026,12,17))
