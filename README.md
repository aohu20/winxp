# Windows XP 桌面模拟器（Python / tkinter · 文件夹版）

整个 `WinXP/` 文件夹即为完整程序：`winxp.py`（约 7000 行，纯 Python 标准库 tkinter）＋ `assets/` 真实 XP 素材（官方壁纸、Luna 图标、XP 徽标、WAV 音效）＋ `wheels/` 真 IE 内核离线安装包（可选，约 152 MB）＋ `shots/` 运行截图。Windows / macOS / Linux 均可运行；素材缺失时会自动回退到内置矢量自绘。

## 运行

Windows 下在文件夹内打开终端运行 `python winxp.py`（或 `pythonw winxp.py` 不弹黑框）；想要原来的自绘卡通画风加 `--classic`。命令行方式（在本文件夹内执行）：

```bash
python winxp.py                       # 默认以 1024x768 窗口方式启动（不占满全屏），带开机启动画面
python winxp.py --size 1280x800       # 指定窗口大小（超出屏幕会自动缩小并居中）
python winxp.py --fullscreen          # 可选：全屏模式
python winxp.py --classic             # 可选：使用原来的手绘矢量画风（不加载 assets 素材）
python winxp.py --windowed            # 兼容旧参数，窗口模式本来就是默认
python winxp.py --no-splash           # 跳过启动画面
python winxp.py --shot shots          # 自动演示并批量截图到 shots/ 后退出（需 xvfb 或图形界面）
python winxp.py --save D:\xp_save.json  # 可选：指定存档文件位置（默认同目录 winxp_save.json）
```

要求：Python 3.8+，且自带 tkinter。`winxp.py` 与 `assets/` 目录必须在同一级（整个文件夹一起复制，不要只拿 `winxp.py`；也可用环境变量 `WINXP_ASSETS` 指定素材目录）。Pillow 为可选项：有 Pillow 时真实壁纸/徽标会按窗口尺寸平滑缩放，没有时壁纸按原始分辨率居中显示（其余图标直接使用预生成的 16/24/32/48/64 px PNG，不依赖 Pillow）；画图的“另存为 PNG”也用到 Pillow。Windows 下会自动用 `winsound` 播放 `assets/sounds/*.wav` 音效，其他系统静默跳过。

## 已实现功能

