"""Local lettering to outline SVG. No machine driver imports or access."""
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
import math,subprocess,os
from PIL import Image,ImageDraw,ImageChops,ImageFont
from sources import load_file

INKSCAPE=Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'Inkscape/bin/inkscape.com'
FONTS={'Vivaldi':'VIVALDII.TTF','French Script MT':'FRSCRIPT.TTF','Gabriola':'Gabriola.ttf','Stencil':'STENCIL.TTF','Arial':'arial.ttf','Arial gras':'arialbd.ttf','Calibri':'calibri.ttf','Times New Roman':'times.ttf','Consolas':'consola.ttf'}
SVG='http://www.w3.org/2000/svg'

def installed_fonts():
    folder=Path(os.environ.get('WINDIR',r'C:\Windows'))/'Fonts'
    return [name for name,file in FONTS.items() if (folder/file).is_file()]

def font_paths(text,name,height,angle=0,stencil=True):
    text=text.strip()
    if not text or len(text)>80 or '\n' in text or any(ord(c)<32 for c in text):raise ValueError('Saisir une ligne de 1 à 80 caractères.')
    if not(math.isfinite(height) and 2<=height<=250 and math.isfinite(angle) and abs(angle)<=360):raise ValueError('Hauteur 2–250 mm ; angle entre −360 et 360°.')
    if stencil:name='Stencil'
    if name not in installed_fonts():raise ValueError('La police choisie n’est pas installée.')
    if stencil:text=text.upper()
    if stencil and any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZÀÂÄÆÇÉÈÊËÎÏÔÖŒÙÛÜŸ0123456789 -_.:/!?'’" for c in text):
        raise ValueError('Mode pochoir : lettres latines, chiffres, accents français et ponctuation simple.')
    font=ImageFont.truetype(str(Path(os.environ.get('WINDIR',r'C:\Windows'))/'Fonts'/FONTS[name]),100)
    unknown=bytes(font.getmask(chr(0x10ffff)))
    if any(bytes(font.getmask(c))==unknown for c in set(text) if c!=' '):raise ValueError('La police ne contient pas tous les caractères demandés.')
    with TemporaryDirectory(prefix='atelier-lettrage-') as tmp:
        src=Path(tmp)/'texte.svg';dst=Path(tmp)/'chemins.svg'
        root=ET.Element('svg',xmlns=SVG,width='6000mm',height='400mm',viewBox='0 0 6000 400')
        family='Arial' if name=='Arial gras' else name
        node=ET.SubElement(root,'text',x='5',y='300',attrib={'font-family':family,'font-size':'200','font-weight':'bold' if name=='Arial gras' else 'normal','fill':'#000000'})
        node.text=text;ET.ElementTree(root).write(src,encoding='utf-8',xml_declaration=True)
        cmd=[str(INKSCAPE),str(src),'--export-type=svg','--export-filename='+str(dst),'--actions=select-all;object-to-path;export-do']
        result=subprocess.run(cmd,capture_output=True,timeout=25,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode or not dst.is_file():raise RuntimeError('Inkscape n’a pas converti le texte.')
        paths=[p for _,group in load_file(dst) for p in group if len(p)>=4]
    if not paths or any(p[0]!=p[-1] for p in paths):raise ValueError('La conversion n’a pas produit uniquement des contours fermés.')
    xs,ys=zip(*(q for p in paths for q in p));h=max(ys)-min(ys)
    if h<=0:raise ValueError('Texte vide.')
    scale=height/h;dx=min(xs);dy=min(ys);a=math.radians(angle);co=math.cos(a);si=math.sin(a)
    out=[]
    for p in paths:
        line=[]
        for x,y in p:
            x=(x-dx)*scale;y=(y-dy)*scale;line.append((x*co-y*si,x*si+y*co))
        out.append(line)
    x,y=zip(*(q for p in out for q in p));mnx,mny=min(x),min(y);out=[[(x-mnx,y-mny) for x,y in p] for p in out]
    w=max(x)-mnx;h=max(y)-mny
    if w>305 or h>305:raise ValueError(f'Texte trop grand : {w:.1f} × {h:.1f} mm (plateau 305 × 305 mm). Réduire la hauteur.')
    return out,dict(text=text,font=name,height_mm=height,angle=angle,width=w,height=h,stencil=stencil)

def preview(paths,info):
    """Even-odd raster: detect enclosed white islands, never claim physical guarantees."""
    w,h=info['width'],info['height'];scale=max(.1,min(30.,1800/max(w,h,.01)));pad=7;size=(max(15,round(w*scale)+2*pad+1),max(15,round(h*scale)+2*pad+1))
    mask=Image.new('1',size,0)
    for p in paths:
        layer=Image.new('1',size,0);ImageDraw.Draw(layer).polygon([(round(x*scale)+pad,round(y*scale)+pad) for x,y in p],fill=1)
        mask=ImageChops.logical_xor(mask,layer)
    flood=mask.convert('L');ImageDraw.floodfill(flood,(0,0),128)
    # Interior white (uncut) pixels not connected to the outside.
    holes=sum(1 for v in flood.getdata() if v==0)
    # Display cutout area red, remaining stencil white, disconnected material orange.
    out=Image.new('RGB',size,'white')
    out.putdata([(238,120,37) if v==0 else (46,65,66) if v==255 else (255,255,255) for v in flood.getdata()])
    return out,holes

def create(text,font,height,angle=0,stencil=True):
    paths,info=font_paths(text,font,height,angle,stencil)
    image,holes=preview(paths,info);info['island_pixels']=holes
    if stencil and holes:raise ValueError('Contreforme isolée détectée : modifier le texte/la taille ou choisir une autre méthode de pontage. Export pochoir bloqué.')
    return dict(paths=paths,info=info,preview=image)

def export_svg(result,destination):
    info=result['info'];p=result['paths']
    if info['stencil'] and info['island_pixels']:raise ValueError('Contreforme isolée détectée.')
    # Actual cut geometry as closed outline paths, independent of installed font.
    # Margin is added here solely to make the file visible in standard SVG viewers.
    w,h=info['width'],info['height'];border=.5
    root=ET.Element('svg',xmlns=SVG,width=f'{w+2*border:.4f}mm',height=f'{h+2*border:.4f}mm',viewBox=f'{-border} {-border} {w+2*border:.4f} {h+2*border:.4f}')
    desc=ET.SubElement(root,'desc');desc.text='Lettrage exporté pour préparation de pochoir ; pas de commande machine. Vérifier les ponts sur une chute.'
    group=ET.SubElement(root,'g',fill='none',stroke='black',attrib={'stroke-width':'0.05','stroke-linejoin':'round'})
    for path in p:
        ET.SubElement(group,'path',d='M '+' L '.join(f'{x:.5f},{y:.5f}' for x,y in path[:-1])+' Z')
    ET.ElementTree(root).write(destination,encoding='utf-8',xml_declaration=True)
