import unittest,tempfile,json
from pathlib import Path
from voix import Atelier
class Replay(unittest.TestCase):
 def setUp(self):
    tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.file=Path(tmp.name)/"log";self.time=100
    self.a=Atelier(self.file,lambda:self.time)
 def ready(self):
    for x in ["origine vérifiée","feuille immobilisée","épaisseur vérifiée","lame trois verrouillée"]: self.a.accept(x)
 def test_ambiguous(self):
    self.assertIn("Pas de commande",self.a.accept("oui feu vert"));self.assertIsNone(self.a.pending)
 def test_scope_and_repeat(self):
    self.ready();self.a.accept("carré à vide");self.assertIn("attente",self.a.accept("tester la coupe"))
    cmd="confirmer "+self.a.pending[1];r=self.a.accept(cmd,"repeat");self.assertIn("repérage",r);self.assertEqual(self.a.accept(cmd,"repeat"),r);self.assertIn("invalide",self.a.accept(cmd))
    self.assertFalse(any(json.loads(l)["envoi_machine"] for l in self.file.read_text(encoding="utf-8").splitlines()))
 def test_pause(self):
    self.ready();self.a.accept("tester la coupe");cmd="confirmer "+self.a.pending[1];self.a.accept("pause");self.assertIn("invalide",self.a.accept(cmd))
 def test_invalidations(self):
    for x in ["outil retiré","feuille déplacée","erreur USB","redémarrage","profondeur modifiée"]:
        self.ready();self.a.accept(x);self.assertIn("manquants",self.a.accept("tester la coupe"))
 def test_drift(self):
    self.ready();self.a.accept("décalage deux millimètres");self.assertIn("origine",self.a.accept("tester la coupe"))
 def test_expired(self):
    self.ready();self.a.accept("tester la coupe");cmd="confirmer "+self.a.pending[1];self.time+=61;self.assertIn("expirée",self.a.accept(cmd))
 def test_unknown_restart(self):
    self.ready();self.a.accept("tester la coupe");b=Atelier(self.file);self.assertIn("invalide",b.accept("confirmer "+self.a.pending[1]))
 def test_observation(self):
    self.assertIn("opérateur seulement",self.a.accept("coupe partielle"));self.assertIn("Machine inconnue",self.a.accept("état"))
 def test_event_id_collision(self):
    self.ready();self.a.accept("tester la coupe","event")
    self.assertIn("réutilisé",self.a.accept("pause","event"))
    self.assertIsNone(self.a.pending);self.assertEqual(self.a.checks,set())
 def test_expired_replay_cannot_return_old_challenge(self):
    self.ready();self.a.accept("tester la coupe","event");code=self.a.pending[1];self.time+=61
    self.assertNotIn(code,self.a.accept("tester la coupe","event"))
    self.assertIn("confirmer",self.a.accept("tester la coupe","new-event"))
 def test_journal_does_not_store_confirmation(self):
    self.ready();self.a.accept("tester la coupe");code=self.a.pending[1];self.a.accept("confirmer "+code)
    rows=[json.loads(l) for l in self.file.read_text(encoding="utf-8").splitlines()]
    self.assertNotIn(code,rows[-1]["parole"]);self.assertNotIn(code,rows[-2]["reponse"])
if __name__=="__main__":unittest.main()