| 模块 | 说明 |
| --- | --- |
| 桌面 | 官方壁纸 11 张（Bliss / Azul / Autumn / Ascent / Follow / Friend / Moonflower / Radiance / Red Moon Desert / Tulips / Wind）、真实 XP 图标 12 个、拖动吸附网格、选中高亮、右键菜单（排列图标 / 刷新 / 新建文本文档 / 属性）、删除进回收站、回收站满时切换为“满”图标；桌面文件真实读写 `~/XP_Sim/桌面` |
| 任务栏 | 开始按钮、快速启动（IE / Media Player / 显示桌面）、任务按钮（点击最小化 / 恢复）、托盘（音量滑块弹窗、时钟与月历弹窗） |
| 开始菜单 | 双栏布局、头像栏、所有程序子菜单、注销、关闭计算机 |
| 窗口系统 | Canvas 自绘渐变标题栏与圆角、关闭/最大化/最小化、拖动、8 方向缩放、激活/非激活配色、层级管理 |
| 记事本 | 新建/打开/保存/另存为、撤销/剪切/复制/粘贴、自动换行、字号切换、F5 插入时间、状态栏行列、未保存关闭确认 |
| 计算器 | 四则运算、百分比、倒数、开方、正负号、退格、独立记忆 M 键、键盘输入 |
| 扫雷 | 初级/中级/高级、首次点击安全、零格扩散、旗/问号切换、计时与剩余雷数、笑脸重开、胜负判定、各难度最佳用时纪录（标题栏显示，写进存档） |
| 画图 | 铅笔/刷子/橡皮/直线/矩形/椭圆、28 色板（左键前景/右键背景）、5 档线宽、撤销、清空、另存为 PNG、坐标状态栏 |
| 命令提示符 | 虚拟文件系统，`dir/cd/cls/echo/ver/date/time/whoami/hostname/ipconfig/ping/type/tree/tasklist/systeminfo/title/start/help/exit`、上下键历史 |
| 资源管理器 | 我的电脑 / 我的文档 / 我的图片 / 我的音乐 / 回收站、虚拟磁盘与真实目录浏览、地址栏、后退/前进/向上、左侧任务面板 |
| Internet Explorer | 工具栏、地址栏、前进后退、刷新(F5)、收藏夹、滚动条；地址栏输入网址可打开**真实网页**（urllib 抓取 + 轻量 HTML 排版：标题/段落/列表/表格/粗斜体/链接/图片），输入关键词回车用必应搜索；保留本地欢迎页、必应搜索页、本地文件(file://)、无法显示网页(错误页)；不执行 JavaScript，遇到全靠脚本生成的站点（抖音、B站、微博等）显示“此网页需要 JavaScript”提示页；装了真 IE 内核（优先 Edge WebView2/wxPython，完整支持 HTML5、H.264/AAC 视频；未装时回退 PyQt6 + QtWebEngine/Chromium）后，http(s) 网址在 Windows 下用真内核**内嵌**在当前 IE 窗口页面区显示（其他系统回退为独立窗口），可显示抖音等脚本网页并播放视频；IE 工具栏的后退/前进/刷新/停止/主页、地址栏、窗口标题与地址栏文字都与内嵌内核双向同步 |
| Windows Media Player | 可视化柱状频谱、播放列表、上一曲/播放暂停/停止/下一曲、进度条与时间 |
| 系统属性 | 常规、计算机名 两个页签 |
| 显示 属性 | 11 张官方壁纸列表（带滚动条）与真实缩略图实时预览、应用即换壁纸 |
| 纸牌 | Klondike 规则：发牌、单张/整串移动、双击自动送牌墩、翻牌、胜利判定 |
| 系统流程 | 真实 XP 徽标开机启动画面、注销到“欢迎”登录屏（象棋头像 + XP 徽标）、关闭 Windows 对话框（待机 / 关闭计算机 / 重新启动 / 取消）、蓝色 XP 徽标关机过渡画面、运行对话框、消息框（真实 XP 错误/警告/信息/问号图标）、打开/另存为文件对话框 |

## 快捷键

- `Ctrl+Esc`：打开/关闭开始菜单
- `Esc`：关闭菜单 / 弹窗 / 取消关机框
- 记事本：`Ctrl+N/O/S`、`Ctrl+Shift+S`、`F5`、`Ctrl+滚轮` 切换字号
- 扫雷：`F2` 新游戏
- 画图：`Ctrl+Z` 撤销

## 常用入口

开始菜单 → 运行：输入 `notepad`、`calc`、`winmine`、`mspaint`、`cmd`、`explorer`、`iexplore`、`wmplayer`、`sol`、`control`、`sysdm.cpl`、`desk.cpl`、`http://www.msn.com/` 等；也可输入本地文件路径用记事本打开。

## 真 IE 内核（可选，随包附带）

- **1.78 起优先使用 Edge WebView2 内核（wxPython + 系统自带的 Microsoft Edge WebView2 运行库）**：完整支持 HTML5 视频（H.264 / AAC / MSE），抖音、B 站等视频网站可正常播放。程序会自动寻找本机装有 wxPython 的 Python（例如 D:\py312），以 `--wxie URL --embed <父窗口句柄>` 启动子进程，把 wxPython Edge WebView 窗口通过 `SetParent` 内嵌进 IE 窗口页面区；工具栏/地址栏/标题双向同步、随窗口缩放、关闭 IE 时自动清理子进程，机制与下面的 Qt 内嵌一致。没装 wxPython 时自动回退到 PyQt6 + QtWebEngine（Chromium，开源版不含 H.264/AAC，部分视频网站会提示不支持 HTML5 视频）；两者都没有时回退内置静态阅读器。安装真 IE 内核时会顺带尝试安装 wxPython（在线）。

- **1.90 优化 EXE/MSI 在 XP 窗口内运行**：需要管理员权限时自动用 UAC 提权（点“否”会提示已取消），不再回退到真实窗口；自动挑选最大的程序窗口嵌入，原窗口关闭后会自动切换到同一程序的新窗口（如微信登录窗→主窗）；跟踪子进程（如安装器拉起微信），关闭嵌入窗口会结束整棵进程树。
- **1.89 右键菜单补全**：资源管理器（我的电脑/磁盘/文件夹）支持右键——文件/文件夹可“打开、属性”，`C:\下载` 里的文件可“在模拟系统内运行/删除/属性”，空白处可“刷新/查看/属性”；记事本正文右键支持剪切/复制/粘贴/全选/删除；任务栏右键支持层叠窗口、最小化所有窗口、显示桌面、任务管理器、属性；桌面右键保持原有排列图标/刷新/新建/属性。
- **1.88 修复 Windows Update 点击无反应**：手动点开始菜单 → Windows Update 会立刻弹出“正在检查云端更新”窗口，不再静默等待；检查源新增 GitHub API（共 4 源并发，单源超时放宽到 10 秒），静默检查与手动检查不会互相覆盖结果，下载中再次点击会提示“正在下载更新”。
- **1.87 运行 EXE 文件**：开始菜单 → 运行（Win+R）里点“浏览(B)...”可直接选择本机的 `.exe/.msi/.bat/.cmd`；输入本机 `.exe` 完整路径，或直接输入已下载到模拟系统 `C:\下载` 的 exe 文件名（如 `demo.exe` / `C:\下载\demo.exe`），程序会启动并把真实程序窗口嵌进当前 XP 窗口内显示（关闭窗口会结束该进程；需要管理员权限的会提示 UAC 并回退真实窗口）。
- **1.86 新增云端系统广播**：每次启动都会后台读取仓库根目录的 `broadcast.txt`（jsDelivr / raw / ghfast 多源，404 或内容为空就跳过不提示），有内容时在桌面右下角（任务栏上方）弹出“系统广播”提示框，点击可关闭；想发广播只需修改 `broadcast.txt` 并推送，不用发新版。
- **1.85 unicorn 轮子已随包附带**：`wheels/unicorn-2.1.4-cp37-abi3-win_amd64.whl` 放进包内 wheels 目录，缺 unicorn 时优先 `--no-index --find-links wheels` 离线安装（无需联网），没有轮子时才回退联网/镜像安装。
- **1.84 新增 WINXP-X86 真内核（真 x86 机器码 + 真 FAT16 磁盘镜像）**：开始菜单 → 所有程序 → 附件 → “WINXP-X86 真内核”。启动扇区、内核、COM 程序全是真实 16 位 x86 机器码（Unicorn 模拟 CPU 执行，`pip install unicorn` 一个额外库，约 16MB，缺库时会自动提示安装）；磁盘是目录里真实的 `winxp_x86.img`（16 MB，标准 FAT16 文件系统，有 BPB/FAT 表/根目录/数据区，可被系统工具挂载查看）。引导扇区从 FAT16 根目录读 KERNEL.BIN 加载内核；内核提供 `HELP / DIR / TYPE / RUN / WRITE / CLS / VER / EXIT`，支持 INT 10h 显示、INT 13h 读写磁盘、INT 16h 键盘、INT 21h（09 打印/02 字符/4C 退出），`RUN HELLO.COM` 把 COM 程序加载到 0x1000:0x100 远调用执行，RETF 返回；`WRITE` 经 INT 13h 真实写入镜像扇区，重启后仍在。注意：这是自制玩具内核，只能跑自制 .COM 程序，不能运行 Windows/微信。
- **1.83 真实程序在模拟系统窗口内运行**：在 `C:\下载` 双击 `.exe/.msi` 安装包（或下载完成点“立即运行”）选“在模拟系统内运行”，会把真实安装程序/程序的窗口用 `SetParent` 嵌进当前 XP 窗口页面区显示（随 XP 窗口拉伸/最大化自动调整，关窗口自动结束进程）；需要管理员权限的安装程序会自动切换到真实窗口并弹 UAC 提示；程序实际仍安装在真实 Windows 上。
- **1.82 更新清单多源并发检查**：jsDelivr、raw.githubusercontent、ghfast 同时请求，哪个先返回新版就用哪个；先返回的若还是旧版（CDN 缓存未刷新）会继续等慢的源，最多 35 秒，取版本最高的清单，不再被慢源或旧缓存卡住。每次发版后会主动刷新 jsDelivr 缓存。
- **1.81 修复自动更新太慢/更新不了**：更新清单和补丁包下载源改为 jsDelivr 优先（实测 0.5 秒返回），raw.githubusercontent 放到备选（部分网络下慢到 27 秒以上），ghfast 最后；清单检查超时由 9 秒缩短到 6 秒。
- **1.80 下载改为存进模拟系统（随存档保存）**：在 IE 里下载的安装包不再落到真实电脑的“下载”文件夹，而是写入模拟系统的 `C:\下载` 文件夹，数据压缩后存进存档 `winxp_save.json`（`dl_files` 字段），重启后仍在；打开“我的电脑 → 本地磁盘 (C:) → 下载”即可看到已下载的文件，双击或点“立即运行”时才会临时释放到真实 Windows 并调起安装程序；重名自动加 (1)。
- **1.79 新增 IE 内下载第三方软件**：在 IE 里点开 `.exe/.msi/.msix/.zip/.rar/.7z/.apk/.dmg/.pkg/.iso` 安装包链接（或带 `download` 属性的链接，例如微信更新页的 `WeChatWin_4.2.2.exe`），会在 WinXP 里弹出“文件下载”进度窗口，流式下载到系统“下载”文件夹（`~/Downloads`，重名自动加 (1)），完成后可选择“立即运行”直接调起安装程序；地址栏直接输入安装包网址同样触发下载；内嵌 Edge 内核（wxPython）通过脚本消息把点击的下载链接回传主程序，新窗口打开的下载链接也会被接管。
`wheels/` 里放着 Windows 64 位版 PyQt6 + QtWebEngine（Chromium 内核）的完整离线安装包（约 152 MB，支持 Python 3.8–3.13）：PyQt6 6.7.1、PyQt6-Qt6 6.7.3、PyQt6-WebEngine 6.7.0、PyQt6-WebEngine-Qt6 6.7.3、PyQt6-WebEngineSubwheel-Qt6 6.7.3（WebEngine 核心二进制，不能少）以及 PyQt6-sip 13.8–13.13。

- **首次启动**会自动弹窗询问是否安装（约 1~3 分钟，离线，只装到本机 Python 环境）；选“以后再说”不影响使用，也可随时在 IE 菜单 `工具 → 安装真 IE 内核` 手动安装。
- 安装后：IE 地址栏输入 `http(s)://` 网址会在 Windows 下把 **Chromium 内核（QtWebEngine）内嵌进当前 IE 窗口的页面区**显示：子进程以 `--qtweb URL --embed <父窗口句柄>` 启动，通过 Win32 `SetParent` 把内核窗口设为 IE 页面区子窗口（去掉标题栏/边框，`WS_CHILD`），内核每 120ms 跟随父窗口客户区尺寸自动拉伸，窗口拖动/缩放/最大化、最小化自动随动；IE 窗口的工具栏（后退/前进/刷新/停止/主页）、地址栏回车跳转通过命令文件下发给内核，内核把当前网址与标题写回状态文件，地址栏与窗口标题实时同步；关闭 IE 或返回本地页面会结束内核进程。可执行 JavaScript、播放视频，**抖音 www.douyin.com 可以正常打开播放**；macOS/Linux 下回退为独立的内核窗口。想用回静态阅读器可在 `工具 → 用内置阅读器打开当前网页` 或真内核页里的链接。
- 未安装时一切照旧：内置阅读器（纯标准库）+ “用系统浏览器打开”按钮。
- 也可以手动安装：`python -m pip install --no-index --find-links wheels PyQt6 PyQt6-WebEngine`（或删掉 `wheels/` 后在 IE 里点安装，会联网下载最新版）。

## 存档文件

运行记录单独保存在程序目录下的 `winxp_save.json`（首次运行自动生成，纯文本 JSON，可用记事本打开查看），每次启动时读取：

| 字段 | 内容 |
| --- | --- |
| `wallpaper` | 当前桌面壁纸 |
| `volume` | 音量百分比 |
| `recycle_bin` | 回收站里的文件名列表 |
| `minesweeper` | 扫雷初级/中级/高级最佳用时（秒），可在扫雷窗口标题栏和“关于扫雷”里看到 |
| `solitaire_wins` | 纸牌累计胜局数 |
| `wheels_prompted` | 是否已经问过“安装真 IE 内核” |

关闭程序、更换壁纸、调节音量、回收站增删、打破扫雷纪录、纸牌获胜时都会写回，另外每 15 秒自动保存一次。可用 `--save 路径` 或环境变量 `WINXP_SAVE` 指定其它存档位置；`--shot` 演示模式不写存档。删除该文件即可恢复初始状态。

## 素材

`assets/` 为从公开 GitHub 仓库下载并整理的真实 Windows XP 素材（共约 4.6 MB）：

| 子目录 | 内容 |
| --- | --- |
| `wallpaper/` | 11 张 XP 官方壁纸（2560×1440 的 Bliss 与 1920×1200 的其余 10 张） |
| `icons/` | 52 种真实 XP Luna 图标（16/24/32/48/64 px PNG）：我的电脑、我的文档、我的图片、我的音乐、回收站（空/满）、文件夹、IE6、WMP9、记事本、计算器、扫雷、画图、命令提示符、纸牌、系统属性、显示属性、文本文件、本地磁盘、光驱、软盘、搜索、运行、帮助、注销、重启、待机、关机、音量、控制面板、用户头像，以及错误/警告/信息/问号消息框图标 |
| `img/` | XP 开机徽标（`boot_logo.jpg`）、横版徽标（`logo_h.png`）、带阴影的 XP 旗帜（`flag.png`）、真实绿色开始按钮（`start.png` / 悬停高亮版） |
| `sounds/` | 13 个 XP 系统音效 WAV（开机/登录/注销/关机/叮/错误/警告/最小化/恢复/菜单/气泡/回收站/开始） |

素材来源：RebornXP（图标、壁纸、徽标、音效）、ShizukuIchi/winXP（象棋用户头像）、B00merang-Artwork/Windows-XP（消息框图标），详见 `assets/CREDITS.txt`。改造后 `winxp.py` 优先加载素材，任何素材缺失或加载失败都会自动回退到内置矢量绘制，不影响运行。

## 说明

- 图标、壁纸、徽标与按钮优先使用 `assets/` 中的真实 XP 素材，只有缺失时才由 tkinter Canvas 自绘；窗口边框、标题栏、菜单、控件等界面框架仍为纯 Canvas 自绘。
- “我的文档 / 桌面 / 图片 / 音乐”映射到 `~/XP_Sim/` 下的真实目录，其余磁盘为内存中的虚拟文件系统。
- Internet Explorer 地址栏可打开真实网页：Python 标准库 `urllib` 抓取 HTML，内置轻量排版器显示标题、段落、列表、表格、粗斜体、链接与图片，支持滚动、点击链接跳转、前进/后退/刷新（地址栏输入关键词回车会用必应 cn.bing.com 搜索）。不执行 JavaScript，不支持 CSS 布局、视频、Cookie 与登录；抖音（www.douyin.com）这类页面返回的是带反爬脚本的空壳，内置阅读器识别后显示“此网页需要 JavaScript”页，可用“真 IE 内核”（PyQt6-WebEngine/Chromium，随包的 wheels 离线安装）或“用系统浏览器打开”（菜单 工具 → 用系统浏览器打开当前网页）来正常显示和播放；断网或打不开时显示“无法显示网页”错误页。WMP 的播放列表仍为本地演示内容。
- 音效仅在 Windows 上播放（`winsound`）；Linux / macOS 下自动静默，无任何报错。
- 默认以 1024×768 窗口启动（不是全屏），可以直接拖动窗口边框拉伸/最大化，桌面壁纸、桌面图标列数、任务栏、已打开窗口（含最大化窗口）会自动随新尺寸重排，最小 800×600。
- 真 IE 内核在 Windows 下默认内嵌在 IE 窗口内显示（不再新开独立窗口），只有非 Windows 系统或内嵌启动失败时才回退为独立窗口。
- 新点开的窗口始终叠放在旧窗口前面：打开应用（开始菜单、桌面图标、快捷启动、窗口内跳转）时会把新窗口提到最上层，并在空闲与 60ms 后再确认一次；启动时主窗口、真 IE 内核窗口也会主动切到前台（Windows 下调用 SetForegroundWindow / 临时置顶），不会藏在已有窗口后面。
- `shots/` 目录内为 `--shot` 生成的 17 张实际运行截图（已使用真实 XP 素材）。
## 云端更新（V1.7 起）

程序自带云端更新，今后发版由云端清单接管，不需要重新下载整个压缩包：

- 检查地址：`https://raw.githubusercontent.com/aohu20/winxp/main/update.json`（备用 jsDelivr、ghfast.top）。
- 启动约 3 秒后静默检查；有新版时先在右下角弹出 XP 风格托盘气泡通知“发现新版本 x.xx，正在自动下载...”，随后自动后台下载并校验 sha256，解压到程序目录下的 `winxp_update\` 暂存区。下载优先取仓库里的轻量补丁包 `updates/WinXP-<版本>-patch.zip`（只含改动的 winxp.py / README 等，几百 KB），依次尝试 jsDelivr、raw.githubusercontent、ghfast 源，每个源单独计时（连接 25 秒无进展自动切换下一个并在进度窗显示当前源），不会卡在“准备下载”。下载完成后提示“更新已就绪，将在关闭计算机或重新启动时安装”（可选立即重新启动 / 稍后），不会在运行中覆盖任何文件。
- 安装时机与真实 Windows XP 一致：开始菜单 → 关闭计算机 → 关机/重新启动（或更新提示里点“立即重新启动”）时，关机进度画面显示“正在安装更新，请勿关闭计算机...”，随后覆盖文件并退出/启动新版本。存档 `winxp_save.json`、已装好的 `wheels/` 不受影响。
- 若下载后直接点窗口关闭、没有关机，下次启动时会先自动完成安装再进入桌面。
- 真 IE 内核会自动寻找本机上装有 PyQt6-WebEngine 的 Python（包括 `py -0p` 列出的 D:\py312 等），即使双击 `winxp.py` 用的是没装库的 Python（如 3.14）也能打开抖音；离线安装失败时会自动改走在线 PyPI 源重试。
- 开始菜单 → **Windows Update** 可手动检查；命令行 `python winxp.py --upd` 启动即检查；`--no-upd` 关闭自动检查。
- 云端清单 `update.json` 字段：`version`、`date`、`notes`、`size`、`sha256`、`asset`、`urls`；更新包为同名结构的 zip（含 `WinXP/winxp.py`、`assets/` 等）。
