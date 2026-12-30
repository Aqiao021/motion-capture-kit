# 真人视频动作提取器

用手机拍一个全身动作，在 Windows 上生成可编辑的骨骼动画。适合先试做挥手、下蹲、起跳和原地跑步，再把动作重定向到角色。支持 Windows 桌面界面和命令行，可直接在 Blender 中继续编辑。

## 第一次使用

1. [下载源码 ZIP](https://github.com/Aqiao021/motion-capture-kit/archive/refs/heads/main.zip)，解压到有写入权限的本地文件夹。私有仓库需要先登录有权限的 GitHub 账号。准备 64 位 Python 3.12（含 Tk 和 pip）。
2. 双击 `start.cmd`。首次启动会在本目录创建独立的 .venv 并安装依赖。选取一段 MP4 或 MOV，建议先用 5–15 秒、单人、全身可见、固定机位的视频。
3. 需要编辑工程或 FBX 时，检查「Blender 程序」是不是 blender.exe 的完整路径。可手动浏览选择。需要把动作套在已有角色上时，再选取一份已绑定的 GLB 或 FBX。两个路径都留空时只导出 BVH 和检查数据。
4. 点击「提取动作」。首次识别会下载 [Google 官方 Full 模型](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task)。如果自动下载失败，可将该文件按原名 pose_landmarker_full.task 放到 start.cmd 旁。依赖和模型就绪后可离线使用。
5. 用时间轴检查源动作，切换侧视看膝盖和手腕。青色为角色左侧，橙色为右侧。点「打开本次输出文件夹」。双击 motion.blend 后选中 Capture 骨架，进入姿态模式，在动画摄影表或曲线编辑器中改关键帧。

## 怎样选择动作模式

| 场景 | 推荐设置 | 注意事项 |
|---|---|---|
| 下蹲、站立、起跳 | 默认开启脚底防滑 | 从脚尖高度、速度和脚踝位置判断接地，再用两段腿骨的逆向运动学修正。离地时淡出。平地为假设，楼梯、滑冰和刻意滑步建议关闭。 |
| 挥剑、踢腿、快速抬臂 | 勾选快速打斗，建议原片和输出均为 60 fps，平滑 0.5–1 | 快速运动降低平滑，较慢时恢复。单帧偏移且骨长异常时剔除离群点。单人拍摄，不能追踪第二个对手或剑尖。 |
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
| character.blend、character.fbx | 指定目标角色且成功匹配后生成，带角色网格和动画。界面预览仍显示源骨架，请打开 character.blend 检查角色。 |
| mapping.json | 源与角色骨骼名的对应关系及缺失项。 |
| quality.json | lost_frames 和 interpolated_by_landmark 记录从 1 开始的源帧号。lowest_toe_frame 是输出帧号，min_toe_height_m 为最低脚尖高度估算。contacts 列出源骨架的接地输出帧区间与修正前后脚尖水平包围框对角线长度（毫米）。hand_frames 为左右手源帧数，rejected_spikes 为打斗模式剔除的源帧。 |
| landmarks.npz | time、world 和 pixels 分别是每帧相对秒数、原始模型空间点与缩放后画面的像素点。低置信度位置记为 NaN。开启手部模式后 hands 额外存储两手的局部三维关键点（Y 向上）。 |

**Unity 交接**　将 FBX 拖入 Assets。若角色使用 Humanoid，将源动画和目标角色分别配置为 Humanoid，在 Configure 里核对躯干、上下臂、手、腿、脚及左右映射和 T 姿态。两个 Avatar 都有效后再把动作片段放进角色 Animator 测试。原地动作由角色控制器移动，避免再叠加根水平位移。若使用自定义骨架或映射不通过，先在 Blender 中完成骨骼重定向和烘焙。本工具没有替目标角色自动蒙皮或校正衣摆、头发、武器接触。

**质量复核**　先看脚尖最低帧和补帧密集区。源第 i 帧对应的输出帧约为 `1 + round(time[i-1] * fps)`，超过末帧取末帧。躯干有效帧不足 60%、连续缺失超过半秒或必要关节点几乎不可见时会停止。局部遮挡使用插值，长时间遮住手脚可能得到不可信的姿势。单镜头不恢复前后位移，尺度为估算；快速转身、侧身、遮挡、脚滑、绕骨轴扭转和多人交错需人工检查。锁脚在源骨架上执行。角色比例、鞋底厚度及地形均会影响最终接地，请在目标模型上复核。未实现面捕和自动无缝循环。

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
- 视频读帧使用 [PyAV](https://github.com/PyAV-Org/PyAV)，数值运算使用 NumPy 和 SciPy。Blender 通过独立后台进程导入并烘焙。发布二进制安装包前需另行核对所带第三方组件和模型条款。
- 回归样片取自 [TensorFlow.js 模型测试数据](https://github.com/tensorflow/tfjs-models/tree/c731b9ebbd6f4c9e8bf99b0df76bbdbf9c25b07f/pose-detection/test_data)。[上游测试](https://github.com/tensorflow/tfjs-models/blob/c731b9ebbd6f4c9e8bf99b0df76bbdbf9c25b07f/pose-detection/src/blazepose_tfjs/blazepose_test.ts) 标注了 [原视频](https://www.pexels.com/video/woman-doing-squats-4838220/)。仅作测试，仓库不包含视频。
