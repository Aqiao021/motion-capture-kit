"""Windows OpenGL 1.1 viewport for the Studio editor. No external display server."""
import ctypes as C
import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import numpy as np
from scipy.spatial.transform import Rotation as R
from mesh_edit import Clip


class Format(C.Structure):
    _fields_ = [("size",C.c_ushort),("version",C.c_ushort),("flags",C.c_uint),
                ("pixel",C.c_ubyte),("color",C.c_ubyte),("unused",C.c_ubyte*13),
                ("depth",C.c_ubyte),("tail",C.c_ubyte*16)]


class Surface:
    def __init__(self,widget):
        u,g = C.windll.user32,C.windll.gdi32
        self.gl = gl = C.windll.opengl32
        self.hwnd = C.c_void_p(widget.winfo_id())
        u.GetDC.restype = gl.wglCreateContext.restype = C.c_void_p
        self.dc = C.c_void_p(u.GetDC(self.hwnd))
        p = Format(C.sizeof(Format),1,0x25,0,32)
        p.depth = 24
        fmt = g.ChoosePixelFormat(self.dc,C.byref(p))
        if not fmt or not g.SetPixelFormat(self.dc,fmt,C.byref(p)):
            raise RuntimeError("无法建立 OpenGL 像素格式")
        self.ctx = C.c_void_p(gl.wglCreateContext(self.dc))
        self.use()
        gl.glEnableClientState(0x8074)
        gl.glEnable(0x0B71)
        gl.glEnable(0x0B50)
        gl.glEnable(0x4000)
        gl.glEnable(0x0B57)
        gl.glEnable(0x0BA1)
        gl.glLightfv(0x4000,0x1203,(C.c_float*4)(-.35,.67,.84,0))
        gl.glLightModelfv(0x0B53,(C.c_float*4)(.36,.36,.4,1))
        gl.glLightModeli(0x0B52,1)
        gl.glClearColor(*(C.c_float(v) for v in (.055,.091,.135,1)))

    def use(self):
        if not self.ctx or not self.gl.wglMakeCurrent(self.dc,self.ctx):
            raise RuntimeError("无法启动 OpenGL，请检查显卡驱动")

    def close(self):
        self.gl.wglMakeCurrent(None,None)
        self.gl.wglDeleteContext(self.ctx)
        C.windll.user32.ReleaseDC(self.hwnd,self.dc)

    def draw(self,view,w,h,clip,m,project,handles):
        gl = self.gl
        gl.glViewport(view*w,0,w,h)
        gl.glEnable(0x0B71)
        gl.glEnable(0x0B50)
        gl.glEnableClientState(0x8075)
        for pos,faces,color in clip.geometry(m):
            vertices = project(pos)
            vertices[:,2] *= -1
            vertices = np.ascontiguousarray(vertices,dtype='f')
            tri = vertices[faces]
            normal = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            normals = np.column_stack([np.bincount(faces.ravel(),np.repeat(x,3),
                         minlength=len(pos)) for x in normal.T]).astype('f')
            normals[:,2] *= -1
            normals *= np.where(normals[:,2:]<0,-1.,1.)
            indices = np.ascontiguousarray(faces,dtype=np.uint32)
            gl.glColor3f(*(C.c_float(x/255) for x in color))
            gl.glVertexPointer(3,0x1406,0,C.c_void_p(vertices.ctypes.data))
            gl.glNormalPointer(0x1406,0,C.c_void_p(normals.ctypes.data))
            gl.glDrawElements(4,indices.size,0x1405,C.c_void_p(indices.ctypes.data))
        gl.glDisableClientState(0x8075)
        gl.glDisable(0x0B50)
        gl.glDisable(0x0B71)
        if handles:
            gl.glPointSize(C.c_float(8))
            gl.glColor3ub(255,186,62)
            gl.glBegin(0)
            for x,y,z in project(m[list(handles),:3,3]):
                gl.glVertex2f(C.c_float(x),C.c_float(y))
            gl.glEnd()


