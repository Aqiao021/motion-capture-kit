"""Local rig inspection, correction and source-video review for Studio."""
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import av
import numpy as np

from fingers import EXTENDED
from skeleton import RIG
from rigmap import resolve_map, hierarchy_errors, REQUIRED


def inspect_model(blender, model):
    with TemporaryDirectory() as tmp:
        report = Path(tmp)/"bones.json"
        cmd = [blender,"-b","--factory-startup","--disable-autoexec","--python-exit-code","1",
               "--python",str(Path(__file__).with_name("scan_rig.py").resolve()),"--",
               str(Path(model).resolve()),str(report)]
        result = subprocess.run(cmd,timeout=120)
        if result.returncode or not report.exists():
            err = report.with_suffix(".txt")
            raise ValueError(err.read_text(encoding="utf8") if err.exists() else "无法读取模型，请检查 Blender 和文件格式")
        return json.loads(report.read_text(encoding="utf8"))


def validate(bones, edits, rig):
    if not isinstance(edits,dict) or set(edits)-set(EXTENDED) or not all(isinstance(v,str) for v in edits.values()):
        raise ValueError("请使用本工作台保存的骨骼配置")
    mapping = resolve_map(rig,bones,edits)
    errors = hierarchy_errors(mapping,{k:v[0] for k,v in rig.items()},bones)
    return mapping, REQUIRED-set(mapping), errors


