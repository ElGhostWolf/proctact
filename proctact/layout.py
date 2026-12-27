"""Responsive one-column layouts: only the middle region expands/shrinks."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk

def flexible_column(parent, flexible, *, height=86):
    """Convert top-to-bottom packed sections to grid. Fixed controls have weight 0."""
    items=[(w,w.pack_info()) for w in parent.pack_slaves()]
    if flexible not in [w for w,_ in items]:
        raise ValueError('Flexible widget must be a direct packed child')
    # A Treeview's requested size depends on row count; a Frame wrapper with
    # propagation off gives that region an explicit small geometry request.
    if isinstance(flexible,(tk.Frame,ttk.Frame)):
        flexible.configure(width=1,height=height)
        flexible.pack_propagate(False)
    elif isinstance(flexible,ttk.Treeview):
        flexible.configure(height=2)
    elif isinstance(flexible,tk.Text):
        flexible.configure(width=1,height=3)
    for widget,_ in items:widget.pack_forget()
    parent.grid_columnconfigure(0,weight=1)
    for index,(widget,info) in enumerate(items):
        expanding=widget is flexible
        parent.grid_rowconfigure(index,weight=1 if expanding else 0,minsize=height if expanding else 0)
        sticky='nsew' if expanding else 'ew' if info.get('fill') in ('x','both') else info.get('anchor','w')
        if sticky=='center':sticky=''
        widget.grid(row=index,column=0,sticky=sticky,padx=info.get('padx',0),pady=info.get('pady',0),
                    ipadx=info.get('ipadx',0),ipady=info.get('ipady',0))
    return flexible

def fit_main(root, header, pages, body_pad=(24,18)):
    """Measure actual Tk requested pixels at the current DPI, across all pages."""
    root.update_idletasks()
    pad_x,pad_y=body_pad
    width=max(940,header.winfo_reqwidth()+8,max(p.winfo_reqwidth() for p in pages)+2*pad_x+8)
    height=max(700,header.winfo_reqheight()+max(p.winfo_reqheight() for p in pages)+2*pad_y+8)
    root.minsize(width,height)
    # Respect current user size when rebuilding language. The requested size is
    # client-area geometry, so the OS enforces the minimum on resize.
    if root.wm_state()=='normal':
        root.geometry(f'{max(root.winfo_width(),width,1090)}x{max(root.winfo_height(),height,820)}')
    return width,height

def fit_dialog(dialog, frame, parent, preferred=(840,690)):
    """Keep Save/Cancel visible at the measured minimum; center on the parent."""
    dialog.update_idletasks()
    width=max(700,frame.winfo_reqwidth()+8)
    height=frame.winfo_reqheight()+8
    dialog.minsize(width,height)
    w=max(width,preferred[0]);h=max(height,preferred[1])
    x=max(0,min(parent.winfo_rootx()+(parent.winfo_width()-w)//2,dialog.winfo_screenwidth()-w))
    y=max(0,min(parent.winfo_rooty()+(parent.winfo_height()-h)//2,dialog.winfo_screenheight()-h-50))
    dialog.geometry(f'{w}x{h}+{x}+{y}')
    return width,height
