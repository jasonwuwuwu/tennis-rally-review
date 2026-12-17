# 运行与交付

## 跨 Agent 使用

解压后保持 tennis-rally-review 整个目录。支持 SKILL.md 的工具可导入该文件夹，具体安装位置由宿主决定。通用编程 Agent 可以直接读取 SKILL.md 并执行命令。脚本不读取 Codex 配置，不需要 OpenAI 密钥或特定模型账号。Agent 自身的联网、代码执行、文件大小和浏览器权限仍由运行平台决定。

在技能目录中运行。测试环境为 Python 3.12。建议使用独立虚拟环境。已装好依赖可跳过第一行。

```sh
python -m pip install -r scripts/requirements.txt
python scripts/autodraft.py --check
python scripts/autodraft.py "input.mp4" --out "review"
python scripts/autodraft.py "A的复仇局_10月27日_小王vs小李.mp4" --title "A的复仇局" --date "10/27" --p0 "小王" --p1 "小李" --left B --out "review2"
```

没有命令行视频输入时，运行 python scripts/autodraft.py --out "reviews" --open，脚本仅监听 127.0.0.1。选择视频后可以切换期望的初始视图。关闭服务用 Ctrl+C。文件传至运行本脚本的进程，不会转发给外部服务。服务重启后原链接失效，已生成的报告保留在输出目录。新视频用页面的“换视频”或重新回到上传页。

## 统一报告

- 每段素材使用 assets/review.html、review.css 和同一组脚本。横屏自动取景，可点“全景”切换。精简版显示原片比例，专业版显示动作近景、球路、热力图、侧视图和逐拍建议。两个版本共用一条时间轴，切换时无需重新分析。独立 HTML 默认打开精简版，自动播放原片、可用的慢放与球路对比，最后停在总结。点击画面或按空格暂停。地址末尾加 `#pro` 或 `#perspective` 可直接打开专业版透视视角，加 `#top` 打开专业版俯视视角。
- 专业版默认从和精简版相同的虚拟斜侧机位查看球路，下方是跑位与落点。点击“俯视”后按击球者方向查看。轨迹与视频按帧同步。有高度估计时，彩色实线表示已飞过的弧线，浅色虚线表示它在地面的投影。斜后方画面是根据单机位数据绘制的虚拟视角。
- 主结果是打开复盘.html。复盘数据.json 和逐拍.csv 与页面逐拍对应。标注.json 及 review.json 保留识别原始数据供编辑与视频渲染。校对记录.json 仅在提供校对数据时生成。若需修正，优先使用 [校对流程](anchors.md)。可选 --editor 额外输出旧式标注校正工具，校正页不作为用户的复盘入口。
- 画面中的轨迹按原片时间显示。实线连接可见球位，虚线标出短时补点。俯视和透视的轨迹是站位到首跳之间的空间参考。只将地面点投影到球场。俯视与热力图按击球方朝上统一方向，透视与跑位图按原机位保留双方。点击重叠落点可轮流回看。没有首跳时不显示虚构的落点和数字。
- 球速是水平距离除以飞行时间。自动球路根据站位、击球附近的球和首次弹地估计。侧视参考在两端高度和时间可用时，以重力曲线示意，不单独测量空气阻力和旋转。没有高度线索时只画地面投影。落点、出界和过网信息不用于判罚。
- 手腕和拍框分别处理。默认用持拍腕相对肩的画面位移及标定比例估计腕速，证据不足时不显示速度。单机位的上提或下切线索可用于推测旋转倾向，不能单靠手腕和拍头换算转速。模型另用可见球心和场地标定估计上下旋分量，详见 [转速说明](spin.md)。提供核对过的拍框中心时报告拍头投影速度，未标定的拍框位移只用 px/s。严格区分画面像素速度、腕部运动和不同机位的真实挥拍速度。
- 球员 A 为画面近端，B 为远端。低机位主要识别近端，人员速度为横移分量。默认右手，--left A、--left B 或 --left AB 可指定左手。换边或切换机位时宜分段处理。
- 标准模式细化击球时的关节。--fast 跳过二次校正，可能漏掉小球与首跳。--no-pose 和 --no-audio 分别关闭关节和音轨辅助。保持画面清晰、固定帧率、场线和双方全身入镜有助于识别。
- --out 指定输出目录。已有同名结果会复用或自动另存，不覆盖用户的其他文件。--fresh 强制重算。--lite 不内嵌原片，回看时需选择同一原片。仅需分析数据时同时加 --report-only。通常将不超过 192 MiB 的可播放原片或兼容预览嵌入 HTML。对 HEVC 等编码或大文件尝试制作 H.264 兼容预览。过长、过大或转换受限时可能需要重新选择原片。分享报告等于分享其中的视频。
- 对短片会检查容器时间戳，发现明显的变帧率时先转为同步预览再分析。变帧率素材需要内嵌预览。校对请按报告的帧率和时间定位。建议把长比赛按回合切分。
- 上传、命令行分析及重新校对默认都会在各自的目录生成「精简版.mp4」和「逐拍球速.png」。每段提供独立的 MP4 下载链接。复盘页的按钮直接保存当前成片。上传页面的「本次复盘与下载」可以逐条取回此前的成片，服务关闭后使用各段的本地结果文件夹。命令行加 `--report-only` 可跳过导出。成片超过 96 MiB 或合并页面预计超过 240 MiB 时，保留同目录「精简版.mp4」供下载。
- 另存一份成片时使用 `python scripts/movie.py "review" --out "film.mp4" --poster "summary.png"`。每页总结最多 30 拍，PNG 保存第一页。没有嵌入视频的报告需要附加 `--source "input.mp4"`。没有可靠击球的报告仍可回看原片，暂不输出成片。下文的 render.py 适合已有独立锚点的进阶流程。脚本导出中文叠字需要可用的中文字体，可用环境变量 RALLY_FONT 指向本机中文字体。