class MeshWindow(tk.Toplevel):
    def __init__(self,root,path,fps=30,frame=0):
        clip = Clip(path,fps)
        super().__init__(root)
        self.clip = clip
        self.title("动捕工作台   /   "+Path(path).name)
        self.geometry("1060x680")
        self.playing = False
        self.angle = np.array([1.37,.13] if len(clip.skins)>1 else [0.,0.])
        self.zoom = 1.
        self.radius = tk.IntVar(value=4)
        self.visible = tk.BooleanVar(value=True)
        bar = ttk.Frame(self,padding=8)
        bar.pack(fill="x")
        for title,fn in [("播放 / 暂停",self.toggle),("撤销",self.undo),("保存修正 GLB",self.save)]:
            ttk.Button(bar,text=title,command=fn).pack(side="left",padx=3)
        ttk.Label(bar,text="  过渡半径（帧）").pack(side="left")
        ttk.Combobox(bar,values=[0,2,4,8,12],textvariable=self.radius,
                     width=4,state="readonly").pack(side="left")
        ttk.Checkbutton(bar,text="关节点",variable=self.visible,command=self.draw).pack(side="left")
        self.info = ttk.Label(bar)
        self.info.pack(side="right")
        ttk.Label(self,text="原始动作",anchor="center").place(relx=.25,y=50,anchor="n")
        ttk.Label(self,text="修正预览   ·   拖动金色关节",anchor="center").place(relx=.75,y=50,anchor="n")
        self.slider = ttk.Scale(self,from_=0,to=max(1,clip.count-1),command=self.draw)
        self.slider.pack(side="bottom",fill="x",padx=14,pady=9)
        ttk.Label(self,text="拖动空白处旋转视角   /   滚轮缩放   /   拖动手腕、脚踝、肘、膝或头部   /   保存仅影响 GLB 副本").pack(side="bottom")
        self.panel = p = tk.Frame(self,bg="#0e1722")
        p.pack(fill="both",expand=True,pady=(30,6))
        self.update_idletasks()
        try:
            self.surface = Surface(p)
        except Exception:
            self.destroy()
            raise
        self.protocol("WM_DELETE_WINDOW",self.close)
        p.bind("<Configure>",self.draw)
        p.bind("<Expose>",self.draw)
        p.bind("<ButtonPress-1>",self.press)
        p.bind("<B1-Motion>",self.move)
        p.bind("<MouseWheel>",self.wheel)
        self.bind("<space>",lambda _:self.toggle())
        self.bind("<Control-z>",lambda _:self.undo())
        self.slider.set(frame)
        self.draw()

    def close(self):
        self.playing = False
        self.surface.close()
        self.destroy()

    def undo(self):
        if self.clip.undo:
            self.clip.edits = self.clip.undo.pop()
            self.draw()

    def toggle(self):
        self.playing = not self.playing
        if self.playing:
            self.start = time.monotonic()-self.f/self.clip.fps
            self.tick()

    def tick(self):
        if self.playing:
            self.slider.set(round((time.monotonic()-self.start)*self.clip.fps)%self.clip.count)
            self.after(12,self.tick)

    def wheel(self,e):
        self.zoom = np.clip(self.zoom*1.15**np.sign(e.delta),.3,6)
        self.draw()

    def press(self,e):
        self.playing = False
        self.mouse = np.array([e.x,e.y])
        self.joint = None
        if self.visible.get() and self.hits and e.x>=self.w:
            j = min(self.hits,key=lambda k:np.linalg.norm(self.hits[k]-self.mouse))
            if np.linalg.norm(self.hits[j]-self.mouse)<13:
                self.joint = j
                self.clip.begin()
                self.initial = self.m[j,:3,3].copy()
                self.drag_frame = self.f

    def move(self,e):
        diff = np.array([e.x,e.y])-self.mouse
        if self.joint is None:
            self.angle += diff*.01
            self.mouse += diff
        else:
            offset = self.rotation.inv().apply([diff[0],-diff[1],0])/self.scale
            try:
                self.clip.drag(self.joint,self.drag_frame,self.initial+offset,self.radius.get())
            except ValueError as exc:
                self.joint = None
                messagebox.showwarning("关节修正",str(exc),parent=self)
        self.draw()

    def draw(self,*_):
        if not hasattr(self,"surface"):
            return
        c = self.clip
        self.f = f = min(c.count-1,round(self.slider.get()))
        self.info.config(text=f"{f+1} / {c.count}    已改 {len(set(k[1] for k in c.edits))} 帧")
        self.w = w = max(2,self.panel.winfo_width()//2)
        h = max(2,self.panel.winfo_height())
        orig = c.pose(f,True)
        self.m = c.pose(f) if c.edits else orig
        joints = [k for j,_ in c.skins for k in j]
        body = orig[joints,:3,3]
        center = (body.min(0)+body.max(0))*.5
        self.rotation = R.from_euler("xy",self.angle[::-1])
        if not hasattr(self,"extent"):
            self.extent = np.maximum(np.ptp(self.rotation.apply(body-center),axis=0)[:2],.001)
        self.scale = min(w/self.extent[0],h/self.extent[1])*.71*self.zoom
        def project(v):
            return self.rotation.apply(v-center)*self.scale*[2/w,2/h,1/max(w,h)/6]
        self.hits = {j:project(self.m[j,:3,3])[:2]*[w/2,-h/2]+[w*1.5,h/2] for j in c.handles}
        surface = self.surface
        surface.use()
        surface.gl.glClear(0x4100)
        surface.draw(0,w,h,c,orig,project,None)
        surface.draw(1,w,h,c,self.m,project,c.handles if self.visible.get() else None)
        C.windll.gdi32.SwapBuffers(surface.dc)

    def save(self):
        path = filedialog.asksaveasfilename(parent=self,defaultextension=".glb",
            initialfile=self.clip.path.stem+"-edit.glb",filetypes=[("动画副本","*.glb")])
        if path:
            try:
                self.clip.save(path)
                self.info.config(text="已保存 "+Path(path).name)
            except Exception as exc:
                messagebox.showerror("保存失败",str(exc),parent=self)
