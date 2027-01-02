# 真人视频动作提取器

用手机拍一个全身动作，在 Windows 上生成可编辑的骨骼动画。适合先试做挥手、下蹲、起跳和原地跑步，再把动作重定向到角色。支持 Windows 桌面界面和命令行，可直接在 Blender 中继续编辑。

## 听雪台 · 双人实战

在动作库或动捕工作台点「双人实战」。也可在已经运行过 web_assets.py 的目录双击 Sparring.cmd。独立演练包已带 Three.js 和两份私有角色，解压后安装 Python 3.10 或更高版本即可启动。公开仓库默认用训练人偶，可在 webstudio/assets 放置使用本项目 17 骨战斗绑定的 hero.glb 和 rival.glb。模型不在公开仓库。

私人离线版 SwordDuelFootwork.html 可以直接用支持 WebGL 2 和 import maps 的桌面浏览器打开。默认自动播放「走位交锋演示」，双方会在场地内绕步、贴近进攻、后撤和重新交锋。点击「五招演示」自动轮播绝艺；按移动或招式键接管。制作离线版需先准备上面的两个 GLB 文件和 Three.js，再运行 python pack_duel.py。生成的 output/SwordDuelFootwork.html 内含角色，请勿直接公开。

按 J 起手，J 接回锋，再按 J 追刺或 K 破势。W/A/S/D 或方向键在地面前后左右走位（可斜向移动），角色自动面向对手。方向键加空格向指定方向闪避，单按空格侧闪后撤，I 按住防守，P 暂停，R 重开。可选择木桩练习、主动对练或防守练习。仅支持本地单人对电脑。

| 键位 | 绝艺 | 体力 | 用法 |
|---|---|---:|---|
| 1 | 万剑归宗 | 39 | 远处起手，24 把飞剑分四波，每波最多结算一次，起手可被打断 |
| 3 | 残影连斩 | 32 | 近身三段各自检测，距离不足会挥空 |
| 4 | 空手接白刃 | 15 | 第 4 至 20 帧接近身剑，成功接刃后控制对方手腕，约 22 模拟帧后夺走剑并转为双剑，无法接飞剑 |
| 5 或 Q | 拔刀瞬斩 | 26 | 突进距离随间距调整，共用冷却 |
| 6 | 剑气护体 | 28 | 第 5 至 75 帧防御飞剑或震退近战对手 |

- 电影运镜可随时关闭。演示模式会在蓄势和释放时稍慢播放，手动对战保持 60 Hz 模拟速度。飞剑持续绕行起伏，分波转向加速，真实扫掠使用同一条轨迹。角色引剑动作分为蓄势、抬剑、挥剑、回收，在支撑脚锁定下联动躯干和双臂。用 node checks/test-cinema.mjs 验证连续性。
- 动作库演练读取 Wuxia.zip 的原始轨道，包括双人舞剑、弹反、剑腿连式、侧闪、跃起下劈、扫腿倒地、破岳掌。用 replay_data.py 将源骨架转成共享世界坐标，再按角色比例实时 IK 重定向。该模式是编排回放，可通过「下一段」切换，也可按招式键回到实时战斗。节奏点仅用于运镜和效果，剑轴距离通过阈值才产生交剑火花；回放不改变生命值。命中音效为实时合成，无外部音频资源。
- 镜头推近与拉远结合可变焦距，战斗命中后另有短促位移和回弹。演示可变速，玩家对战时仍使用固定模拟步长。验证：node checks/test-replay.mjs（须先生成 replay.json 并准备角色）。
- 「夺剑反杀」演示使用真实战斗状态机。每局仅有两把初始实体剑，以唯一 ID 记录归属。接刃之后，先侧移沉身，继而由骨盆和肩部带动转体，左手接触点连续过渡到握柄，锁刃过程完成才转移剑。剑柄沿连续弧线运动，原剑仍在右手。夺剑后 J 触发左右剑两段独立横斩，K 触发双剑重斩。每把剑分别使用扫掠碰撞，失剑者进入徒手冲掌/沉掌和闪避，可用护体，不能再释放需要实体剑的技能。双剑时因左手已占用无法再次夺剑。本局保持武器归属，实时演示按任一招式键可接管当前战斗且保留已经夺得的剑；重开才重置。动作库编排回放独立于实时归属。
- 全向实战：角色根节点使用独立 X/Z 平面位置和连续朝向。近战、双剑夺取、飞剑轨迹、护体、击退及镜头共享世界坐标；双方可互换位置且根节点保持至少 0.85 m 间距。起手锁定朝向，横移可避开重击。支撑脚世界位置和朝向分别锁定，只有摆动脚调整落点；前后、横向和斜向步法带有重心变化。自动走位示范 480 个固定模拟步，包含两次反向环绕和双方轻重攻击。方向不是镜头的移动。验证 node checks/test-footwork.mjs，正式模型继续使用 node checks/test-stance.mjs。仍未用全网格碰撞体替代躯干和兵器简化碰撞模型。
- 自由观察：V 或「自由观察」切换独立摄像机，左键拖动全方位旋转，右键或 Shift 拖动平移，滚轮推拉，自由观察模式内 WASD / 方向键移动的是镜头，Q/E 升降；返回战斗模式后 WASD 移动角色，Shift 加速，Home 回到双方。P 暂停，N 单步推进，V 返回自动镜头。自由观察下不施加镜头摇晃和电影慢速。踏剑飞行保留原始 BVH 和 skill 数据，在清单中标记 transport，从战斗实机和动作库战斗连播排除。
- 夺剑改版用两套正式绑定模型验证左右方向。侧移约 0.19 m，前移约 0.12 m，摆腿阶段 16 帧，剑柄归属切换的相邻帧位移约 2 mm。该动画是独立编排与 IK，不是从影视中逐帧提取。用原项目自有 Fight.mp4 测试双人+快速动作+手指+无标记剑模式时，人物 1 有效躯干帧不足 60%，因此拒绝生成不可靠的 BVH。成功提取的报告会记录原始有效躯干帧数。对真人素材应使用经授权的连续全身片段，复核身份和武器的遮挡问题后再导出。另用自有 ListeningSnow.mp4 二次元双人样片测试，成功输出两条 170 帧 BVH；原始有效躯干帧均为 170/170，但角色 1 左腕缺 50 帧、角色 2 右腕缺 68 帧，两人的手指原始观测均为零。无标记 Auto 模式仅支持单把直剑，双剑画面可能出现错误归属，因此不将其归属用作实机动作。有效躯干覆盖率并非动作精度。私有模型、源视频和测试动作导出不随公开源码分发。
- 新增 node checks/test-disarm.mjs 和 node checks/test-disarm-rigs.mjs。前者验证归属、两剑独立命中、失剑限制、空手攻击与挥空；后者使用正式绑定模型检查共享握柄 IK、剑网格连续转移和左右角色。共享握柄存在比例修正，采用有限的肩部位移与臂长补偿，暂未验证手指逐节扣握和全网格穿插。
- 每秒模拟 60 帧。命中后可提前衔接，挥空需收招。最多预输入两次，各保留 16 帧。侧闪可取消早期起手，格挡前 7 帧可弹反。重击命中停顿 6 帧，普通命中停顿 3 帧。
- 按骨长解算肘膝、脚踝和剑柄，在相邻帧之间扫掠剑身线段。交锋容差约 5.4 厘米，躯干用简化碰撞体。双方同时击中躯干且未先交剑时互相扣血。支撑期锁定脚踝世界坐标，摆动腿交替换步。飞行、突进、倒地和衣物仍可能漂移或穿插。
- 实战使用程序姿态，动作库的 18 组片段另供预览和重定向。用 node checks/test-combat.mjs 和 node checks/test-arts-live.mjs 检查战斗逻辑。准备两份模型、Three.js 和支持 registerHooks 的 Node 后，运行 node checks/test-stance.mjs 检查真实骨架的接触结果和连续支撑帧脚踝位移。

## 映动 · 视频动捕工作台

Windows 安装 Python 3.12 后，双击 WebStudio.cmd，保持终端打开。首次启动需要联网安装依赖、Three.js、姿态模型和示例。也可在装好 requirements.txt 后依次运行 python web_assets.py、python web_studio.py --sample、python web_studio.py。使用 Chrome 或 Edge 打开控制台打印的本机网址。