## 从工作台标注继续

```sh
python scripts/from_tags.py input.mp4 tags.json review.json
python scripts/render.py input.mp4 review.json result.mp4
```

转换器保留已纳入初稿的拍次、手动确认的拍次、骨架、速度和首跳坐标，跳过未纳入的候选。自动标注会按画面中的实际场地校准信息还原。手动标注无场地数据时可传 `--court x1 y1 x2 y2 x3 y3 x4 y4`，按远端左、远端右、近端右、近端左提供原片像素中的单打角点。只投影每次击球后的第一个地面落点。没有可靠场地数据时留空。提供 replays 时骨架和拍头在慢放中显示，留空则直接显示在原速段。

## 从原片和关键位置开始

```sh
python scripts/scan.py input.mp4 sound.json --audio-only
python scripts/scan.py input.mp4 candidates.json --start 0 --end 14
python scripts/motion.py input.mp4 0 840 motion.json
python scripts/prepare.py anchors.json review.json --motion motion.json --motion-first 0
python scripts/render.py input.mp4 review.json output.mp4
```

- scan 用秒划定区间。sound 是原片帧号与强度。frames 是逐帧候选，每项为 x、y、颜色分和面积。按 source_size 与 size 的分轴比例换回原片。球衣、广告牌可能误检。
- motion 依据相邻帧的亮度差提取运动候选。起始帧包含，结束帧不含，840 适用于 60 fps 的 14 秒片段。每项为原片 x、y、亮度差和面积。
- prepare 接受已确认的稀疏锚点和可选运动候选。--motion-first 是 motion 起始帧，默认取 first。相邻锚点时间差不超过 --gap 秒时插值，默认 0.18 秒。在插值点 --radius 像素内尝试匹配运动，默认 5.2。它不会自动判定触球和弹地，轨迹转折处需有锚点。不要跨越剪辑或长遮挡。
- 进阶锚点流程中，给 prepare 加 `--video input.mp4` 并为对应 shots 提供 box，即可调用包内 RTMPose-m。可用 `--model model.onnx` 选择兼容的 COCO 17 点 SimCC 权重，输入 192 × 256，分轴倍率 2。可用 `--no-pose` 跳过。常规的 autodraft 流程会自动找人和取框。

## 复盘 JSON

所有帧号从 0 开始，像素位置以解码后原视频左上角为原点，x 向右，y 向下。

| 字段 | 约定 |
| --- | --- |
| title、event、round、date | 赛事名、赛事级别或系列、轮次和当地日期。无法确认的文字可留空 |
| players | 近端、远端两个显示名，换边后切分片段 |
| score、source、credit | 起始比分或练习目标、来源与估算说明、片尾赛果或总结。全场赛果经核实后可加 result 取 true |
| size、fps、first、last | [宽, 高]、帧率、原速首帧、原速末帧，含末帧 |
| shots | 每一项有 frame、side、stroke、note。按时间递增。side 取 0 近端或 1 远端 |
| shots 中可选的 bounce | [首跳帧号,u,v]，单打左上角 [0,0]，右下角 [1,1]。对应球位另放入 ball |
| shots 中可选的 racket | 拍框中心的 [绝对帧号,x,y] 数组，按时序排列 |
| shots 中可选的 box | 触球时 [人体中心 x,中心 y,像素宽,每帧横移,每帧纵移,半窗帧数]，高度按宽度的 4/3 计算 |
| ball | [绝对帧号,x,y] 数组。prepare 前可以稀疏，render 只显示已有帧，缺帧断线 |
| 可选的 pose | 键为帧号字符串。值依次为左右肩、左右肘、左右腕、左右髋、左右膝、左右踝，共 12 个像素坐标，缺失位置用 null |
| replays | 例如 [[379,454,6]] 从第 379 至 454 帧半速回看，定格第 7 拍。第三项是从 0 起算的 shots 索引。无需慢放填 [] |

## 速度标注流程

