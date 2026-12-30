"""Small original synthetic image for a repeatable, tool-free hardware test."""
from PIL import Image, ImageDraw
from vector import prepare, trace_contours


def reference():
    image=Image.new("L",(40,40),255)
    ImageDraw.Draw(image).rectangle((8,12,31,27),fill=0)
    return image


def reference_job():
    image=prepare(reference())
    paths=trace_contours(image,145,False,2)
    # 0.3 mm per pixel; add a 3 mm offset. Remains inside the initial 20x20mm.
    units=[[(60+6*x,60+6*y) for x,y in path] for path in paths]
    return image,paths,units