class Editor(tk.Toplevel):
    def __init__(self, parent, bones, edits, fingers, apply):
        super().__init__(parent)
        self.title("骨骼匹配  ·  双击或选择一行进行改配")
        self.geometry("740x590")
        self.transient(parent)
        self.grab_set()
        self.rig = EXTENDED if fingers else RIG
        self.bones,self.edits,self.apply = bones,dict(edits),apply
        self.status = tk.StringVar()
        ttk.Label(self,textvariable=self.status,padding=12).pack(anchor="w")
        footer = ttk.Frame(self,padding=10)
        footer.pack(fill="x",side="bottom")
        self.ok = ttk.Button(footer,text="应用到当前角色",command=self.finish)
        self.ok.pack(side="right")
        for title,action in [("全部自动",self.reset),("读入配置",self.load),("保存配置",self.save)]:
            ttk.Button(footer,text=title,command=action).pack(side="left",padx=3)
        row = ttk.Frame(self,padding=10)
        row.pack(fill="x",side="bottom")
        self.choice = ttk.Combobox(row,values=["〈自动〉","〈跳过〉"]+sorted(bones),state="readonly")
        self.choice.pack(side="right",fill="x",expand=True)
        self.label = ttk.Label(row,width=25)
        self.label.pack(side="left")
        self.choice.bind("<<ComboboxSelected>>",self.modify)
        table = self.table = ttk.Treeview(self,columns=("src","dst","result"),show="headings",selectmode="browse")
        scroll = ttk.Scrollbar(self,command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y")
        table.pack(fill="both",expand=True,padx=10)
        for k,label,w in zip(table["columns"],["动作骨骼  * 必需","角色骨骼","检查结果"],[180,265,220]):
            table.heading(k,text=label)
            table.column(k,width=w)
        table.tag_configure("error",foreground="#bb3636")
        for k in self.rig:
            table.insert("","end",iid=k)
        table.bind("<<TreeviewSelect>>",self.select)
        self.refresh()
        table.selection_set("Hips")

    def select(self,*_):
        if self.table.selection():
            k = self.table.selection()[0]
            self.label.config(text=k)
            self.choice.set(self.edits.get(k,"〈自动〉") or "〈跳过〉")

    def modify(self,*_):
        k = self.table.selection()[0]
        edits = self.edits.copy()
        i = self.choice.current()
        if i==0:
            edits.pop(k,None)
        else:
            edits[k] = "" if i==1 else self.choice.get()
        self.refresh(edits)

    def refresh(self,edits=None):
        edits = self.edits if edits is None else edits
        try:
            mapping,missing,errors = validate(self.bones,edits,self.rig)
        except ValueError as exc:
            messagebox.showerror("配置错误",str(exc),parent=self)
            self.select()
            return
        self.edits = edits
        problems = {k:"父级应为 "+str(p or "根") for k,p,_ in errors}
        problems.update({k:"缺少主骨" for k in missing})
        self.status.set(f"必需骨骼 {len(REQUIRED)-len(missing)} / {len(REQUIRED)}     匹配 {len(mapping)} / {len(self.rig)}     层级冲突 {len(errors)}     选择下方角色骨骼可改配")
        for k in self.rig:
            state = "手动" if k in edits else "自动"
            self.table.item(k,values=(k+(" *" if k in REQUIRED else ""),mapping.get(k,"—"),
                problems.get(k,state if k in mapping else "可选 · 跳过")),tags=("error",) if k in problems else ())
        self.ok.configure(state="disabled" if problems else "normal")
        self.select()

    def reset(self):
        self.refresh({})

    def save(self):
        path = filedialog.asksaveasfilename(parent=self,defaultextension=".json",filetypes=[("骨骼改配","*.json")])
        if path:
            Path(path).write_text(json.dumps(self.edits,ensure_ascii=False,indent=2),encoding="utf8")

    def load(self):
        path = filedialog.askopenfilename(parent=self,filetypes=[("骨骼改配","*.json")])
        if path:
            try:
                data = json.loads(Path(path).read_text(encoding="utf8"))
                validate(self.bones,data,self.rig)
                self.refresh(data)
            except (ValueError,OSError) as e:
                messagebox.showerror("读取失败",str(e),parent=self)

    def finish(self):
        self.apply(self.edits)
        self.destroy()


LINKS = [(11,12),(11,23),(12,24),(23,24),(11,13),(13,15),(12,14),(14,16),
         (23,25),(25,27),(27,31),(24,26),(26,28),(28,32)]


def nearest(times,t):
    j = min(len(times)-1,int(np.searchsorted(times,t)))
    return j-1 if j and t-times[j-1]<times[j]-t else j


class Reference:
    def __init__(self,path,folders,size):
        path_weapon = folders[0]/"weapon.json"
        self.weapon = json.loads(path_weapon.read_text(encoding="utf8"))["frames"] if path_weapon.exists() else []
        self.tracks = []
        for folder in folders:
            with np.load(folder/"landmarks.npz") as data:
                self.times = data["time"]
                self.tracks.append(data["pixels"])
        self.size = np.array(size)
        self.file = av.open(str(path),options={"protocol_whitelist":"file"})
        self.stream = self.file.streams.video[0]
        self.frames = self.file.decode(self.stream)
        self.frame = next(self.frames)
        self.origin = self.frame.time or 0
        self.time = 0

    def close(self):
        self.file.close()

    def draw(self,c,seconds):
        i = nearest(self.times,seconds)
        t = self.times[i]
        if self.time>t+.0001 or t-self.time>1:
            self.file.seek(int((t+self.origin)/self.stream.time_base),stream=self.stream)
            self.frames = self.file.decode(self.stream)
            self.time = -1
        while self.time<t-.0001:
            f = next(self.frames,None)
            if f is None:
                break
            self.frame = f
            self.time = f.time-self.origin if f.time is not None else self.time+1/float(self.stream.average_rate or 30)
        c.delete("all")
        w,h = c.winfo_width(),c.winfo_height()
        scale = max(.01,min(w/self.size[0],(h-38)/self.size[1]))
        width,height = np.maximum(1,np.round(self.size*scale).astype(int))
        r = round(self.frame.rotation/90)
        a,b = (height,width) if r%2 else (width,height)
        rgb = np.rot90(self.frame.reformat(width=int(a),height=int(b),format="rgb24").to_ndarray(),r)
        c.image = tk.PhotoImage(data=f"P6 {width} {height} 255\n".encode()+rgb.tobytes(),format="PPM")
        c.create_image(w/2,h/2,image=c.image)
        for points,color in zip(self.tracks,("#67ffe2","#d6a6ff")):
            xy = points[i]*[width,height]/self.size+[(w-width)/2,(h-height)/2]
            for j,k in LINKS:
                if np.isfinite(xy[[j,k]]).all():
                    c.create_line(*xy[j],*xy[k],fill=color,width=2)
        if i<len(self.weapon) and self.weapon[i]["endpoints_px"]:
            a,b = np.array(self.weapon[i]["endpoints_px"])*[width,height]/self.size+[(w-width)/2,(h-height)/2]
            c.create_line(*a,*b,fill="#ffd16c",width=3,arrow=tk.LAST)
        c.create_text(12,14,anchor="w",fill="white",text=f"原片  {t:.3f} s    第 {i+1} 帧  ·  原始检测")