带速度的画面使用单打场地坐标。场地长 23.77 米、宽 8.23 米，见 [ITF 网球规则第一条](https://m.itftennis.com/media/7221/2025-rules-of-tennis-english.pdf#page=5)。先确认球场单打线，区分双打边线和底线，检查发球线与中线的重投影。转播镜头平移或缩放时逐段校准，切镜时分段。运行以下命令前，先按画面准备标注。只导入工作台的视频与 JSON 不会自动生成测速所需的地面投影。

```sh
python scripts/court.py review.json floor.json speed.json
python scripts/pace.py speed.json shots.csv
python scripts/render.py input.mp4 speed.json annotated.mp4 --summary summary.png
```

`floor.json` 按原片像素填写。每行的第一列是绝对帧号。以下示例只演示字段格式和顺序，不能套用到其他素材。

```json
{
  "court": [[0,475,222,806,223,934,573,342,573]],
  "feet": [[[0,555,578],[6,557,578]],[[0,782,194],[6,781,194]]],
  "contact_floor": [[25,555,550]],
  "bounce_floor": [[25,48,664,280]],
  "pace_summary": true
}
```

- court 每行写帧号和四个单打角点，顺序为远左、远右、近右、近左。固定机位只写一行。移动镜头按帧定位角点，脚本在相邻校准帧之间做线性插值，覆盖全部标注时刻。
- feet 分近端和远端两个数组，每行写帧号及球员躯干中心对应的落地位置 x、y。结合髋部横向位置和支撑脚深度，排除腾空脚和迈步造成的跳动。平滑后建议每 0.1 秒至少一条，连续覆盖回合。遮挡时留空，轨迹缺口超过 0.25 秒会断开。跑速取约 0.5 秒内位移除以时长，端点处用最近的完整时间窗，跑速峰值仅统计有效窗口。移动距离沿平滑轨迹累加，区间从首拍触球到末拍首跳，末拍无首跳时截止末拍触球。发生断点时总距离留空。
- contact_floor 每行写对应的触球帧及触球点竖直投影在地面的位置 x、y。要以球场标定的相机射线配合击球站位、球拍触点的前后距离或合理的触球高度来估算。没有可靠深度就省略这一拍。不可把球心图片坐标或球员脚下直接当作触球位置。
- bounce_floor 每行写触球帧、首跳帧和首跳位置 x、y。已有正确 bounce 时可以省略。ball 数组负责画球，另行核对首跳帧的球心。球速取触球与首跳两处地面投影的直线距离，除以两帧之差对应的原片时间，再乘 3.6，单位为 km/h。球速按拍切换，半速回看不改变测量值。估计值受单机位深度、帧率、遮挡和转播运动影响。禁止将其作为官方雷达初速或判线依据。

已有球场坐标时可跳过 court.py。将 players_uv 写为近、远端两个 [帧号,u,v] 序列，在 shots 中添加 contact_uv [u,v] 和 bounce [帧号,u,v]。单打区远左为 [0,0]，近右为 [1,1]，界外坐标可超出 0 到 1。shots 的 insight 用于慢放补充数据解读。pace_summary 取 true 时，在 16 拍以内的单个回合末尾追加汇总图，pace_headline 可指定标题。长视频按回合输出，逐拍 CSV 不受拍数限制。

## 样例出处

2024 年 3 月 16 日印第安维尔斯大师赛男单半决赛，卡洛斯·阿尔卡拉斯对扬尼克·辛纳。场次可查[赛事方](https://bnpparibasopen.com/news/men-s-semifinals-alcaraz-rains-on-streaking-sinner-s-parade-returns-to-final)和 [ATP](https://www.atptour.com/en/news/alcaraz-sinner-indian-wells-2024-sf-report)。画面来自 Tennis TV，在[公开示例视频](https://github.com/Boyozcu/ComputerVisionTennisTracker/blob/9797362bfa7982867203b41323d0dbfddfb04f7f/tennis.mp4)开头截取首盘第 2 局 30–15 的这一分。技能包只含标注，无原始转播。

示例为 1280 × 720、60 fps、第 0 至 853 帧。源文件 SHA-256 为 `57aa7dbb12086a06de8d12a696eb526e6e05d850ce9a9ef53a568498cb03069d`。标注已包含可见帧的骨架、11 处估计首跳及双方场上位置，复现时可省略模型。样片按场线、网高和背景特征校准镜头变化，结合髋、肩、踝估计跑位。发球假设触球高度约 2.78 米，其余拍次按站位向前约 0.2 至 0.5 米估计触球深度。末拍在底线附近短暂与场线重叠，依据反弹前后的画面估计首跳在第 819 帧。新素材要独立校准。

```sh
python scripts/motion.py tennis.mp4 0 854 motion.json
python scripts/prepare.py references/indian-wells.json review.json --motion motion.json --gap 0.21
python scripts/pace.py review.json shots.csv
python scripts/render.py tennis.mp4 review.json annotated.mp4 --summary summary.png
```
