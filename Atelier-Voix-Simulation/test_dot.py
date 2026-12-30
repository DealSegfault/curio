import unittest, tempfile, json
from unittest.mock import patch
from pathlib import Path
from atelier_dot import zone,historique

class Dot(unittest.TestCase):
 def test_plexi(self):
    self.assertEqual(zone("plexi_scotch",200,250,5,7)["zone_mm"],[15,37,195,247])
 def test_papier(self):
    self.assertEqual(zone("papier_feutre",305,305)["zone_mm"],[20,20,210,285])
 def test_rejets(self):
    for args in [("papier_feutre",100,100,0,0,0),("plexi_scotch",50,40),("papier_feutre",300,300,9),("papier_feutre",30,90,240),("autre",50,50)]:
        with self.assertRaises(ValueError):zone(*args)
 def test_journal(self):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"a-progression.json"
        p.write_text('{"status":"stopped","completed":10,"parked":false}')
        self.assertEqual(historique(Path(d),p.stem)[0]["completed"],10)
        with self.assertRaises(ValueError):historique(Path(d),"../a")
 def test_panneau(self):
    import mcp_curio as m
    f=lambda n:m.TOOLS[n][1]
    job={"blocs":[{"paths":[[(50,55),(55,60)]]}],"source":"test"}
    with tempfile.TemporaryDirectory() as tmp,patch.object(m,"ROOT",Path(tmp)),patch("atelier_dot.presence",return_value={"usb_present":True}),patch.object(m.USB,"enabled",True),patch.object(m,"source",return_value="test"),patch("plan.prepare_job",return_value=job),patch("atelier_dot.subprocess.Popen") as proc:
        def make():return f("valider_travail")("id",10,False,0,profil="papier_feutre",support_largeur_mm=200,support_hauteur_mm=200)["panneau_disponible"]
        self.assertTrue(make())
        proc.assert_not_called()
        self.assertFalse(f("ouvrir_panneau_feutre")()["envoi"])
        proc.assert_called_once()
        with self.assertRaises(ValueError):f("ouvrir_panneau_feutre")()
 def test_hauteur(self):
    import mcp_curio as m
    self.assertIsNone(m.TOOLS["calibrer_hauteur"][1]()["mesure_mm"])
