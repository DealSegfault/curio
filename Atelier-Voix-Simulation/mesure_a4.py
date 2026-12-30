"""Cycle unique testé sur papier A4, sans outil, Curio 2 V1.16."""
import json
import sqlite3
import time
import uuid
from contextlib import closing

def cycle(dev,result,folder,evenement):
    from usb_guard import _at_home
    if str(uuid.UUID(evenement))!=evenement:
        raise ValueError("Identifiant de montage invalide")
    if result["firmware"]!="CURIO 2 V1.16" or result["etat_brut"]!="0" or not (_at_home(result["position_brute"]) or tuple(result["position_brute"])==(3000,3000,10)):
        raise ValueError("Curio 2 V1.16 au repos et relevée à l’origine ou au point A4 requise.")
    if dev._query(b"\x1b\x15\x03").replace(" ","")!="0,0":
        raise ValueError("Les deux logements doivent être vides.")
    if dev._query(b"TR1\x03")!="1":
        raise ValueError("Active le plateau et vérifie le maintien du papier.")
    before=dev._query(b"TP1\x03")
    if not before.isdecimal() or int(before)>200:
        raise ValueError("Lecture initiale incohérente.")
    with closing(sqlite3.connect(folder/"mesures-a4.sqlite",timeout=0)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS cycles(id TEXT PRIMARY KEY, date REAL, avant TEXT, resultat TEXT)")
        with db:
            if not db.execute("INSERT OR IGNORE INTO cycles VALUES(?,?,?,NULL)",(evenement,time.time(),before)).rowcount:
                raise ValueError("Cycle déjà demandé. Aucun nouvel envoi.")
        if (folder/"manoeuvre.lock").exists():raise RuntimeError("Départ bloqué, Atelier désarmé.")
        dev.link.timeout=40000
        raw=dev._query(b"TP0,3000,3000\x03")
        if not raw.isdecimal() or int(raw)>=200:
            raise RuntimeError("Détection sans résultat valide. Vérifie la machine.")
        time.sleep(2)
        if dev.status()[0]!="0":
            raise RuntimeError("Repos non confirmé.")
        pos=dev.position()
        if tuple(pos)!=(3000,3000,10) or dev._query(b"TP1\x03")!=raw or dev._query(b"TR1\x03")!="1":
            raise RuntimeError("Position, relecture ou plateau non confirmé.")
        if dev._query(b"\x1b\x15\x03").replace(" ","")!="0,0":
            raise RuntimeError("Retour interrompu, outils à vérifier.")
        if (folder/"manoeuvre.lock").exists():raise RuntimeError("Atelier désarmé. Retour non effectué.")
        payload=b"M0,0\x03"
        if dev.link.write(payload) not in (None,len(payload)):
            raise RuntimeError("Retour incomplet.")
        dev.link.flush()
        end_pos=None
        for _ in range(120):
            time.sleep(.15)
            status=dev.status()[0]
            if status=="0":
                end_pos=tuple(dev.position())
                if _at_home(end_pos):
                    break
            elif status!="1":
                raise RuntimeError("Retour interrompu, état inattendu.")
        else:
            raise RuntimeError("Origine non confirmée.")
        if dev._query(b"TR1\x03")!="1" or dev._query(b"TP1\x03")!=raw:
            raise RuntimeError("Contrôle après retour non conforme.")
        result.update(position_mesure=pos,position_finale=end_pos,tp1_brut=raw,tr1_brut="1",mesure_fraiche=True,
                      mouvement_demande=True,epaisseur_mm=None,evenement=evenement)
        with db:
            db.execute("UPDATE cycles SET resultat=? WHERE id=?",(json.dumps(result),evenement))
        return result


def cycle_support(dev,result,folder,evenement,*,x_mm,y_mm):
    """Cycle unique de mesure d’épaisseur (TP0,y,x) sans exiger l’électrostatique (mode gravure / bac déchets)."""
    from usb_guard import _at_home
    if str(uuid.UUID(evenement))!=evenement:
        raise ValueError("Identifiant de montage invalide")
    if result["firmware"]!="CURIO 2 V1.16" or result["etat_brut"]!="0" or not _at_home(result["position_brute"]):
        raise ValueError("Curio 2 V1.16 au repos et relevée à l’origine requise.")
    if not (20<=float(x_mm)<=285 and 20<=float(y_mm)<=285):
        raise ValueError("Point de mesure hors zone sûre (20–285 mm).")
    x_pas=round(float(x_mm)*20)
    y_pas=round(float(y_mm)*20)
    before=dev._query(b"TP1\x03")
    if not before.isdecimal() or int(before)>200:
        raise ValueError("Lecture initiale incohérente.")
    with closing(sqlite3.connect(folder/"mesures-a4.sqlite",timeout=0)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS cycles(id TEXT PRIMARY KEY, date REAL, avant TEXT, resultat TEXT)")
        with db:
            if not db.execute("INSERT OR IGNORE INTO cycles VALUES(?,?,?,NULL)",(evenement,time.time(),before)).rowcount:
                raise ValueError("Cycle déjà demandé. Aucun nouvel envoi.")
        if (folder/"manoeuvre.lock").exists():
            raise RuntimeError("Départ bloqué, Atelier désarmé.")
        dev.link.timeout=40000
        raw=dev._query(f"TP0,{y_pas},{x_pas}\x03".encode("ascii"))
        if not raw.isdecimal() or int(raw)>=200:
            raise RuntimeError("Détection sans résultat valide. Vérifie le support et la zone mate.")
        time.sleep(2)
        if dev.status()[0]!="0":
            raise RuntimeError("Repos non confirmé.")
        pos=dev.position()
        if abs(pos[0]-y_pas)>3 or abs(pos[1]-x_pas)>3 or pos[2]!=10 or dev._query(b"TP1\x03")!=raw:
            raise RuntimeError("Position ou relecture après mesure non confirmée.")
        if (folder/"manoeuvre.lock").exists():
            raise RuntimeError("Atelier désarmé. Retour non effectué.")
        payload=b"M0,0\x03"
        if dev.link.write(payload) not in (None,len(payload)):
            raise RuntimeError("Retour incomplet.")
        dev.link.flush()
        end_pos=None
        for _ in range(120):
            time.sleep(.15)
            status=dev.status()[0]
            if status=="0":
                end_pos=tuple(dev.position())
                if _at_home(end_pos):
                    break
            elif status!="1":
                raise RuntimeError("Retour interrompu, état inattendu.")
        else:
            raise RuntimeError("Origine non confirmée.")
        if dev._query(b"TP1\x03")!=raw:
            raise RuntimeError("Contrôle TP1 après retour non conforme.")
        tr=dev._query(b"TR1\x03")
        result.update(position_mesure=list(pos),position_finale=list(end_pos),tp1_brut=raw,tr1_brut=tr,
                      mode="support",mesure_fraiche=True,mouvement_demande=True,epaisseur_mm=None,evenement=evenement)
        with db:
            db.execute("UPDATE cycles SET resultat=? WHERE id=?",(json.dumps(result),evenement))
        return result