1. 导入单人全身视频。MP4、WebM 可直接播放时优先使用原片。AVI、MOV、MKV、WMV、FLV 等由本机 PyAV 尝试转为无声 H.264 预览。长视频在「视频选段」填写起点、时长后点「重新截取」。单个源文件最多 512 MB，每段最多 60 秒，转换结果最多 128 MB。视频需要能解码，主体要清晰。
2. 导入 GLB、内嵌资源 glTF、VRM、FBX 或 OBJ。使用正面朝 +Z、Y 轴朝上、双臂展开的 A / T 姿人形。已有骨架优先保留，支持 Mixamo 别名与 VRM 人形标签，缺少关键对应时弹窗手选。无骨架模型按比例估算 21 个关节和蒙皮，适合预览初稿。OBJ 不加载外部 MTL，其他格式请内嵌贴图。暂不支持任意动物、机械体、坐姿网格或所有压缩扩展。
3. 点击「提取动作并驱动角色」。切换模型可以复用同一次捕捉。双脚固定只适合原地动作。手部精捕在重新提取时生效。单目视频无法可靠还原深度、出画和严重遮挡。
4. 导出 BVH 标准骨架，或导出 GLB 角色与动作。原始模型留在浏览器，骨骼名发往本机匹配。请勿将本机服务暴露到公网。

