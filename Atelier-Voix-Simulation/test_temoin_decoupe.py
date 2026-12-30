import unittest
from temoin_decoupe import plan,Witness
ARGS=dict(largeur_mm=210,hauteur_mm=297,x_mm=45,y_mm=15,profondeur=2,pression=1,vitesse=1,zone_vierge=True)
class CutPreparation(unittest.TestCase):
 def test_geometry(self):
    p=plan(**ARGS);self.assertEqual(p["contour_mm"],[[45,15],[60,15],[60,30],[45,30],[45,15]])
    self.assertFalse(p["envoi_physique"]);self.assertFalse(p["coupe_disponible"]);self.assertEqual(p["passes"],1);self.assertIsNone(p["observation_physique"])
 def test_invalid(self):
    for changes in (dict(x_mm=4),dict(y_mm=280),dict(largeur_mm=301),dict(x_mm=float("nan")),dict(zone_vierge=False),dict(profondeur=True),dict(pression=34),dict(vitesse=0)):
        with self.subTest(changes=changes),self.assertRaises(ValueError):plan(**(ARGS|changes))
 def test_token(self):
    clock=[0]; w=Witness(lambda:clock[0]);p=w.prepare(**ARGS)
    self.assertFalse(w.confirm(p["code_apercu"],True)["envoi_physique"])
    with self.assertRaises(ValueError):w.confirm(p["code_apercu"],True)
    p=w.prepare(**ARGS);clock[0]=61
    with self.assertRaises(ValueError):w.confirm(p["code_apercu"],True)
 def test_cancel(self):
    w=Witness();p=w.prepare(**ARGS);w.cancel()
    with self.assertRaises(ValueError):w.confirm(p["code_apercu"],True)
if __name__=="__main__":unittest.main()
