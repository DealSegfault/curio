"""Raster contour extraction and SVG export; no hardware commands."""
from collections import defaultdict
from math import hypot
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np
from PIL import Image, ImageOps

MAX_SIDE = 900


def prepare(image):
    image = ImageOps.exif_transpose(image).convert("RGBA")
    canvas = Image.new("RGBA", image.size, "white")
    canvas.alpha_composite(image)
    image = canvas.convert("L")
    image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    return image


def trace_contours(image, threshold=145, invert=False, minimum_area=2):
    mask = np.asarray(image, dtype=np.uint8) < threshold
    if invert:
        mask = ~mask
    h, w = mask.shape
    p = np.pad(mask, 1, constant_values=False)
    adjacent = (p[:-2,1:-1], p[1:-1,2:], p[2:,1:-1], p[1:-1,:-2])
    direction = ((0,0,1,0),(1,0,1,1),(1,1,0,1),(0,1,0,0))
    graph = defaultdict(set)
    edge_count = 0
    for near, (ax,ay,bx,by) in zip(adjacent,direction):
        ys,xs = np.nonzero(mask & ~near)
        edge_count += len(xs)
        if edge_count > 220000:
            raise ValueError("Trop de détails. Simplifie l'image ou modifie le seuil.")
        for x,y in zip(xs.tolist(),ys.tolist()):
            graph[(x+ax,y+ay)].add((x+bx,y+by))
    paths = []
    while graph:
        a = next(iter(graph)); current=a; points=[a]; old_dir=None
        while current in graph:
            choices = graph[current]
            if old_dir is None or len(choices)==1:
                nxt=min(choices)
            else:
                dx,dy=old_dir
                # At a diagonal contact follow the right-hand boundary.
                order=[(-dy,dx),(dx,dy),(dy,-dx),(-dx,-dy)]
                nxt=min(choices,key=lambda q:order.index((q[0]-current[0],q[1]-current[1])))
            choices.remove(nxt)
            if not choices:del graph[current]
            old_dir=(nxt[0]-current[0],nxt[1]-current[1]); current=nxt;points.append(nxt)
            if current==a:break
        if points[-1]!=a or len(points)<5:continue
        ring=points[:-1]
        area=abs(sum(x1*y2-x2*y1 for (x1,y1),(x2,y2) in zip(points,points[1:])))/2
        if area<minimum_area:continue
        corners=[]
        for i,b in enumerate(ring):
            a0=ring[i-1]; c=ring[(i+1)%len(ring)]
            if (b[0]-a0[0])*(c[1]-b[1]) != (b[1]-a0[1])*(c[0]-b[0]):corners.append(b)
        if len(corners)>=3:paths.append(corners)
    return paths


def dimensions(image, width_mm):
    if not 1<=width_mm<=305:raise ValueError("Largeur : entre 1 et 305 mm.")
    w,h=image.size
    height=width_mm*h/w
    if height>305:raise ValueError("Le dessin dépasse les 305 mm du plateau.")
    return width_mm,height


def perimeter(paths, scale):
    return sum(hypot(b[0]-a[0], b[1]-a[1]) for path in paths
               for a,b in zip(path,path[1:]+path[:1])) * scale


def export_svg(filename, image, paths, width_mm):
    w,h=image.size
    width,height=dimensions(image,width_mm)
    root=ET.Element("svg",xmlns="http://www.w3.org/2000/svg",width=f"{width:.3f}mm",
                    height=f"{height:.3f}mm",viewBox=f"0 0 {w} {h}")
    group=ET.SubElement(root,"g",fill="none",stroke="black",**{"stroke-width":str(.1*w/width)})
    for points in paths:
        first,*rest=points
        data=f"M{first[0]},{first[1]} " + " ".join(f"L{x},{y}" for x,y in rest)+" Z"
        ET.SubElement(group,"path",d=data)
    ET.ElementTree(root).write(filename,encoding="utf-8",xml_declaration=True)

