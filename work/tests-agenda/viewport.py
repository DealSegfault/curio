"""Viewport only. Never alters the stored drawing, placement or export."""
import tkinter as tk
from tkinter import ttk
from PIL import Image,ImageTk

class Viewport:
    def __init__(self,canvas,redraw,toolbar):
        self.canvas=canvas;self.redraw=redraw;self.zoom=1.;self.panx=0.;self.pany=0.;self.drag=None;self.label=tk.StringVar(master=canvas,value='100 %')
        canvas.viewport=self
        ttk.Button(toolbar,text='Zoom −',width=7,command=lambda:self.change(1/1.4)).pack(side='left',padx=2)
        ttk.Button(toolbar,text='Zoom +',width=7,command=lambda:self.change(1.4)).pack(side='left',padx=2)
        ttk.Button(toolbar,text='Ajuster',width=8,command=self.reset).pack(side='left',padx=2)
        ttk.Button(toolbar,text='×40',width=4,command=lambda:self.change(40/self.zoom)).pack(side='left',padx=2)
        ttk.Label(toolbar,textvariable=self.label,width=7).pack(side='left',padx=3)
        canvas.bind('<MouseWheel>',self.wheel);canvas.bind('<Button-4>',lambda e:self.change(1.2,e.x,e.y));canvas.bind('<Button-5>',lambda e:self.change(1/1.2,e.x,e.y))
        canvas.bind('<ButtonPress-1>',self.press);canvas.bind('<B1-Motion>',self.move);canvas.bind('<ButtonRelease-1>',self.release)
    def dimensions(self):return max(10,self.canvas.winfo_width()),max(10,self.canvas.winfo_height())
    def change(self,factor,x=None,y=None):
        w,h=self.dimensions();cx=w/2;cy=h/2;x=cx if x is None else x;y=cy if y is None else y
        old=self.zoom;new=min(40.,max(.5,old*factor));ratio=new/old
        self.panx=x-cx-(x-cx-self.panx)*ratio;self.pany=y-cy-(y-cy-self.pany)*ratio;self.zoom=new
        self.label.set(f'{new*100:.0f} %');self.redraw()
        return 'break'
    def reset(self,redraw=True):
        self.zoom=1.;self.panx=self.pany=0.;self.label.set('100 %')
        if redraw:self.redraw()
    def wheel(self,event):return self.change(1.2 if event.delta>0 else 1/1.2,event.x,event.y)
    def press(self,event):self.drag=(event.x,event.y);self.canvas.configure(cursor='fleur')
    def move(self,event):
        if self.drag is None:return
        x,y=self.drag;self.panx+=event.x-x;self.pany+=event.y-y;self.drag=(event.x,event.y);self.redraw()
    def release(self,event):self.drag=None;self.canvas.configure(cursor='')
    def point(self,x,y,w,h):
        return w/2+(x-w/2)*self.zoom+self.panx,h/2+(y-h/2)*self.zoom+self.pany
    def image(self,source):
        # Render only the visible viewport, never allocate an 8x full bitmap.
        w,h=self.dimensions();im=source.convert('RGBA');bg=Image.new('RGBA',im.size,'white');bg.alpha_composite(im);im=bg.convert('RGB')
        scale=max(.001,min(max(1,w-16)/im.width,max(1,h-16)/im.height))*self.zoom
        left=(w-im.width*scale)/2+self.panx;top=(h-im.height*scale)/2+self.pany
        visible=im.transform((w,h),Image.Transform.AFFINE,(1/scale,0,-left/scale,0,1/scale,-top/scale),resample=Image.Resampling.BICUBIC,fillcolor='#e9efee')
        photo=ImageTk.PhotoImage(visible,master=self.canvas);self.canvas.create_image(0,0,image=photo,anchor='nw');return photo