import unittest
from unittest.mock import patch
import mcp_curio as m

class TestMedia(unittest.TestCase):
 def test_diagnostic_seul(self):
    with patch.object(m.USB,"lire",side_effect=AssertionError),patch.object(m,"operation_usb",side_effect=AssertionError):
        call=m.TOOLS["preparer_media_studio"][1]
        for mode in ("dessin","decoupe","gravure"):
            r=call(mode)
            self.assertFalse(r["automatique"] or r["lecture_usb"] or r["envoi"])
            expected=["auto_media_thickness"] if mode=="gravure" else ["is_electrostatic_mat_loaded","electrostatic_absorption on","auto_media_thickness","electrostatic_absorption off"]
            self.assertEqual([x["identifiant"] for x in r["fonctions"]],expected)
            for x in r["fonctions"]:
                self.assertIsNone(x["etat_machine"])
                self.assertFalse(x["commande_usb_disponible"])
        with self.assertRaises(ValueError):call("autre")
