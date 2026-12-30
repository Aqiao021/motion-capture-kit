"""Local desktop controls, plus a scrubber for the actual BVH output."""
import os
from pathlib import Path
import queue
import shutil
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import numpy as np
from scipy.spatial.transform import Rotation

from capture import HERE, extract
from skeleton import BONES, RIG, forward
from fingers import EXTENDED


def find_blender():
    exe = shutil.which("blender")
    if exe:
        return exe
    roots = [Path(os.getenv("ProgramFiles","C:/Program Files"))/"Blender Foundation",
             Path(HERE.anchor)/"blender"]
    for root in roots:
        for path in sorted(root.glob("*/blender.exe"),reverse=True):
            if path.is_file():
                return str(path)
    return ""


def preview(path):
    data = path.read_text(encoding="ascii").split("Frame Time: ")[1].splitlines()
    rows = np.loadtxt(data[1:])
    rig = EXTENDED if rows.shape[1]==3+3*len(EXTENDED) else RIG
    rotations = {name:Rotation.from_euler("ZXY",rows[:,3+3*i:6+3*i],degrees=True)
                 for i,name in enumerate(rig)}
    return forward(rows[:,:3],rotations,rig)


class Studio:
    def __init__(self,root):
        self.root = root
        root.title("动作提取器  ·  Game Production Kit")
        root.minsize(760,610)
        root.geometry("930x670")
        root.columnconfigure(1,weight=1)
        root.rowconfigure(0,weight=1)
        self.events = queue.Queue()
        self.playing = self.busy = False
        self.points = self.folder = None
        self.video = tk.StringVar()
        self.blender = tk.StringVar(value=find_blender())
        self.target = tk.StringVar()
        self.fingers = tk.BooleanVar()
        self.combat = tk.BooleanVar()
        self.lock = tk.BooleanVar(value=True)
        self.output = tk.StringVar(value=str(HERE/"output"))
        self.fps = tk.IntVar(value=30)
        self.smooth = tk.DoubleVar(value=1)
        self.travel = tk.BooleanVar()
        self.status = tk.StringVar(value="请选取单人全身视频，尽量固定机位。")
        self.side = tk.BooleanVar()
        self.frameno = tk.StringVar(value="未导出")
        left = ttk.Frame(root,padding=22)
        left.grid(row=0,column=0,sticky="ns")
        ttk.Label(left,text="视频动作提取",font=("Microsoft YaHei",17,"bold")).pack(anchor="w")
        ttk.Label(left,text="本地处理  /  21 或 51 骨骼  /  BVH · FBX").pack(anchor="w",pady=(3,5))
        for title,var in [("视频文件",self.video),("保存位置",self.output),
                          ("Blender 程序（可选，另存工程和 FBX）",self.blender),
                          ("目标角色（可选，已绑定的 GLB 或 FBX）",self.target)]:
            ttk.Label(left,text=title).pack(anchor="w",pady=(10,3))
            row = ttk.Frame(left)
            row.pack(fill="x")
            ttk.Entry(row,textvariable=var,width=32).pack(side="left",expand=True,fill="x")
            ttk.Button(row,text="浏览",width=6,command=lambda v=var:self.choose(v)).pack(side="right")
        row = ttk.Frame(left)
        row.pack(fill="x",pady=(16,8))
        ttk.Label(row,text="输出帧率").pack(side="left")
        ttk.Combobox(row,textvariable=self.fps,width=5,state="readonly",
                     values=(24,25,30,50,60)).pack(side="left",padx=(8,18))
        ttk.Label(row,text="平滑").pack(side="left")
        ttk.Combobox(row,textvariable=self.smooth,width=5,state="readonly",
                     values=(0,0.5,1,1.5,2,3)).pack(side="left",padx=8)
        ttk.Checkbutton(left,text="保留画面横移（默认原地，保留上下起伏）",
                        variable=self.travel).pack(anchor="w",pady=6)
        tools = ttk.Frame(left)
        tools.pack(fill="x")
        for title,var in [("脚底防滑",self.lock),("手指追踪",self.fingers),("快速打斗",self.combat)]:
            ttk.Checkbutton(tools,text=title,variable=var).pack(side="left",padx=(0,9))
        self.run = ttk.Button(left,text="提取动作",command=self.start)
        self.run.pack(fill="x",ipady=6,pady=(10,4))
        self.open = ttk.Button(left,text="打开本次输出文件夹",state="disabled",
                               command=lambda:os.startfile(str(self.folder)))
        self.open.pack(fill="x")
        ttk.Label(left,textvariable=self.status,wraplength=300).pack(anchor="w",pady=10)
        right = ttk.Frame(root,padding=(0,22,22,22))
        right.grid(row=0,column=1,sticky="nsew")
        bar = ttk.Frame(right)
        bar.pack(fill="x",side="bottom",pady=(10,0))
        self.play = ttk.Button(bar,text="播放",width=7,command=self.toggle,state="disabled")
        self.play.pack(side="left")
        ttk.Checkbutton(bar,text="侧视",variable=self.side,command=self.draw).pack(side="right")
        ttk.Label(bar,textvariable=self.frameno,width=13,anchor="center").pack(side="right")
        self.slider = ttk.Scale(bar,from_=0,to=1,command=self.draw)
        self.slider.pack(fill="x",expand=True,padx=8)
        self.canvas = tk.Canvas(right,bg="#12232e",highlightthickness=0)
        self.canvas.pack(fill="both",expand=True)
        self.canvas.bind("<Configure>",self.draw)
        self.root.after(100,self.poll)
        self.root.protocol("WM_DELETE_WINDOW",self.close)

    def close(self):
        if self.busy:
            messagebox.showinfo("动作提取","请等待当前文件处理完毕。")
        else:
            self.root.destroy()

    def choose(self,var):
        if var is self.output:
            name = filedialog.askdirectory()
        elif var is self.video:
            name = filedialog.askopenfilename(filetypes=[("视频","*.mp4 *.mov *.mkv *.avi *.webm *.m4v")])
        elif var is self.target:
            name = filedialog.askopenfilename(filetypes=[("已绑定角色","*.glb *.fbx")])
        else:
            name = filedialog.askopenfilename(filetypes=[("Blender","blender.exe")])
        if name:
            var.set(name)

    def start(self):
        if not Path(self.video.get()).is_file() or not self.output.get().strip():
            return messagebox.showwarning("缺少输入","请先选择视频文件和输出目录。")
        if self.blender.get() and not Path(self.blender.get()).is_file():
            return messagebox.showwarning("未找到 Blender","请选择 blender.exe，或清空此栏只导出 BVH。")
        args = (self.video.get(),self.output.get(),self.fps.get(),self.smooth.get(),
                self.travel.get(),self.blender.get())
        options = dict(foot_lock=self.lock.get(),fingers=self.fingers.get(),
                       combat=self.combat.get(),target=self.target.get())
        self.busy = True
        if self.playing:
            self.toggle()
        self.points = None
        self.draw()
        self.frameno.set("处理中")
        self.play.configure(state="disabled",text="播放")
        self.run.configure(state="disabled")
        self.open.configure(state="disabled")

        def worker():
            try:
                folder,report = extract(*args,**options,progress=lambda s:self.events.put(("status",s)))
                self.events.put(("done",(folder,report,preview(folder/"motion.bvh"))))
            except Exception as error:
                self.events.put(("error",str(error)))

        threading.Thread(target=worker,daemon=True).start()

    def poll(self):
        while not self.events.empty():
            kind,value = self.events.get_nowait()
            if kind=="status":
                self.status.set(value)
                continue
            self.busy = False
            self.run.configure(state="normal")
            if kind=="error":
                self.frameno.set("未导出")
                self.status.set("提取失败，请检查输入和模型文件。")
                messagebox.showerror("提取失败",value)
                continue
            self.folder,report,self.points = value
            self.count = report["frames"]
            self.rate = report["fps"]
            coords = np.stack(list(self.points.values()))
            self.limits = (coords.min(axis=(0,1)),coords.max(axis=(0,1)))
            self.slider.configure(to=self.count-1)
            self.slider.set(0)
            self.open.configure(state="normal")
            self.play.configure(state="normal")
            n = len(report["interpolated_by_landmark"])
            msg = f"源骨架 {len(self.points)} 骨 · {n} 个关节点有补帧 · {len(report.get('contacts',[]))} 段锁脚"
            if "hand_frames" in report:
                counts = report["hand_frames"]
                msg += f"\n手部有效帧  左 {counts['Left']}  右 {counts['Right']}"
                if len(self.points)==21:
                    msg += "（不足，已保留身体）"
            if (self.folder/"character.blend").is_file():
                msg += "\n角色动画已输出至 character.blend"
            if report.get("combat") and report["source_fps"]<30:
                msg += "\n原片不足 30 fps，快速挥击建议用 60 fps 拍摄。"
            self.status.set(msg)
            self.draw()
        self.root.after(100,self.poll)

    def toggle(self):
        self.playing = not self.playing
        self.play.configure(text="暂停" if self.playing else "播放")
        if self.playing:
            self.tick()
        else:
            self.root.after_cancel(self.timer)

    def tick(self):
        if self.playing:
            self.slider.set((round(self.slider.get())+1)%self.count)
            self.timer = self.root.after(round(1000/self.rate),self.tick)

    def draw(self,*_):
        c = self.canvas
        c.delete("all")
        w,h = c.winfo_width(),c.winfo_height()
        if self.points is None:
            c.create_text(w/2,h/2,text="提取完成后，可在此逐帧查看骨架",fill="#aec8d5")
            return
        i = round(self.slider.get())
        self.frameno.set(f"{i+1} / {self.count}")
        axis = 2 if self.side.get() else 0
        lo,hi = (bound[[axis,1]] for bound in self.limits)
        lo[1] = min(0,lo[1])
        scale = min(w/(hi[0]-lo[0]+.35),h/(hi[1]-lo[1]+.35))
        center = (lo+hi)*.5
        xy = {k: (np.array([w/2,h/2])+(v[i,[axis,1]]-center)*[scale,-scale]).tolist()
              for k,v in self.points.items()}
        ground = h/2+center[1]*scale
        c.create_line(15,ground,w-15,ground,fill="#416070")
        rig = EXTENDED if len(self.points)>len(BONES) else RIG
        for bone,(parent,*_) in rig.items():
            x,y = xy[bone]
            color = "#61decf" if bone.startswith("Left") else "#ffac77" if bone.startswith("Right") else "#e7f1f5"
            if parent:
                c.create_line(*xy[parent],x,y,width=4 if bone in RIG else 1,fill=color)
            r = max(4,scale*.073) if bone=="Head" else (4 if bone in RIG else 1)
            c.create_oval(x-r,y-r,x+r,y+r,fill=color,outline="")
        c.create_text(16,18,text="左侧",anchor="w",fill="#61decf")
        c.create_text(64,18,text="右侧",anchor="w",fill="#ffac77")


if __name__=="__main__":
    window = tk.Tk()
    Studio(window)
    window.mainloop()
