"""Local desktop controls, plus a scrubber for the actual BVH output."""
import os
import json
import subprocess
import time
from pathlib import Path
import queue
import shutil
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import numpy as np
from scipy.spatial.transform import Rotation

from workbench import Editor, inspect_model, Reference, validate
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
        root.minsize(800,660)
        root.geometry("1220x780")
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
        self.planted = tk.BooleanVar()
        self.skin = tk.BooleanVar()
        self.output = tk.StringVar(value=str(HERE/"output"))
        self.fps = tk.IntVar(value=30)
        self.smooth = tk.DoubleVar(value=1)
        self.travel = tk.BooleanVar()
        self.status = tk.StringVar(value="请选全身视频，双人模式下两人需同时在场。")
        self.side = tk.BooleanVar()
        self.duo,self.prop,self.complete,self.depth = [tk.BooleanVar() for _ in range(4)]
        self.fov = tk.StringVar(value="65")
        self.yaw,self.pitch = 0.,0.
        self.other = None
        self.info = {}
        self.other_info = {}
        self.frameno = tk.StringVar(value="未导出")
        left = ttk.Frame(root,padding=14)
        left.grid(row=0,column=0,sticky="ns")
        ttk.Label(left,text="动捕工作台",font=("Microsoft YaHei",17,"bold")).pack(anchor="w")
        ttk.Label(left,text="本地处理  /  21 或 51 骨骼  /  BVH · FBX").pack(anchor="w",pady=(3,5))
        for title,var in [("视频文件",self.video),("保存位置",self.output),
                          ("Blender 程序（可选，另存工程和 FBX）",self.blender),
                          ("目标角色（可选，已绑定的 GLB 或 FBX）",self.target)]:
            ttk.Label(left,text=title).pack(anchor="w",pady=(10,3))
            row = ttk.Frame(left)
            row.pack(fill="x")
            ttk.Entry(row,textvariable=var,width=32).pack(side="left",expand=True,fill="x")
            ttk.Button(row,text="浏览",width=6,command=lambda v=var:self.choose(v)).pack(side="right")
        self.reference = None
        self.edits = {}
        self.rig_key = None
        self.match = ttk.Button(left,text="检查角色骨架  /  手动匹配",command=self.scan)
        self.match.pack(fill="x",pady=4)
        row = ttk.Frame(left)
        row.pack(fill="x",pady=(4,6))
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
        for title,var in [("防滑",self.lock),("定桩",self.planted),("手指追踪",self.fingers),("快速打斗",self.combat)]:
            ttk.Checkbutton(tools,text=title,variable=var).pack(side="left",padx=(0,9))
        extra = ttk.Frame(left)
        extra.pack(fill="x",pady=5)
        for label,v in [("双人",self.duo),("双色道具",self.prop),("补骨",self.complete),("试配指权重",self.skin)]:
            ttk.Checkbutton(extra,text=label,variable=v).pack(side="left",padx=(0,8))
        blade = ttk.Frame(left)
        blade.pack(fill="x")
        self.blade = tk.StringVar(value="关闭")
        ttk.Label(blade,text="无标直杆").pack(side="left")
        ttk.Combobox(blade,textvariable=self.blade,width=6,state="readonly",
                     values=("关闭","左手","右手","双人自动")).pack(side="left",padx=8)
        self.fabric = tk.StringVar(value="关闭")
        self.costume = tk.StringVar(value="关闭")
        ttk.Combobox(blade,textvariable=self.costume,width=8,state="readonly",
                     values=("关闭","动态衣发","深蹲衣摆")).pack(side="left")
        self.fabric.set("自动")
        ttk.Combobox(blade,textvariable=self.fabric,width=5,state="readonly",
                     values=("自动","轻纱","棉布","厚布")).pack(side="left",padx=4)
        cam = ttk.Frame(left)
        cam.pack(fill="x")
        ttk.Checkbutton(cam,text="固定机位三维位移 · 水平视角°",variable=self.depth).pack(side="left")
        ttk.Entry(cam,width=6,textvariable=self.fov).pack(side="left")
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
        self.panes = ttk.Panedwindow(right,orient="horizontal")
        self.panes.pack(fill="both",expand=True)
        self.source = tk.Canvas(self.panes,bg="#09151d",width=350,highlightthickness=0)
        self.canvas = tk.Canvas(self.panes,bg="#12232e",width=350,highlightthickness=0)
        self.panes.add(self.canvas,weight=1)
        self.source.bind("<Configure>",self.draw)
        self.canvas.bind("<Configure>",self.draw)
        self.canvas.bind("<ButtonPress-1>",self.press)
        self.canvas.bind("<B1-Motion>",self.orbit)
        actions = ttk.Frame(right)
        actions.pack(fill="x",pady=3,before=self.panes,side="bottom")
        ttk.Button(actions,text="打开动画 GLB",command=lambda:self.edit_mesh(True)).pack(side="left")
        ttk.Button(actions,text="生成三人演练",command=self.rehearsal).pack(side="left",padx=3)
        ttk.Button(actions,text="三人剑阵",command=lambda:self.rehearsal(True)).pack(side="left")
        self.edit3d = ttk.Button(actions,text="三维修正与对比",command=self.edit_mesh,state="disabled")
        self.edit3d.pack(side="left",fill="x",expand=True,padx=5)
        self.show3d = ttk.Button(actions,text="在 Blender 中播放三维角色",state="disabled",command=self.view_mesh)
        self.show3d.pack(side="right")
        self.inspect = ttk.Button(right,text="跳到下一处待复核动作",state="disabled",command=self.review)
        self.inspect.pack(fill="x",before=self.panes,side="bottom")
        self.flags = {}
        self.root.after(100,self.poll)
        self.root.protocol("WM_DELETE_WINDOW",self.close)

    def review(self):
        if self.playing:
            self.toggle()
        current = round(self.slider.get())
        indices = sorted(self.flags)
        self.slider.set(next((i for i in indices if i>current),indices[0]))
        self.draw()

    def press(self,event):
        self.drag = event.x,event.y,self.yaw,self.pitch

    def orbit(self,event):
        x,y,a,b = self.drag
        self.side.set(False)
        self.yaw = a+(event.x-x)*.012
        self.pitch = np.clip(b+(event.y-y)*.012,-1.5,1.5)
        self.draw()

    def rehearsal(self,swords=False):
        if self.busy:
            return messagebox.showinfo("三人演练","请等待当前任务结束。")
        blender,output = self.blender.get(),self.output.get().strip()
        if not Path(blender).is_file() or not output:
            return messagebox.showwarning("三人演练","请先选择 Blender 和输出位置。")
        files = []
        if swords:
            for role in ("主角","左侧对手","右侧对手（可重复选择）"):
                file = filedialog.askopenfilename(title="选择战斗绑定模型 · "+role,filetypes=[("战斗绑定","*.glb")])
                if not file:
                    return
                files.append(file)
        if self.playing:
            self.toggle()
        self.busy = True
        self.run.configure(state="disabled")
        self.match.configure(state="disabled")
        def worker():
            try:
                if swords:
                    from tempfile import mkdtemp
                    from crossguard import build as sword_build
                    Path(output).mkdir(exist_ok=True,parents=True)
                    dest = Path(mkdtemp(prefix="swords-",dir=output))/"cast"
                    self.events.put(("status","正在计算三人剑招和复核格挡…"))
                    sword_build(files,dest)
                    self.events.put(("swords",dest))
                    return
                from trio import build
                result = build(blender,output,lambda s:self.events.put(("status",s)))
                self.events.put(("rehearsal",result))
            except Exception as exc:
                self.events.put(("rehearsal_error",str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def edit_mesh(self,browse=False):
        if self.playing:
            self.toggle()
        path = (filedialog.askopenfilename(filetypes=[("烘焙动画","*.glb")])
                if browse else self.folder/"character.glb")
        if not path:
            return
        try:
            from viewport import MeshWindow
            game = Path(path).with_name("game.json")
            rate = json.loads(game.read_text(encoding="utf8"))["fps"] if game.exists() else (
                self.fps.get() if browse else self.rate)
            MeshWindow(self.root,path,rate,0 if browse else round(self.slider.get()))
        except Exception as exc:
            messagebox.showerror("无法打开三维编辑器",str(exc))

    def view_mesh(self):
        current = round(self.slider.get())+1
        dest = self.folder
        flagged = current in self.info.get("clothing",{}).get("review_frames",[])
        if not flagged and self.other and current in self.other_info.get("clothing",{}).get("review_frames",[]):
            dest = dest/"actor-2"
            flagged = True
        scene = dest/"character.blend"
        if not scene.exists():
            scene = self.folder/"motion.blend"
        try:
            subprocess.Popen([self.viewer,"--disable-autoexec",str(scene),"--python",
                              str(HERE/"playback.py")]+(["--","--inspect",str(current)] if flagged else []))
        except OSError as exc:
            messagebox.showerror("无法打开 Blender",str(exc))

    def close(self):
        if self.busy:
            messagebox.showinfo("动作提取","请等待当前文件处理完毕。")
        else:
            self.clear_video()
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

    def clear_video(self):
        if self.reference:
            self.reference.close()
            self.reference = None
            self.panes.forget(self.source)

    def key(self):
        f = Path(self.target.get())
        return (str(f.resolve()),f.stat().st_mtime_ns,self.fingers.get() or self.skin.get())

    def scan(self,run=False):
        if not Path(self.blender.get()).is_file() or not Path(self.target.get()).is_file():
            return messagebox.showwarning("角色匹配","请先选择 Blender 和已绑定的角色文件")
        key = self.key()
        self.busy = True
        self.run.configure(state="disabled")
        self.match.configure(state="disabled")
        self.status.set("正在读取角色骨骼…")
        blender = self.blender.get()
        def worker():
            try:
                self.events.put(("rig",(key,inspect_model(blender,key[0]),run)))
            except Exception as e:
                self.events.put(("error",str(e)))
        threading.Thread(target=worker,daemon=True).start()

    def edit(self,key,bones,run):
        if not Path(self.target.get()).is_file() or key!=self.key():
            self.status.set("输入已变更，请重新匹配")
            return
        edits = self.edits if self.rig_key==key else {}
        rig = EXTENDED if key[-1] else RIG
        def accept(changes):
            self.edits,self.rig_key = changes,key
            count = len(validate(bones,changes,rig)[0])
            self.status.set(f"角色匹配 {count} / {len(rig)} · 主骨与层级检查通过")
            if run:
                self.root.after_idle(self.start)
        _,missing,invalid = validate(bones,edits,rig)
        if run and not missing and not invalid:
            accept(edits)
        else:
            self.status.set("请核对角色骨架后应用")
            Editor(self.root,bones,edits,key[-1],accept)

    def start(self):
        if not Path(self.video.get()).is_file() or not self.output.get().strip():
            return messagebox.showwarning("缺少输入","请先选择视频文件和输出目录。")
        if self.blender.get() and not Path(self.blender.get()).is_file():
            return messagebox.showwarning("未找到 Blender","请选择 blender.exe，或清空此栏只导出 BVH。")
        if self.target.get() and (not Path(self.target.get()).is_file() or self.key()!=self.rig_key):
            return self.scan(True)
        self.clip = self.video.get()
        args = (self.video.get(),self.output.get(),self.fps.get(),self.smooth.get(),
                self.travel.get(),self.blender.get())
        options = dict(foot_lock=self.lock.get(),fingers=self.fingers.get(),
                       combat=self.combat.get(),target=self.target.get(),
                       bone_overrides=self.edits if self.target.get() else None)
        if self.depth.get():
            try:
                fov = float(self.fov.get())
                if not 20<=fov<=130:
                    raise ValueError
            except ValueError:
                return messagebox.showwarning("视角","水平视场角需在 20–130 度之间。")
            options["hfov"] = fov
        if self.complete.get() and not self.target.get():
            return messagebox.showwarning("目标角色","补辅助骨需要选择目标角色。")
        self.viewer = self.blender.get()
        self.show3d.configure(state="disabled")
        self.edit3d.configure(state="disabled")
        self.inspect.configure(state="disabled")
        self.other = None
        options["blade"] = {"左手":"Left","右手":"Right","双人自动":"Auto"}.get(self.blade.get())
        options["fabric"] = {"轻纱":"silk","棉布":"cotton","厚布":"denim"}.get(self.fabric.get(),"auto")
        if self.costume.get()=="关闭":
            options["fabric"] = "auto"
        options["dynamic"] = self.costume.get()=="动态衣发"
        options.update(drape=self.costume.get()=="深蹲衣摆",finger_skin=self.skin.get(),planted=self.planted.get(),duo=self.duo.get(),prop=self.prop.get(),complete=self.complete.get())
        self.busy = True
        if self.playing:
            self.toggle()
        self.clear_video()
        self.match.configure(state="disabled")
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
            self.match.configure(state="normal")
            if kind=="rehearsal_error":
                self.status.set(value)
                messagebox.showerror("三人演练",value)
                continue
            if kind=="swords":
                self.status.set(f"三人剑阵已导出 · {value}")
                messagebox.showinfo("三人剑阵",f"将 A、B、C 三个 GLB 同时导入同一场景，保持原点同步播放。\n{value}")
                continue
            if kind=="rehearsal":
                self.status.set(f"三人演练和 12 段动画已生成 · {value}")
                try:
                    from viewport import MeshWindow
                    MeshWindow(self.root,value/"film"/"Trio.glb",30)
                except Exception as exc:
                    messagebox.showerror("预览失败",str(exc))
                continue
            if kind=="rig":
                self.edit(*value)
                continue
            if kind=="error":
                self.frameno.set("未导出")
                self.status.set("提取失败，请检查输入和模型文件。")
                messagebox.showerror("提取失败",value)
                continue
            self.folder,report,self.points = value
            self.info = report
            self.yaw,self.pitch = 0.,0.
            second = self.folder/"actor-2"
            if second.exists():
                self.other = preview(second/"motion.bvh")
                info = json.loads((second/"quality.json").read_text(encoding="utf8"))
                self.other_info = info
                if "stage_offset" in info:
                    offset = np.zeros(3)
                elif "camera_origin" in info:
                    offset = np.array(info["camera_origin"])-report["camera_origin"]
                    offset[1] = 0
                else:
                    offset = np.array([2.,0,0])
                for points in self.other.values():
                    points += offset
            if (self.folder/"motion.blend").exists():
                self.show3d.configure(state="normal")
            self.count = report["frames"]
            self.rate = report["fps"]
            coords = np.stack(list(self.points.values()))
            if self.other:
                coords = np.concatenate([coords,np.stack(list(self.other.values()))])
            self.limits = (coords.min(axis=(0,1)),coords.max(axis=(0,1)))
            self.flags = {}
            with np.load(self.folder/"landmarks.npz") as data:
                seconds = data["time"]
            notices = []
            try:
                folders = [self.folder]+([second] if self.other else [])
                self.reference = Reference(self.clip,folders,report["image_size"])
                self.panes.insert(0,self.source,weight=1)
            except Exception as e:
                notices.append(f"原片预览不可用 · {e}")
            for actor,summary in enumerate([report]+([self.other_info] if self.other else []),1):
                check = summary.get("clothing")
                if check:
                    hits = check["review_frames"]
                    if check["status"]=="unverified":
                        notices.append(f"人物 {actor} · 衣物未验证，需手动检查")
                    elif hits:
                        notices.append(f"人物 {actor} · 衣物待复核 {len(hits)} 帧")
                        dest = self.folder if actor==1 else self.folder/"actor-2"
                        details = json.loads((dest/"intersections.json").read_text(encoding="utf8"))
                        for j in details.get("floor_frames",[]):
                            self.flags.setdefault(j-1,set()).add(f"人物 {actor} · 下摆穿地")
                        for pair,rows in details.get("frame_and_pair_count",{}).items():
                            label = pair.replace(" / self"," 自交").replace(" / "," 与 ")
                            for j,_ in rows:
                                self.flags.setdefault(j-1,set()).add(f"人物 {actor} · {label}")
                    else:
                        notices.append(f"人物 {actor} · 已检查组合未发现穿模")
                events = {"身份不确定":summary.get("identity_uncertain",[]),
                          "遮挡补间":summary.get("recovered_frames",[]),
                          "躯干缺失":list(set(summary["lost_frames"])-set(summary.get("recovered_frames",[]))),
                          "位移拟合失败":summary.get("camera",{}).get("rejected",[]),
                          "快速动作异常":sum(summary["rejected_spikes"].values(),[])}
                for joint,frames in summary.get("corrected_crossings",{}).items():
                    events[joint+"部左右修正"] = frames
                for joint,frames in summary.get("occluded",{}).items():
                    events[joint+"未检出"] = frames
                for label,ids in events.items():
                    for j in sorted(set(ids)):
                        idx = min(self.count-1,round(seconds[j-1]*self.rate))
                        self.flags.setdefault(idx,set()).add(f"人物 {actor} · {label}")
                if summary.get("combat"):
                    for e in summary.get("speed_events",[]):
                        label = f"人物 {actor} · {e['joint']} 峰速 {e['speed_m_s']:.2f} m/s"
                        self.flags.setdefault(e["peak"]-1,set()).add(label)
                idx = summary["lowest_toe_frame"]-1
                self.flags.setdefault(idx,set()).add(f"人物 {actor} · 最低脚尖")
            self.inspect.configure(state="normal")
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
                self.edit3d.configure(state="normal")
                msg += "\n已输出角色 BLEND、FBX 和 GLB"
            if report.get("drape") or report.get("dynamic"):
                info = json.loads((self.folder/"mapping.json").read_text(encoding="utf8"))
                if info.get("garment",{}).get("status")=="baked":
                    if report.get("dynamic"):
                        msg += "\n已烘焙动态衣发"
                    else:
                        msg += "\n已烘焙衣摆和手臂避让"
                else:
                    msg += "\n未适配此版型，衣发需手动处理"
            if report.get("combat") and report["source_fps"]<30:
                msg += "\n原片不足 30 fps，快速挥击建议用 60 fps 拍摄。"
            if self.other:
                msg += f"\n双人 · {len(report['identity_uncertain'])} 帧身份待复核"
            if "prop" in report:
                msg += f"\n道具有效帧 {report['prop']['valid']} / {len(report['prop']['frames']) if 'hands' in report['prop'] else report['input_frames']}"
            self.status.set("\n".join(notices+[msg]))
            self.draw()
        self.root.after(100,self.poll)

    def toggle(self):
        self.playing = not self.playing
        self.play.configure(text="暂停" if self.playing else "播放")
        if self.playing:
            self.started = time.monotonic()-self.slider.get()/self.rate
            self.tick()
        else:
            self.root.after_cancel(self.timer)

    def tick(self):
        if self.playing:
            self.slider.set(int((time.monotonic()-self.started)*self.rate)%self.count)
            self.timer = self.root.after(round(1000/self.rate),self.tick)

    def draw(self,*_):
        c = self.canvas
        c.delete("all")
        w,h = c.winfo_width(),c.winfo_height()
        if self.points is None:
            c.create_text(w/2,h/2,text="提取完成后，可在此逐帧查看骨架",fill="#aec8d5")
            return
        i = min(self.count-1,round(self.slider.get()))
        if self.reference:
            try:
                self.reference.draw(self.source,i/self.rate)
            except Exception as exc:
                self.clear_video()
                self.status.set(f"原片预览失败 · {exc}")
        self.frameno.set(f"{i+1} / {self.count}")
        if i in self.flags:
            c.create_text(15,h-20,text="    ".join(sorted(self.flags[i])),anchor="w",fill="#ffe589",width=max(10,w-28))
        yaw = np.pi/2 if self.side.get() else self.yaw
        ca,sa = np.cos(yaw),np.sin(yaw)
        cb,sb = np.cos(self.pitch),np.sin(self.pitch)
        matrix = np.array([[ca,0,sa],[-sa*sb,cb,ca*sb],[-sa*cb,-sb,ca*cb]])
        lo,hi = self.limits
        center = (lo+hi)/2
        scale = min(w,h)*.84/max(1.8,np.linalg.norm(hi-lo))
        def project(point):
            x,y,z = matrix@(point-center)
            return (w/2+x*scale,h/2-y*scale,z)
        for step in np.arange(-2,2.1,.5):
            for line in (((step,-2),(step,2)),((-2,step),(2,step))):
                a,b = [project([center[0]+x,0,center[2]+z]) for x,z in line]
                c.create_line(*a[:2],*b[:2],fill="#29434e")
        segments = []
        for actor,points in enumerate((self.points,self.other)):
            if not points:
                continue
            rig = EXTENDED if len(points)>len(BONES) else RIG
            for bone,(parent,*_) in rig.items():
                if not parent:
                    continue
                a,b = project(points[parent][i]),project(points[bone][i])
                color = "#bea9ff" if actor else "#61decf" if bone.startswith("Left") else "#ffac77" if bone.startswith("Right") else "#e7f1f5"
                segments.append(((a[2]+b[2])/2,a,b,color,bone))
        for _,a,b,color,bone in sorted(segments,key=lambda seg:seg[0]):
            x,y = b[:2]
            c.create_line(*a[:2],x,y,width=5 if bone in RIG else 1,fill=color)
            r = max(4,scale*.07) if bone=="Head" else (4 if bone in RIG else 1)
            c.create_oval(x-r,y-r,x+r,y+r,fill=color,outline="")
        prop = self.info.get("prop",{})
        holder = self.points
        if self.other and (not prop.get("valid") or prop["frames"][i] is None):
            prop = self.other_info.get("prop",{})
            holder = self.other
        if prop.get("valid") and prop["frames"][i] is not None:
            a = prop["frames"][i]
            wrist = holder[prop["hands"][i] if "hands" in prop else prop["hand"]][i]
            c.create_line(*project(wrist)[:2],*project(wrist+.75*np.array([np.cos(a),np.sin(a),0]))[:2],
                          fill="#ffe589",width=3,arrow=tk.LAST)
        if self.info.get("prop",{}).get("mode")=="unmarked":
            both = [self.info,self.other_info] if self.other else [self.info]
            state = []
            for person,info in enumerate(both,1):
                hands = info.get("prop",{}).get("hands",[])
                if i<len(hands) and hands[i]:
                    state.append(str(person)+("左手" if hands[i]=="LeftHand" else "右手"))
            c.create_text(15,43,text="剑柄  "+(" + ".join(state) or "未确认"),anchor="w",fill="#ffe589")
        c.create_text(15,18,text="拖动旋转  ·  青色左侧  /  橙色右侧"+("  /  紫色第二人" if self.other else ""),
                      anchor="w",fill="#c9dbe1")


if __name__=="__main__":
    window = tk.Tk()
    Studio(window)
    window.mainloop()