示例采用 [TensorFlow.js 深蹲视频](https://github.com/tensorflow/tfjs-models/blob/c731b9ebbd6f4c9e8bf99b0df76bbdbf9c25b07f/pose-detection/test_data/pose_squats.mp4)。公开仓库不含私人模型。已准备资源的本地包可以双击 Preview.cmd 预览，处理新视频请用 WebStudio.cmd。

### 衣片、手指和限制

- 云清霜保留专用宽袖与后摆配置。无专用配置的独立网格按名称、包围盒和骨骼权重推断宽袖、外衣及长发。衣物与身体合并时可能无法分辨。
- 「衣片自碰撞」在动画烘焙时用多点球形代理分离不同衣片，再做袖口与腿部间距修正。界面显示的是约束修正次数。它不能覆盖同片折叠、三角面自交或所有身体穿插。
- 「导入时补指骨」按腕部已有权重和顶点分布拟合每手 15 根指骨。已有指骨、顶点少或分布不清时跳过。它不会把连指手套切成独立五指。勾选「手部精捕」后重新提取才能驱动这些关节。BVH 保留源数据，GLB 包含角色修正。
- 13 秒深蹲示例共 390 帧，GLB 有 55 条轨道。30 根补出的指骨均有权重和旋转变化。65 帧输入中左手有 15 帧、右手有 50 帧可用于精捕，缺失区间采用插值或回落到基础姿态。可用 python checks/audit_robe.py 文件名.glb 复核指定云清霜网格的地面和腿部近似碰撞。

### 原片方向校正与 Blender 预览

打开同一段动作，切换「原片方向校正」查看前后差异。点「定位偏差」检查偏差最大的关节和时间。先用正面视角对照，再转到侧面检查前后深度。锁脚时仅围绕髋踝轴调整膝盖，保留踝点与脚部朝向。自由移动时对上下肢分别限幅修正。

指标在原片采样时刻比较上臂、前臂、大腿、小腿在正视平面的方向，排除越界点与过短投影。13 秒深蹲样例用云清霜锁脚测试，519 次方向对照的中位误差由 5.7° 降至 0.9°，P90 由 12.4° 降至 4.9°。校正与测量使用相同的检测点，遮挡、错误检测、手指、深度和布料不能靠这两个数值评估。

用 Blender 5.3.1 在项目根目录运行下列命令。将 Aligned.glb 换成导出的角色动画，输出目录请使用新目录。去掉 --movie 可仅生成第 0 和 48 帧。

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/ink_stage.py -- Aligned.glb output/film --save --movie
```

参考 [SuZhouANIME 的角色建模流程](https://github.com/SuZhouANIME/anime-character-modeling)，保留原绑定与贴图，通过 EEVEE 的 Shader to RGB 分离明暗并加入轮廓暗色。脚本面向约 1 米高、面向 +Z、原地运动的示例角色。换模型时请检查相机范围和材质，尤其是透明发片和多贴图材质。场景内的固定脚影只适用于原地动作。舞台与分色材质保存在 Blender 工程中，工作台导出的 GLB 保留原材质。

### 快动作与双手接触

勾选「快动作精捕」后重新提取。工作台启用已有的腕踝左右错标检查、骨长异常跳点剔除和速度自适应滤波。剔除的检测点不再牵引二维方向。前后观测相隔不超过 180 毫秒且方向相容时才补齐中间缺失的方向，补值不计入原片对照。

「双手靠拢」适用于抱拳和合掌。连续观测到双腕、食指靠近且三维腕距和深度差在限度内时，用两段手臂逆运动学校正，再微调肘部。仅写入角色 GLB。深蹲样例第 48–72 帧（从 0 计）双腕平均间距约由 10.6 cm 降到 5.0 cm，但整段方向误差中位数由 0.9° 升至 1.7°。腕距是约束效果，不能代替手掌接触真值。持剑、交叉手和遮挡严重时建议关闭。

参考 [FlowHMR](https://github.com/flowhmr/flowhmr) 的运动与接触修正思路和 [SmoothNet](https://github.com/cure-lab/SmoothNet) 的时间上下文思路。使用本项目的几何与滤波算法，未加载两者权重。

### 武侠动作库

完整工作台启动时生成动作库。也可运行 python wuxia.py 后打开 webstudio/assets/Wuxia.html。十八组素材包括下列六招、双人舞剑、弹反、隔空掌、闪避、御剑、空中双旋、剑腿连式与原来的五组动作，独立于视频提取。Wuxia.zip 包含预览、28 条 BVH、28 条角色 JSON 轨道及 manifest.json。按清单的父子关系、局部四元数和髋部位移重放。双人共用原点与时间轴，武器轴使用世界坐标。换体型后需重定向并复查接触，事件只作节奏参考。

切换招式会自动从头播放。点击动作节点或拖动进度条会暂停，点「继续播放」即可恢复。默认提供可旋转的骨骼视图。如需集成预渲染的人偶，在 webstudio/assets/previews 放入与动作编号对应、同帧数的 30 fps 静音 MP4（rush、press、slip、clash、sweep），再运行 python wuxia.py。视频会嵌入 HTML 和 ZIP，有视频的招式默认显示人偶，可切换骨骼视图。

点击「单招循环」切换至「全部连播」。网址末尾追加 #vortex、#rebound、#finish、#dodge、#summon、#cyclone 或 #chain 可直达对应招式。腾身避扫按原剪辑的 226 帧时间表重新采样。弹反、闪避和破岳掌基于现有对练重新编排。飞星回掌需在第 20 帧释放武器，第 84 帧重新绑定，飞行时按 JSON 的世界坐标驱动。破岳掌的气环只在演示中显示。

公开仓库提供骨骼预览和渲染脚本。重做训练人偶视频时，先将 Wuxia.zip 解压至 output/arts，再按示例运行。替换 rebound 为相应动作编号即可。脚本使用 Blender 5.3 的工作台渲染，原舞剑剪辑的场景和运镜只在本地演示包中。

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/stunt_render.py -- --catalog rebound output/arts
ffmpeg -framerate 30 -start_number 1 -i output/arts/rebound/%04d.jpg -an -c:v libx264 -pix_fmt yuv420p webstudio/assets/previews/rebound.mp4
python wuxia.py
```

### 游戏技能轨道

以下五招战斗绝艺和踏剑交通预留使用手工编排、逆运动学和特效轨道。打开动作库后可在地址末尾追加 # 和编号直达。每招的 manifest 条目指向独立的技能 JSON，单位为米，Y 向上，30 fps，零基帧号。窗口两端均包含。默认值用于演示，实际伤害和无敌判定由游戏决定。

| 编号 | 招式 | 生效帧 | 可复用数据 |
|---|---|---|---|
| myriad | 万剑归宗 | 60–89 | 24 条飞剑轴线及各自的可见区间 |
| ride | 踏剑飞行（仅交通预留） | 17–96 | 根位移、飞剑轴、承托面宽度与厚度 |
| echo | 残影连斩 | 25–30、47–52、71–76 | 三段挥剑窗口、六个残影取样帧 |
| catch | 空手接白刃 | 26–50 | A 持剑、B 双手接刃，共用空间和时钟 |
| draw | 拔刀瞬斩 | 24–29 | 剑鞘、刀身与根位移 |
| ward | 剑气护体 | 31–88 | 护盾中心和半径、三次飞剑偏转 |

解压后运行 `node verify-skills.mjs` 做播放和跨帧事件检查。引擎端把 manifest.json、选中条目的 skill 文件和每个角色的 track 文件读成对象，再按下面的方式采样。

```js
import {skillPlayer} from './skill-player.mjs';
const player = skillPlayer(manifest, 'catch', skill, {A: attackTrack, B: defendTrack});
const pose = player.sample(1.0);
console.log(pose.actors.B.rotation, pose.contact, pose.events);
```

每次播放单独创建实例。sample 使用秒，返回插值后的局部四元数和世界髋位，以及本次跨过的 cue、begin、end、cancelable 事件。拖动时间轴使用 sample(seconds,true) 跳过事件，循环前调用 reset()。按事件处理短窗口，避免低帧率时漏掉整段。角色重定向后还需针对手臂长度、握点和脚底偏移调节约束。这里未包含游戏引擎的伤害逻辑、角色控制器或联网同步。

## 三人剑阵

在工作台选好 Blender 和输出目录，点「三人剑阵」，按主角、左侧对手、右侧对手顺序选三份战斗绑定 GLB，可重复选择。当前只适配云清霜、谢无尘这套单位为米、静置关节无旋转的 Hair / Coat 骨架。请使用未带武器的原始绑定文件。模型不随仓库分发。

将输出的 A.glb、B.glb、C.glb 放到同一场景，保留原点、缩放及方向，按 30 fps 同步播放 0–150 帧。运行以下命令可生成四机位预览帧。

```sh
python crossguard.py hero.glb left.glb right.glb cast
blender -b --factory-startup --python-exit-code 1 --python checks/crossguard_render.py -- cast
ffmpeg -framerate 30 -i cast/frames/%04d.jpg -pix_fmt yuv420p preview.mp4
```

这是编排演练。三人各按自己的骨长解算，六次格挡各保持三帧，反击后对手先仰身、再屈膝退步。头发和衣摆用独立限幅弹簧近似。导出时会检测并修正已知的左手错误蒙皮，原文件保持不变。

contacts.json 中帧号从 1 开始。回读 GLB 后测量有限剑刃中心线间距、剑尖到胸前参考点的距离及支撑期脚踝逐帧位移。接触误差超过 2 mm 或支撑位移超过 1 mm 会报错。这些指标不涵盖剑身厚度、服装碰撞、手指抓握或鞋面形变。

## 一对二演练与游戏动画

启动 Windows 工作台，选择 Blender 和输出位置，点击「生成三人演练」。无需输入视频，完成后会打开整段 GLB。三套骨架是程序编排的测试人偶，实际视频提取仍支持一至两人。项目使用 30 fps、Y 轴向上、米制坐标。红方绕过蓝方，与绿方交锋后腾空转身回踢，落地换脚再反击。云端样片在 [Three fighter rehearsal](https://github.com/Aqiao021/motion-capture-kit/actions/workflows/encircle.yml) 最近成功运行的 ThreeFighters 压缩包内，需登录 GitHub。可从 Run workflow 重新生成。

| 文件 | 用途 |
| --- | --- |
| film/Trio.mp4 | 云端输出的多机位演示，含脚步、衣袖破风和落地声 |
| film/Trio.glb | 205 帧同步动画，三名角色共用时间轴 |
| film/clips | 单独的 12 个 GLB，保留场地坐标，从第 1 帧开始播放 |
| trio/A.bvh、B.bvh、C.bvh | 分角色骨骼动作，可用于重定向 |
| trio/moves.json | 片段区间、出招节拍、行程和脚踝定位误差 |
| trio/root_motion.json | 三人逐帧髋部位置、朝向和左右脚支撑标记 |
| spacing.json、film/collisions.json | 交锋前的间距调整和最终角色间网格交叠检查 |

在「打开动画 GLB」前将帧率设为 30。建议先看 03_flank，再连看 05_load、06_turn_kick 和 07_land。片段起止帧从 1 开始且包含两端。转场时保持三名角色共用同一世界变换。游戏中若直接播放带位移的 GLB，不要再次叠加 root_motion.json。出招节拍并非命中判定，实际命中要结合引擎的碰撞体。

生成过程先在基础姿态上测量交锋轮廓间距，回到脚步求解前调整接近路径。然后逐对检查三名角色每个整帧和半帧的网格相交。该检查不涵盖身体自碰撞、角色换装或引擎重定向后的穿模。支撑脚误差按脚踝相对预定落点计算，不代表任意鞋底都完全贴地。

## 三维修正与走位样片

Windows 工作台点「打开动画 GLB」，或提取后点「三维修正与对比」。双人分别提取时可用「打开动画 GLB」读取 actor-2/character.glb。使用工程旁的 game.json 帧率，独立文件需先在主界面选好原始帧率。编辑器针对工作台生成的单动画、逐帧烘焙、未压缩 GLB。需要 Windows OpenGL，使用网格及基础色预览，贴图、材质效果与表情请在 Blender 中验收。

左侧是原动作，右侧是实时修正。拖动空白处旋转，滚轮缩放。暂停后拖右侧金色关节，腕和踝会带动上游两节，肘、膝及头部通过父骨旋转调整。过渡半径 0 只改当前帧，4 向两侧各渐变四帧。Ctrl+Z 撤销。保存时另存 GLB，原 BVH、FBX、接触报告和武器轨道不改写。编辑后请复核足底和握柄，手腕变动不会自动重算武器或布料。

双人模式仅在同一人物前后观测可信、两端相隔至多 0.34 秒时进行速度受限补间，原始检测保留在 landmarks.npz。quality.json 的 recovered_frames 是估计值，复核按钮可定位。长时遮挡仍可能失败，无法保证交叉后身份正确。

勾选「双色道具」或选择「无标直杆」可输出独立 weapon.json，保存源时间、图像尺寸和二维端点，黄色线显示在原片上。双色模式可以跟踪离手标记。双人自动模式先从手腕附近定位直剑，丢失腕点后会在预测位置重新查找图像证据。无法确认则记为空，不据此指定持有人。该文件不提供三维深度。

### 复现双人走位

```powershell
python checks/footwork.py output/advance
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/stunt_render.py -- --strike --no-preview output/advance
blender -b --disable-autoexec output/advance/Lab.blend --python-exit-code 1 --python checks/cinema.py -- stock output/chase
python checks/cinema_foley.py output/chase
ffmpeg -framerate 30 -i output/chase/frames/%04d.jpg -i output/chase/Duel.wav -pix_fmt yuv420p output/chase/Footwork.mp4
```

使用 Blender 5.3。stock 为公开人偶。Duel.glb 保留两名角色与独立剑物体。moves.json 使用从 1 开始且包含末帧的片段范围，steps 为从 0 开始的脚步关键帧。原速 232 帧，剪辑 312 帧，两者通过 timeline.json 对照。动作由程序编排。

## 本地动捕工作台

双击 `start.cmd`。先选全身动作视频，再选 Blender 和自己的已蒙皮 GLB / FBX（单套人形骨架）。视频与角色均留在本地。首次安装依赖及下载识别模型需要网络。

1. 点「检查角色骨架 / 手动匹配」。带星号的 15 根骨骼必须齐全。选中一行，用下方列表指定目标骨骼，或跳过可选骨。确认左右以角色自身为准。可将手动改动保存为 JSON，下次导入同骨架后读取。手指改配前先勾选手指追踪。空白模型和未蒙皮网格需要先绑定。
2. 点「应用到当前角色」再「提取动作」。直接提取也会先检查。双人模式会给两人分别套用同一个目标，第二组结果在 actor-2。原片和输出骨架并排播放，拖动时间轴对照。左侧显示原始检测线，缺失点不连线，右侧是处理后的标准骨架。点击「在 Blender 中播放三维角色」查看实际蒙皮效果。
3. 用「跳到下一处待复核动作」核对手腕、脚踝漏检和快速动作修正。快速打斗模式下，只有相邻帧间隔小于 60 毫秒、双侧肢段长度同时异常且互换后同时符合邻帧位置与肢段长度时，才交换单帧的左右腕或踝点。长时间遮挡及身份混淆仍需人工复核。quality.json 的 occluded 表示缺少观测，corrected_crossings 记录修正，均为从 1 开始的原片帧号。mapping.json 保存最终映射。匹配数量不能代表视频识别准确率。

## 第一次使用

1. [下载源码 ZIP](https://github.com/Aqiao021/motion-capture-kit/archive/refs/heads/main.zip)，解压到有写入权限的本地文件夹。准备 64 位 Python 3.12（含 Tk 和 pip）。
2. 双击 `start.cmd`。首次启动会在本目录创建独立的 .venv 并安装依赖。选取一段 MP4 或 MOV，建议先用 5–15 秒、单人、全身可见、固定机位的视频。
3. 需要编辑工程或 FBX 时，检查「Blender 程序」是不是 blender.exe 的完整路径。可手动浏览选择。需要把动作套在已有角色上时，再选取一份已绑定的 GLB 或 FBX。两个路径都留空时只导出 BVH 和检查数据。
4. 点击「提取动作」。首次识别会下载 [Google 官方 Full 模型](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task)。如果自动下载失败，可将该文件按原名 pose_landmarker_full.task 放到 start.cmd 旁。依赖和模型就绪后可离线使用。
5. 用时间轴检查源动作，切换侧视看膝盖和手腕。青色为角色左侧，橙色为右侧。点「打开本次输出文件夹」。双击 motion.blend 后选中 Capture 骨架，进入姿态模式，在动画摄影表或曲线编辑器中改关键帧。

## 动作与游戏交付

先选角色和 Blender。日常行走、踢腿、转身或跳跃用默认防滑。只有全程双脚留在原地时才勾「定桩」或加 `--planted`，例如原地深蹲。定桩会固定双脚的位置和朝向，不能用于踏步、转脚或腾空。使用平地、正面朝向、脚底贴近地面的直立角色。系统按目标腿长调整骨盆高度，以两段式逆运动学修正膝和踝，接地前后约 0.1 秒渐入渐出。控制器运行时的地形适配和水平速度匹配仍由游戏处理。

- 「快速打斗」建议配合原生 60 fps 和平滑 0.5–1。近反向抬臂时连续传递旋转，限制肘膝过折，短观测间隔内使用保形插值。点复核按钮可定位手脚速度峰值。
- game.json 使用从 1 开始的输出帧号。events 的 start、peak、end 是相对髋部的加速段起点、峰速、减速段终点。time_s 可辅助在引擎内放置事件，projected_m_s 是近端到末端各段相对速度沿峰速方向的投影。负数表示反向贡献。仅描述源骨架的运动，不能换算成肌肉力量、碰撞或伤害。游戏命中帧需结合模型接触核对。
- 导出的 character.glb 带网格、骨骼与动作，可导入 Godot 4。Unity 先用 character.fbx 和 Generic 检查原烘焙，再按需配置 Humanoid。若要精确保留落脚，注意二次重定向、动画压缩和额外 IK 的影响。工程中的角色动作名为 Retarget。
- ground.json 记录目标脚踝各段的水平漂移、相对静止姿态的高度误差和骨盆最大下调量。game.json 中 contacts 来自源动作，target_contacts 和 target_mode 在角色烘焙时写入。检查实际鞋底可运行下方命令，输出同目录 sole.json。该检查要求有脚部权重且网格拓扑不变。无接地区间时统计整段。

```powershell
& "D:\Blender\blender.exe" -b --factory-startup --disable-autoexec "D:\takes\take-001\character.blend" --python-exit-code 1 --python checks/sole.py
```

### 动作与衣物复核

- 肩骨随抬臂和前伸联动，随后重新计算大臂的局部旋转，使大臂仍指向检测到的方向。升帧时仅对时间连续的片段做保形插值，跨遮挡仍用线性补帧。角色没有肩骨时无法复现全部肩部细节。
- 每次输出角色都会检查烘焙后的变形网格。即使关闭衣摆修正也会执行。耗时取决于面数和帧数。未适配角色可按分离网格的名称前缀（如 Skirt、Sleeve、Cape、Leg、Thigh、裙、袖、腿）检查服装与腿部。合并网格或缺少配对时显示未验证。
- 在 game.json 里查看 clothing.status。clear 只代表已检查组合未检出相交或下摆穿地超过 1 mm。review 表示需要人工复核。unverified 表示检查条件不足。保留文件用于修正。intersections.json 给出具体对象、输出帧号和相交三角形对数。网格接缝也可能触发提示。
- 点击「跳到下一处待复核动作」定位衣物问题，点击 Blender 播放按钮会停在对应角色的该帧。时间轴中 Cloth review 标记每段问题的起点。双人同时出现问题时优先打开第一人，第二人的工程在 actor-2 目录。

### 转身、急停和挥臂

桌面端选择「动态衣发」，或提供 --dynamic 和 --target、--blender。可与 --combat 合用。与 --drape 互斥。默认使用原接地检测，只有确定双脚全程不动才加 --planted。可按下列方式提取动作。

    python capture.py reach.mp4 --fps 60 --dynamic --combat --fabric auto --target actor.glb --blender blender.exe

- 在两份已适配的版型上，后摆或短裙使用低分辨率粒子网格，计算重力、拉伸、剪切、弯曲、腿部胶囊避让、地面限位及同片非邻接粒子的分离。结果驱动衣物骨骼。长袖仍分段跟随手臂，头发使用有角度限制的发骨惯性。自动布料沿用长袍轻纱、短裙棉布。手臂不套用深蹲专用的外展修正。
- 两脚同时接地时，根据上身各段相对首帧的位置变化，估算水平方向的配重修正，限幅后交给腿部 IK。此功能也作用于其他骨架。单脚和腾空时关闭，不推断真实地面反力。ground.json 记录最大修正量。动态模式还会按前臂方向对齐无指骨输入的手腕。
- 其他版型的衣发保持原绑定。此模式仍会调整适配版型的局部权重和服装内侧的腿部轮廓。使用角色副本，保留额外骨骼。mapping.json 的 garment.simulation 记录发骨转角、粒子数和约束修正次数，次数会计入每一步迭代，不能当作穿模帧数。请用 intersections.json 单独检查成品网格。
- 动态模式在已有发骨惯性之后，使用变形后的肩部、背部和袖子求取发束需要的空间，提前让位，再逐渐回落。mapping.json 内的 hair_clearance_mm 是各分区控制骨的最大修正量，L/R 为左右，F/B 为前后。修正骨以 Clear. 开头，导入引擎时请保留。此选项增加离线计算时间。
- 布片在子步内检查顶点与非相邻三角形的穿越。导出检查还会统计静止姿态包围盒相距超过 5 mm 的非相邻三角面发生的自交，报告名称以 / self 结尾。姿态接缝、已有重叠、距离更近的面不在这项统计之内。旧版的 11 组测试不包含新增的衣发接触和自交。
- 全部衣片之间、边对边连续碰撞、武器和单根发丝的碰撞尚未覆盖。高速大幅度动作仍须逐帧复核。用 python checks/movement.py output/turn 生成独立的 151 帧合成测试 BVH 和配置，输出目录须为新目录。

### 空手深蹲的衣摆修正

桌面下拉框可选自动、轻纱、棉布、厚布，命令行使用 --drape --fabric auto、silk、cotton 或 denim。自动模式给短裙选棉布，长袍选轻纱。预设调整跟随频率、阻尼和滞后上限。每帧内部细分积分，左右裙摆和两段袖子分别响应。这里模拟的是骨骼回摆，没有完整的布料自碰撞求解。

「深蹲衣摆」或 --drape 默认为关，启用后含定桩。仅对已适配的两份原始 GLB 拓扑有效。需要选择 Blender、角色和防滑，关闭打斗及道具。限定空手、全程双脚固定、平地深蹲。不要用于手部需精确接触或交叉的动作。模型不随仓库发布。

- pleated 通过分区控制骨使短裙随髋部屈伸抬起，调整上衣与裙腰的间距。robe 将长袖下垂、前襟和后摆分开处理。以阻尼弹簧产生滞后与回摆，烘焙为游戏可读的骨骼动画。
- 此模式会在输出副本上重新分配局部蒙皮、收窄部分衣物覆盖处的腿部网格、调整袖子所需的肘部空间与手掌间距。源 BVH 不变。检查 mapping.json 的 garment.status，baked 表示完成，unsupported 表示普通定桩回退。额外控制骨需在游戏导入时保留。
- 用 Blender 打开输出的 character.blend，运行 checks/garments.py 可在同目录生成 intersections.json。记录已配置网格对每帧相交的三角形对数。该测试不覆盖全部配饰、指节、所有布料自交或相邻采样点之间的运动。角色名称、网格分组、静止姿态或比例变化后需重新适配，不能直接套用其他模型。

## 双人、道具与三维预览（实验功能）

建议先做一次短片检查。用三脚架固定手机，尽量使用没有电子变焦和镜头切换的片段。快速动作优先改善照明并使用高帧率原片。提取完成后拖动预览旋转角度，按「跳到下一处待复核动作」逐项核查丢帧、身份、最低脚尖和异常位移。标记只说明需要查看，不等同于已经修复。

| 功能 | 如何使用 | 主要限制 |
|---|---|---|
| 双人 | 开启「双人」，两人全身同时入镜。首个有效画面按左右分配，后续根据躯干位置、速度、尺寸与服装颜色关联。第一人保存在本次目录，第二人在 actor-2 子目录，帧率相同。 | 穿同色服装或长时间互相遮挡可能交换身份。戴手套、背身、错位时尤其要复核。当前两人共享所选角色模板，各自独立生成工程。 |
| 固定机位三维位移 | 勾选后填写视频实际水平视场角。利用身体关节点的透视投影拟合平移，覆盖原地和横移设置。第二人的起始水平位置和深度相对第一人写入 BVH。 | 65° 是示例值。尺寸以人体模型为参考，不能当作真实测距。假定主点位于中心、镜头水平、无严重畸变。没有相机运动补偿。不开启时双人预览分开摆放，仅用于对照。 |
| 双色道具 | 在一个演出道具的握柄和远端分别贴醒目青色、洋红色标记，避开相同颜色的衣服与背景。单人模式保持同一只手持握，两个标记相距超过 12 个处理后像素。 | 只估算画面内方向。黄色预览线和 Blender 中的 PropDirection 空物体以腕部为支点，长度为示意值。无法由两个点恢复三维翻滚和真实长度。标记歧义时隐藏，双人模式逐帧判断握持人。控制物仅在 BLEND 中提供。 |
| 无标直杆 | 选择第一人的左手或右手，命令行用 --blade Left 或 --blade Right。画面中道具需细直、背景简单、明暗对比清楚。与双色道具互斥。 | 根据腕部附近的线状亮暗差拟合二维方向，交叉或不确定时可缺帧。容易受背景边缘、遮挡和透视缩短干扰，未验证实拍对打。 |
| 试配指权重 | --finger-skin 会开启补骨和手指追踪。仅在有指节动作、整只手新建指链、原手腕有足够网格权重时尝试。查看 mapping.json 的 finger_skin。 | 按展开的手部形状估计指骨，部分腕部权重分配给邻近指节。保留已有指链。分指位置、手套和袖口可能误分，导出前务必做握拳检查。 |
| 补辅助骨 | 指定 Blender 和已绑定的角色，勾选后为无子骨的手腕补指链、为缺少脚趾的脚添加控制骨。新增列表见 mapping.json 的 added_unweighted。 | 只在副本中操作。保留原蒙皮，新增骨默认不参与变形。需自行核对关节、启用 Deform 并分配顶点权重后才能带动网格。没有指节输入时不生成虚构握拳动作。 |
| 三维播放 | 提取后点击「在 Blender 中播放三维角色」，有目标模型时打开 character.blend，否则打开 motion.blend。第二人可打开 actor-2 下的工程。 | 编辑器内显示可旋转的实时骨架回放。网格预览依赖 Blender，使用已烘焙动作，不支持摄像头实时驱动。 |

例如，下方命令处理双人片段。请按拍摄参数替换 65。

```powershell
.\.venv\Scripts\python.exe capture.py duel.mp4 --duo --combat --fps 60 --hfov 65 --prop --fingers --blender "D:\Blender\blender.exe" --target hero.glb --complete
```

quality.json 中 identity_uncertain 和 camera.rejected 使用从 1 开始的源帧号。camera.median_error_px 为处理分辨率的重投影残差中位数，不能据此推断关节的三维精度。prop.endpoints_px 记录处理后的源帧像素坐标，prop.frames 为输出帧对应的弧度角，水平向右为零，向上为正。检查前先保留原始视频和质量记录。

## 怎样选择动作模式

| 场景 | 推荐设置 | 注意事项 |
|---|---|---|
| 下蹲、站立、起跳 | 默认开启脚底防滑 | 从脚尖高度、速度和脚踝位置判断接地，再用两段腿骨的逆向运动学修正。离地时淡出。平地为假设，楼梯、滑冰和刻意滑步建议关闭。 |
| 挥剑、踢腿、快速抬臂 | 勾选快速打斗，建议原片和输出均为 60 fps，平滑 0.5–1 | 快速运动降低平滑，较慢时恢复。单帧偏移且骨长异常时剔除离群点。双人和带标记的道具需要分别开启相应选项。 |
| 手势、握拳 | 勾选手指追踪，手掌朝向镜头并尽量靠近 | 首次需下载 [Hand Landmarker](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task)，可手动放在 start.cmd 旁。分别记录左右手有效帧。远景、手套或武器遮挡会漏检。 |

手部通过画面中的身体手腕位置分配左右，交叉时无法确定归属的帧会跳过。每只手用 21 个三维关键点估算手掌朝向和 15 个指节旋转。短暂丢失会插值，距有效样本约 150 毫秒后回到默认指姿。如果两只手各自都不足 2 个有效帧，就导出身体骨架。手势追踪依赖同一画面的身体定位，不支持单独拍手。

## 角色自动匹配

支持单套人形骨架的 GLB、FBX。导入时只读取原文件，校验骨骼名称和父子关系，按腿长缩放髋部位移，再根据静止姿态、角色朝向与骨轴调整旋转并逐帧烘焙。可识别常见的 Mixamo 前缀、UpperArm.L、Arm_L、J_Bip_L_UpperArm 等命名形式，具体规则见 [rigmap.py](rigmap.py)。

必须能匹配 Hips、Spine、Head 和左右大臂、前臂、手、大腿、小腿、脚共 15 根。胸、肩、颈、脚趾与手指按需映射。缺少主骨、同名候选歧义或父子层级冲突时停止角色烘焙并保留源 BVH。检查 mapping.json 的 missing_required、hierarchy_errors 和 omitted。骨架缺少指节时仍可制作身体动画，完整手部数据留在源动作中。未绑定的网格、多个骨架、特殊控制器和非人形结构需要先处理。使用常规直立 A 或 T 静止姿势，避免负缩放。

## 选择参数

| 参数 | 推荐用法 |
|---|---|
| 输出帧率 | 先用 30 fps。按源时间戳重采样，增加输出帧率只会插值，不会恢复未拍到的细节。 |
| 平滑 | 0 关闭额外平滑，1 约为 40 毫秒高斯标准差。挥剑等快速动作试 0.5，静态动作抖动可试 1.5。 |
| 保留画面横移 | 默认关闭，保留髋部上下起伏，游戏控制器负责水平移动。机位固定且需要侧移时开启。镜头移动也会被当作人物移动。 |

## 拿到结果后

默认在 output 下为每次提取新建一个 take 目录。素材和动作数据只在本机处理。需要共享时请自行检查授权，尤其是中间数据。

| 文件 | 用途 |
|---|---|
| motion.bvh | 固定骨长的 21 骨骼或含手指的 51 骨骼 T 姿态源骨架，单位米。Y 向上，旋转通道 ZXY，根节点 Hips。可在 Blender 按 -Z Forward、Y Up、比例 1 导入。 |
| motion.blend | 可选。含从第 1 帧开始的骨骼关键帧和 Capture 动作。 |
| motion.fbx | 可选。已烘焙的动画骨架，不含角色网格。用 Blender 重新导入检查时将动画偏移设为 0。 |
| character.blend、character.fbx、character.glb | 指定目标角色且成功匹配后生成，带角色网格和动画。界面预览仍显示源骨架，请打开 character.blend 检查角色。 |
| mapping.json | 源与角色骨骼名的对应关系及缺失项。 |
| quality.json | lost_frames 和 interpolated_by_landmark 记录从 1 开始的源帧号。lowest_toe_frame 是输出帧号，min_toe_height_m 为最低脚尖高度估算。contacts 列出源骨架的接地输出帧区间与修正前后脚尖水平包围框对角线长度（毫米）。hand_frames 为左右手源帧数，rejected_spikes 为打斗模式剔除的源帧。 |
| landmarks.npz | time、world 和 pixels 分别是每帧相对秒数、原始模型空间点与缩放后画面的像素点。低置信度位置记为 NaN。开启手部模式后 hands 额外存储两手的局部三维关键点（Y 向上）。 |

**Unity 交接**　将 FBX 拖入 Assets。若角色使用 Humanoid，将源动画和目标角色分别配置为 Humanoid，在 Configure 里核对躯干、上下臂、手、腿、脚及左右映射和 T 姿态。两个 Avatar 都有效后再把动作片段放进角色 Animator 测试。原地动作由角色控制器移动，避免再叠加根水平位移。若使用自定义骨架或映射不通过，先在 Blender 中完成骨骼重定向和烘焙。试配只处理局部手指，未自动绑定全身、校正衣摆、头发或道具接触。

**质量复核**　先看脚尖最低帧和补帧密集区。源第 i 帧对应的输出帧约为 `1 + round(time[i-1] * fps)`，超过末帧取末帧。躯干有效帧不足 60%、连续缺失超过半秒或必要关节点几乎不可见时会停止。局部遮挡使用插值，长时间遮住手脚可能得到不可信的姿势。默认关闭深度估算。快速转身、侧身、遮挡、脚滑、绕骨轴扭转和多人交错需人工检查。源骨架与目标角色分两步锁脚。角色比例、鞋底厚度及地形均会影响最终接地，请在目标模型上复核。未实现面捕和自动无缝循环。

## 命令行与验证

先在仓库根目录运行启动器完成安装。以下命令适用于 PowerShell。

```powershell
.\.venv\Scripts\python.exe capture.py "D:\clips\squat.mp4" --fps 30 --smooth 1
.\.venv\Scripts\python.exe capture.py "D:\clips\step.mov" --travel --blender "D:\Blender\blender.exe" --output "D:\takes"
.\.venv\Scripts\python.exe -m unittest -v
.\start.cmd --check
```

使用 --combat 开启快速打斗，--fingers 开启手指，--no-foot-lock 关闭默认防滑。用 --target 指定一个模型，需同时提供 --blender。以下命令会为角色烘焙挥击动作。

```powershell
.\.venv\Scripts\python.exe capture.py swing.mp4 --fps 60 --combat --fingers --blender "D:\Blender\blender.exe" --target hero.glb
```

上方 start.cmd --check 会联网获取公开深蹲测试片段和 [MediaPipe 手势样本](https://storage.googleapis.com/mediapipe-assets/thumb_up.jpg)，检查时间、通道、髋部位移、动作变化和预览骨架。不会读取你的录像，测试临时文件自动清理。测试不包括交互体验或角色重定向。可查看[验收记录](docs/review.md)和 [Windows 自动检查](.github/workflows/motion.yml)。

## 开源选型与来源

- 实际依赖 [Google MediaPipe](https://github.com/google-ai-edge/mediapipe)（代码 Apache-2.0）及其 [Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker) 和 [Pose Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker)。使用视频模式的 33 点结果，在本项目实现骨架求解、补帧、时间重采样、导出和预览。模型从官方地址下载，仓库不分发权重。
- 对照过 [FreeMoCap](https://github.com/freemocap/freemocap) 的完整工作流与 [mediapipe-to-bvh](https://github.com/nlarion/mediapipe-to-bvh) 的格式目标。未复制两者源码。选择单镜头流程以便直接处理现有手机录像。
- 设计对照包括 [GVHMR](https://github.com/zju3dv/GVHMR)、[WHAM](https://github.com/yohanshin/WHAM) 和 [ByteTrack](https://github.com/FoundationVision/ByteTrack)。本项目未集成这些项目的代码和权重，采用独立实现的固定机位拟合与短时双人匹配。
- 视频读帧使用 [PyAV](https://github.com/PyAV-Org/PyAV)，数值运算使用 NumPy 和 SciPy。Blender 通过独立后台进程导入并烘焙。发布二进制安装包前需另行核对所带第三方组件和模型条款。
- 回归样片取自 [TensorFlow.js 模型测试数据](https://github.com/tensorflow/tfjs-models/tree/c731b9ebbd6f4c9e8bf99b0df76bbdbf9c25b07f/pose-detection/test_data)。[上游测试](https://github.com/tensorflow/tfjs-models/blob/c731b9ebbd6f4c9e8bf99b0df76bbdbf9c25b07f/pose-detection/src/blazepose_tfjs/blazepose_test.ts) 标注了 [原视频](https://www.pexels.com/video/woman-doing-squats-4838220/)。仅作测试，仓库不包含视频。

## 六击连招与骨架预览

用原创单人编排检查步法、躯干转动和衣物跟随。运行以下命令前，把最后的模型路径换成自己的已绑定人形角色，并使用尚未创建的输出目录。

```powershell
python checks/combo.py output/combo
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python blender_export.py -- output/combo/motion.bvh 30 hero.glb
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/combo_preview.py -- output/combo 1
blender -b --factory-startup --disable-autoexec output/combo/character.blend --python-exit-code 1 --python checks/sole.py
```

动作长 193 帧，30 fps，包含根位移和 9 段足部接触。左右手各 15 根指骨按出招收紧，目标角色缺少的指骨不会自动补齐。预览从导出的 GLB 读取骨架，右侧用 21 个主关节显示姿态，青色为角色左侧，橙色为右侧。最后一个参数为渲染步长，逐帧图片保存在 `rig/`。

`game.json` 的 events 按从 1 开始的帧号标出刺拳、直拳、摆拳、前踢、侧步刺拳和上勾拳的出招峰值（21、33、75、110、144、163）。这些标记可用于调整游戏判定窗口，未模拟对手命中或受力。该动作使用关键姿势和双段腿部逆运动学生成，不衡量真人视频识别精度。更换模型后需重新检查脚底和衣物，未知服饰会标记为 unverified。

## 握拳与拳靶

同时启用 `--fingers --combat` 时，从四指各自的指根到指尖距离与骨节总长估计闭合程度。四指都蜷曲时才逐渐混合握拳姿势，拇指沿拳面外侧收拢。长时间丢手仍会淡出。遮挡、握物和手势误识别仍需人工复核。重定向通过中指、食指与小指指根对齐掌面，缺失时继续使用原有映射。

重新生成六击连招后，可单独预览前 48 帧的左右直拳。

```powershell
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/pad_preview.py -- output/combo
```

预览适用于朝 Blender 负 Y 方向的角色。拳靶根据第 21、33 帧的双拳伸展位置预先摆放，此后只沿单轴运动。每帧读取圆形靶面范围内的手部蒙皮顶点，推动弹簧阻尼模型。输出为 `pad/` 图片序列和 `impact.json`。接触速度是表面采样值，不能换算为真实打击力。靶子没有反向驱动角色，也没有写入角色 GLB。连招的关键帧节奏调整仅用于演示，真人视频保留源时间轴。

GitHub Actions 的 Blender to Godot 工作流会上传 `power-combo`。其中 PadTest.mp4 展示公开测试骨架的常速和三分之一速近景，motion.bvh 与 character.blend 保留完整连招。测试模型由程序生成，不包含私人角色。复现视频的命令见 `.github/workflows/playback.yml`。云端参考渲染使用 --blend 从烘焙工程读取网格。对自己的角色运行时不使用 `--fixture`，以保留原有材质。

## 双人对练与游戏事件

`checks/duel.py` 生成两条面向各自正前方、30 fps、169 帧的原创动作。A 先试探，B 格挡后遭到追击，B 回击，A 退步后再连续两拳。双方共享第 1 帧，角色索引 0 为 A，1 为 B。每次尝试都先估算源骨架中指根沿前向的峰值速度（米每秒），再用 `exchange.Exchange` 叠加双方沿各自后方的速度。格挡时出拳方反震更大，直接受击时防守方后仰更明显。躯干按阻尼弹簧恢复，换脚和撤步按编排落地。速度系数为动画参数，不代表真实质量或打击力。

以下命令用于 Windows PowerShell。BVH 可以独立生成。完整双人预览和检测按同款 Ink 百褶裙角色的骨名、网格和比例校准，需要自备模型，使用 Blender 5.3 测试。不同模型需要修改 `checks/arena.py` 的区域映射和 `checks/duel.py` 的距离参数。

```powershell
python checks/duel.py output/duel
foreach ($actor in 'A','B') {
    blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python blender_export.py -- "output/duel/$actor/motion.bvh" 30 "Ink.glb"
    blender -b --factory-startup --disable-autoexec "output/duel/$actor/character.blend" --python-exit-code 1 --python checks/sole.py
}
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/arena.py -- --audit output/duel
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/arena.py -- --pairs output/duel
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/arena.py -- output/duel
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/verify_duel.py -- output/duel
```

在输出目录中打开 Duel.blend 或 Duel.glb。双人场景已经放好双方朝向与间距。游戏使用 `exchange.json` 的 events，按 (frame − 1) / 30 换算为秒。它只收录指定接触窗口内拳部顶点到目标表面距离不超过 6 毫米、偏差不超过两帧的事件。若两人蒙皮网格任何一帧相交，验收脚本会报错。检测按离散帧进行。反应在离线编排时生成，实时使用时应在确认接触后调用 strike，并每帧调用 advance，避免重复叠加烘焙反应。

## 双人训练场 · 兵器交锋与扫腿起身

两套原创训练甲共用 30 fps 时间轴。clash 第 22–25、62–66 帧是地面和腾空交锋，sweep 第 45 帧扫腿、第 61 帧落地，之后双手撑地起身。动作由编排、两段式 IK、重力轨迹和头部反震叠加生成。reaction.Recoil 支持逐步输入局部角速度增量，按秒积分，保留上次冲量。接触时机为预设，未做真人视频识别、全身布娃娃或布料求解。手套为整体外壳。

安装项目依赖并把 Blender 加入 PATH 后，在仓库根目录用 PowerShell 执行以下命令。输出目录需为新目录。已在 Blender 5.3.1 测试。

```powershell
python -m unittest test_stunt
python checks/stunt.py output/stunts
foreach ($clip in "clash","sweep") {
    blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/stunt_render.py -- "output/stunts/$clip"
    blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/verify_stunt.py -- "output/stunts/$clip"
}
```

每段可打开 Lab.blend 编辑，或导入 Lab.glb。单独用 A.bvh 和 B.bvh 时保留世界位移和共同起始帧。metrics.json 记录脚踝目标误差和棍轴距离（米）。surfaces.json 记录逐帧双方三角面相交、最低点及接触时段的顶点到对方表面距离采样。verified.json 记录 GLB 回读关节位置误差（毫米）。不检查同一角色内部、帧间穿越或更换外形后的碰撞。

## 双人夺棍与反夺

训练样例共 282 帧，30 fps。两次扫腿中间有换步和攻守交换。每人 51 个身体及手指关节，另有 18 个腰带和头盔尾饰关节。双手共享短棍坐标，握持期间固定握点，松手时独立打开拇指和四指。骨盆、躯干、颈部使用分时角速度冲量，四肢用 IK 补偿。饰带用 Verlet 积分、骨长约束、地面和身体代理碰撞。动作节拍由程序编排，未接入视频自动识别、实时全身刚体或通用布料求解。

在仓库根目录运行，需安装项目依赖和 Blender 5.3，输出目录请用新路径。

```powershell
python -m unittest test_relay
python checks/relay.py output/counter
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/stunt_render.py -- --relay output/counter
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/verify_relay.py -- output/counter
blender -b --factory-startup --disable-autoexec output/counter/Lab.blend --python-exit-code 1 --python checks/relay_detail.py
```

Lab.blend 为可编辑场景，Lab.glb 保留两套骨架和独立的 Staff 动画。单独的 BVH 不含短棍，须保留根位移。view 是全景，detail 是两个交接片段的特写。surfaces.json 记录双方表面相交、短棍接触穿插、每帧最低点和局部自碰撞。自检只覆盖手、腰带和尾饰与非连接部位，不覆盖指间、帧间或换装后的穿插。verified.json 记录 GLB 回读的关节与棍心位置误差，单位为毫米。

## 双短棍 · 力度训练

142 帧，30 fps。第 23、41、65、103 帧依次为下劈、反撩、反攻和腾空重劈。骨盆提前两帧转动，握棍手在交锋时停一帧，头部和躯干跟随反震，末段蓝方连续退步。训练动作按关键帧和 IK 编排，速度是相邻帧的棍尖位移除以帧时长，不能作为真实受力测量。两棍轴线按半径 17 毫米预留 3 毫米间隔。碰撞和自检范围同上，短棍绑定在手上，未做握棍手内部的指棍碰撞测试。

```powershell
python -m unittest test_strike
python checks/strike.py output/strike
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/stunt_render.py -- --strike output/strike
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/verify_relay.py -- output/strike
blender -b --factory-startup --disable-autoexec output/strike/Lab.blend --python-exit-code 1 --python checks/strike_close.py
python checks/strike_foley.py output/strike
```

使用新输出目录。view 按 30 fps，close 按 15 fps 顺序拼接，配套 Strike.wav 为逐帧同步的合成音效。交锋记录见 impacts.json。火花只出现在近景回放。

## 双短棍 · 虚招、闪避与反击

本段先以高位虚招引出防守，再横扫、俯身、反撩格挡、直刺侧闪和重劈击退。源 BVH 为 30 fps，闪避发生在第 28、80 帧附近。第 47、60、110 帧预设为格挡。落空保留挥棍速度和破风声，格挡才触发停顿、反震和撞击音。沿用双短棍训练骨架与检查范围。没有从真人视频自动推断招式或受力。

```powershell
python -m unittest test_evade test_strike
python checks/evade.py output/evade
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/stunt_render.py -- --strike output/evade
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/verify_relay.py -- output/evade
blender -b --factory-startup --disable-autoexec output/evade/Lab.blend --python-exit-code 1 --python checks/evade_wide.py
blender -b --factory-startup --disable-autoexec output/evade/Lab.blend --python-exit-code 1 --python checks/strike_close.py
python checks/strike_foley.py output/evade
```

使用新输出目录。Blender 将相邻四元数统一到同一半球，按 120 fps 插值，补偿帧间鞋底下沉并检查全部 565 个时点。Lab.glb 和 Lab.blend 使用相同时间轴，导入时保留根位移。verified.json 中带 _blend 的项目比较所有采样的关节位置，其他项目比较原始 BVH 时间点。evasion.json 的距离为棍轴到头部或胸部参考点的距离，基准仅冻结下潜高度或侧移横坐标。数值不能当作角色网格间隙或连续碰撞保证。

wide 以 60 fps 播放，接 close 以 30 fps 播放即为半速回看，两段配合 Strike.wav。view 保留 30 fps 侧面检查视角。

## 多机位拆招与双剑试演

在上面的双棍闪避样例完成后，用 Blender 5.3 和 PATH 中的 FFmpeg 生成七机位回放。使用新的输出目录。

```powershell
python -m unittest test_director
blender -b --factory-startup --disable-autoexec output/evade/Lab.blend --python-exit-code 1 --python checks/director.py -- output/cinema
python checks/package_angles.py output/evade output/cinema
```

Angles.html 内嵌双棍视频，可离线通过 1–8 切换导演剪辑、固定全景、低位横移、俯视、肩后、环绕、反打和交锋特写。左右方向键逐帧检查，空格播放或暂停。需支持 H.264 和 AAC 的浏览器。Director.blend 的时间轴标记绑定到相机，反打只供手动查看。cuts.json 的镜头起点从零开始，按每秒 30 格记。打击震动只加在交锋特写机位。

双剑段用相同的七台相机。以下命令仅渲染导演剪辑选中的帧。移除两个 --edit-only 可以生成全部机位 MP4。

```powershell
python checks/blade.py output/sword
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/stunt_render.py -- --strike output/sword
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/verify_relay.py -- output/sword
python checks/strike_foley.py output/sword
blender -b --factory-startup --disable-autoexec output/sword/Lab.blend --python-exit-code 1 --python checks/director.py -- --edit-only output/blades
python checks/package_angles.py output/sword output/blades --edit-only
```

双剑使用程序编排的 30 fps 训练骨架，每个源帧重复两次输出 60 fps 视频。转髋踢击发生在第 41 帧，surfaces.json 的 kick 是鞋面顶点到对手网格的采样距离，单位为米。交锋特效基于预设事件和武器轴线。碰撞检测仅覆盖采样时点与指定部位，未做连续碰撞或真人视频剑术识别。

## 双剑连招与变速分镜

手工编排的双人测试段包含五次交剑和一次转身踢。两名角色共用一条时间线，九个镜头保持左右关系。剑光沿握剑骨骼带动的刃尖轨迹扫出，格挡火花和拟音跟随同一组接触帧。动作段用于检查动画和镜头，不需要摄像头。

在仓库根目录运行，使用 Python + NumPy + SciPy、Blender 5.3 与 FFmpeg，确保三个命令均在 PATH 中。请使用新的输出目录。

```powershell
python checks/blade.py --chain output/source
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/stunt_render.py -- --strike output/source
blender -b --disable-autoexec output/source/Lab.blend --python-exit-code 1 --python checks/cinema.py -- stock output/edit
python checks/cinema_foley.py output/edit
ffmpeg -framerate 30 -start_number 1 -i output/edit/frames/%04d.jpg -i output/edit/Duel.wav -c:v libx264 -crf 15 -pix_fmt yuv420p -c:a aac -movflags +faststart output/edit/Cinematic.mp4
```

- `Duel.glb` 保留 142 帧原速动作、两套 69 骨骼和同一条双人动画。导入时保留双方的相对位置。武器随握剑手移动。
- `Cinema.blend` 包含 341 帧变速剪辑、相机标记、轨迹形态键和火花。要调整速度与构图，修改 `checks/cinema.py` 中的 knots 和 shots，重新生成。拟音单独保存在 WAV 中。
- `timeline.json` 中帧号从 1 开始。交剑发生在成片第 48、75、141、171、252 帧，踢击在第 100 帧。
- 完整生成会检查角色间网格相交，原速每秒采样 300 次，剪辑版逐帧检查。报告为 `source_check.json` 和 `collisions.json`。检查不覆盖单个角色自身穿插、连续时间碰撞或游戏引擎内插值差异。
- `stock` 使用公开的程序化练习模型。替换为本地 Ink 角色的 character.blend 路径即可使用专用头部适配和练功服。原始角色资产未随仓库发布，部件名和静止姿势约定见 `checks/costume.py`。只需预览时，在 stock 前加 `--sample`，跳过完整检查和导出。

不加 `--chain` 时保留原有三次交剑的版本，使用原有 director.py 镜头流程。

## 腾身避扫与压剑角力

这段手工编排的双人练习可单独生成。在根目录运行下列命令，依赖同上。替换 stock 为本地 Ink 的 character.blend 路径可启用三束马尾和两片后摆。

```powershell
python checks/weight.py output/weight
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/stunt_render.py -- --strike --no-preview output/weight
blender -b --disable-autoexec output/weight/Lab.blend --python-exit-code 1 --python checks/cinema.py -- stock output/cut
blender -b --disable-autoexec output/weight/Lab.blend --python-exit-code 1 --python checks/cinema.py -- --master stock output/study
python checks/cinema_foley.py output/cut
python checks/cinema_foley.py output/study
foreach ($d in 'output/cut','output/study') {
    ffmpeg -framerate 30 -start_number 1 -i "$d/frames/%04d.jpg" -i "$d/Duel.wav" -c:v libx264 -crf 15 -pix_fmt yuv420p -c:a aac -movflags +faststart "$d/Duel.mp4"
}
```

原速第 18 帧踏步突刺，第 27 和 37 帧连续压剑，第 37–52 帧两剑保持交叉并反复压低、顶起。第 63–81 帧转体避扫，第 88 帧接剑，第 105 帧破防，蓝方换脚后撤。按 30 fps 播放，时间轴从 1 开始。

- cut 输出原速 Duel.glb、变速 Cinema.blend、时间映射、网格检查和剪辑画面。study 仅输出固定机位画面和时间映射，方便对照脚步。请分别生成拟音。
- 通过腿长和支撑脚位置限制骨盆高度。飞行高度按重力抛物线计算，转身改变全身朝向。发束与后摆使用六节骨链，惯性与约束在原速下计算，随剪辑同步重采样。
- 剑刃交叉采用预先设计的双人位置和安全间隙，反震与失衡是编排动作。未实现实时接触力求解、自由对战或逐根头发模拟。测试命令为 `python -m unittest test_weight`。

## 双人换手识别与夺剑反击

视频输入运行 `python capture.py duel.mp4 --duo --combat --prop --fps 30`，或在桌面端同时选中双人、快速打斗和双色道具。使用固定机位和单件双色标记的演出道具。程序按躯干尺度比较四只手腕与青色握柄的距离和相对运动。相近的手、缺失的标记、身份不确定和未连续确认的帧会留空。两人的 game.json 和 quality.json 都记录 ownership 区间，帧号从 1 开始，null 表示无法确认。双人模式支持换手，单人模式仍选一只手。画面只能测到二维方向，不能自动还原空中剑的三维轨迹或判断招式。

另附一段手工编排的双人练习。前半段沿用腾身避扫，后半段改为格挡、击飞、左手接剑和双剑反击。原速第 89 帧蓝方放手，第 109 帧红方接住，第 122 帧反击。CapturedSword 是一件独立的动画物体，位移和旋转写入 Duel.glb 与 Cinema.blend，单独读取 BVH 不含道具。刃部检查排除了剑柄和护手。

```powershell
python checks/disarm.py output/parry
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/stunt_render.py -- --strike --no-preview output/parry
blender -b --disable-autoexec output/parry/Lab.blend --python-exit-code 1 --python checks/cinema.py -- stock output/reversal
blender -b --disable-autoexec output/parry/Lab.blend --python-exit-code 1 --python checks/cinema.py -- --master stock output/raw
python checks/cinema_foley.py output/reversal
blender -b --disable-autoexec output/raw/Cinema.blend --python-exit-code 1 --python checks/project_handoff.py
python checks/benchmark_handoff.py output/raw
```

后两步在固定机位画面叠加投影色标，编码为视频再由 capture.frames 解码，在已知腕坐标条件下检查道具归属。benchmark.json 分开统计正确、误认和离手未分配帧。标记未模拟真实遮挡，本测试不测人体检测、双人身份识别或真人动捕精度。可运行 `python -m unittest test_handoff` 做小型回归测试。

## 无标记直剑、贴身拆招与连续交接

在桌面端勾选双人，把无标直杆设为“双人自动”，关闭双色道具。命令行可用 `python capture.py take.mp4 --duo --combat --blade Auto --fps 30`。适合固定镜头、四只手腕可见、画面中仅一件对比明显的直剑或直杆。两人同时接触一把剑时，game.json 的 ownership 会用加号连接两只手，如 `1.RightHand+2.LeftHand`。不确定帧为 null。侧身遮挡、运动模糊、背景栏杆、剑身对着镜头和多件武器都可能造成误判。

检测器从人体腕点附近寻找亮、暗细长线条，结合轴向长度、手腕相对偏移和连续帧的手间距判断归属。它只估计画面内的方向和握持状态。自动模式依赖前后帧，适合离线处理。单人指定手和双色模式仍可用。

### 生成空手夺剑样片

样片由程序编排。红方空手侧闪并与蓝方拆招，第 58 至 82 帧两手共握同一柄，随后红方持剑反击，蓝方失衡倒地。仅有一件剑物体。游戏文件使用含独立剑轨道的 Duel.glb，两份 BVH 只保存人体及附属骨链。剪辑工程 Cinema.blend 与原速时间轴不同，映射见 timeline.json。

```powershell
python checks/clinch.py output/bind
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python checks/stunt_render.py -- --strike --no-preview output/bind
blender -b --disable-autoexec output/bind/Lab.blend --python-exit-code 1 --python checks/cinema.py -- stock output/edit_bind
blender -b --disable-autoexec output/bind/Lab.blend --python-exit-code 1 --python checks/cinema.py -- --master stock output/raw_bind
python checks/cinema_foley.py output/edit_bind
blender -b --disable-autoexec output/raw_bind/Cinema.blend --python-exit-code 1 --python checks/project_handoff.py
ffmpeg -framerate 30 -i output/raw_bind/frames/%04d.jpg -vf scale=960:426 -pix_fmt yuv420p -crf 15 output/raw_bind/study.mp4
python checks/benchmark_clinch.py output/raw_bind
```

固定机位回测直接解码无色标视频，仅向识别器提供已知的肩、髋、腕投影。剑的投影和编排时序只用于评分。每帧必须同时满足持剑人、左右手、共握状态完全一致，以及有向剑轴误差不超过 5 度。未识别帧也计入分母。evaluation.json 记录逐帧角度误差与失败帧。不同角色和机位会影响结果。样片回测无法推断真人视频中的人体跟踪精度或三维剑尖位置。
