"""Contrôle hors ligne de la piste de levage Curio 2. Aucun accès USB."""
from pathlib import Path
import hashlib
from fw_curio import load,md
load('mechanics')
from fw_curio import b,base

def inspect():
    if hashlib.sha256(b).hexdigest().upper()!='927B0759CA4762F936F4D995F21BCC64EBBA7FA61AC6F70927E510383B10F07D':
        raise ValueError('Firmware non reconnu')
    report=Path('work/hauteur-rea/levage.json').read_text('utf8')
    if 'PCode_command.TQ' not in report or 'pen_up_height' not in report:
        raise ValueError('Résultat REA absent')
    edges={0x13548:0x13f1a,0x13556:0x137b6,0xb8fc:0x1396c,
           0xc0a4:0x13d9a,0xbde2:0x1396c,0x1303e:0x13d9a,
           0x13042:0x14a8e,0x13328:0x13d9a,0x1336a:0x10166}
    for offset,dest in edges.items():
        op=next(md.disasm(b[offset:offset+4],base+offset))
        if (op.mnemonic,op.op_str)!=('bl','#'+hex(0x1a000000+dest)):
            raise ValueError(hex(base+offset))
    print(len(edges),'appels vérifiés, relevage isolé en mode normal non qualifié')
if __name__=='__main__':inspect()

