# 微信版《旅行青蛙·中国之旅》存档迁移教程

[English guide](wechat-migration.en.md) · [原作者 Amy22707 的项目](https://github.com/Amy22707/Travel-Frog) · [离线版下载及使用教程](https://amy22707.github.io/studio/travel-frog/)

**适用范围：** 本教程面向微信小游戏玩家，目标是把本人仍能正常读取的官服游戏进度转换为 Amy 离线**普通版**可导入的存档。无需自建服务器。安卓独立 APP 用户请直接阅读文末的安卓方法。若官服已经无法返回数据，工具不能凭空恢复没有备份的内容。

我们此前成功导入过微信版的角色、物品和照片；但本次公开版增加了隐私过滤和通用路径配置，尚未重新进行真实微信全流程验证。不同微信版本也可能不兼容。请保留所有原始备份，先在独立离线存档中测试，不要覆盖唯一一份可用存档。

## 1. 准备工具

- Windows 电脑，且本人微信小游戏仍可正常进入。
- [Git](https://git-scm.com/download/win)、[Node.js 22 或以上](https://nodejs.org/en/download)、[Python 3.10 或以上](https://www.python.org/downloads/windows/)、Yarn（按调试器上游说明安装）。
- [WMPFDebugger](https://github.com/evi0s/WMPFDebugger)，第三方运行时调试器。它会修改运行中的微信进程，存在兼容性、稳定性和账号风险。只在自己的设备和账号上使用；有官方导出方式时优先采用官方方式。不要关闭安全保护、安装来路不明的工具、替换微信缓存或捕获他人数据。

在 PowerShell 中确认工具已安装，然后下载本教程所在分支：

~~~powershell
git --version
node --version
python --version
yarn --version
$root = Join-Path $HOME 'frog-capture'
New-Item -ItemType Directory -Force $root | Out-Null
Set-Location $root
git clone -b wechat-save-migration https://github.com/1r0nm4g3/Travel-Frog.git Travel-Frog
$repo = Join-Path $root 'Travel-Frog'
~~~

请将存档和日志留在 $root 中，不要放进 Git 仓库。如果 Git 下载受网络限制，可在本分支页面选择 Code → Download ZIP，解压到 Travel-Frog 文件夹。上游源码不含完整原游戏资源，普通玩家无需自行编译。

## 2. 确认微信运行时并备份

我们当时使用电脑版微信 4.1.13.65、RadiumWMPF 25560。这只是历史版本，不代表需要降级。打开游戏后，在任务管理器找到 WeChatAppEx.exe，右键打开文件所在位置，查看 RadiumWMPF 与 extracted 之间的版本数字。以下命令以 25560 为例，必须替换为实际目录：

~~~powershell
$rt = "$env:APPDATA\Tencent\xwechat\xplugin\Plugins\RadiumWMPF\25560\extracted\runtime"
Test-Path $rt
Get-Process WeChatAppEx -ErrorAction SilentlyContinue | Select-Object Id,ProcessName,Path
Get-FileHash "$rt\WeChatAppEx.exe" -Algorithm SHA256
Get-NetTCPConnection -LocalPort 62000 -ErrorAction SilentlyContinue
~~~

在修改任何设置前，将相关运行时文件及已有合法本地存档复制到私人备份目录。不要清空微信数据，也不要退出仍能登录的账号。复制运行时文件不等于已经备份了服务器端进度。

## 3. 启动 WMPFDebugger

~~~powershell
Set-Location $root
git clone https://github.com/evi0s/WMPFDebugger.git
Set-Location WMPFDebugger
yarn install
~~~

先确认上游支持实际运行时版本，再启动。历史 25560 适配可参考上游 [PR #277](https://github.com/evi0s/WMPFDebugger/pull/277) 和 [PR #279](https://github.com/evi0s/WMPFDebugger/pull/279)；是否已合并请以上游当前状态为准。若不支持，不要盲目使用其他版本的偏移量或降级微信。

~~~powershell
npx tsx src/index.ts
~~~

历史运行中调试服务使用 9421，CDP 代理使用 62000。按上游说明连接小游戏。调试端口必须仅本机可用；若无法确认没有向局域网或公网开放，请停止。关闭其他小游戏。若曾打开图形 DevTools（devtools://devtools/bundled/inspector.html?ws=127.0.0.1:62000），使用脚本前请关闭，避免多个调试连接冲突。

## 4. 记录自己的游戏存档数据

保留调试器窗口，在另一个 PowerShell 窗口运行（如新开窗口请重新定义 $root 和 $repo）：

~~~powershell
$root = Join-Path $HOME 'frog-capture'
$repo = Join-Path $root 'Travel-Frog'
node "$repo\tools\capture\wechat\capture-frog-cdp.js" player-a "$root"
~~~

看到 Network enabled 后才开始记录。确保小游戏目标已连接，并让游戏正常读取初始进度。历史尝试曾卡在 Enabling Network events；若 45 秒无响应，检查目标是否连接、调试器版本及是否有其他 DevTools 会话。最终成功时的完整重试顺序未保留，不能保证每台电脑一次成功。若重开游戏导致连接断开，按上游流程重新连接并检查是否实际收到消息；不要为抓包反复退出账号或清除数据。

游戏正常加载后，浏览庭院、室内、背包、图鉴、三叶草、相册、故事、旅行笔记、百科、家具、礼盒、手工品、花圃和活动页面。**相册需要逐张点开想保留的历史照片**，因为列表往往只有照片 ID，精确构图需要对应的图层数据。无需特意购买或消耗道具。

按 Ctrl+C 停止，输出文件形如 wechat-player-a-时间-LOCAL_ONLY.jsonl，保存在 $root 中。公开版只记录已知存档/相册命令、必要请求编号及返回数据，并过滤部分凭据字段；不会记录完整登录请求。不保证脱敏或覆盖所有游戏模块。文件仍含私人游戏数据，禁止上传到 GitHub、小红书、公共网盘或聊天群。不同玩家使用不同标签，绝不能把不同账号的日志混合转换。关闭调试器，结束调试会话。

## 5. 转换为普通版存档

~~~powershell
Set-Location $repo
python .\tools\capture\wechat\build_frog_save.py --captures "$root\wechat-player-a-*-LOCAL_ONLY.jsonl" --out "$root\player-a.frogsave"
~~~

转换器仅使用 Python 标准库。支持原历史 CDP 日志或本版消息格式。它检查角色、背包、三叶草以及至少 15 个已知状态模块（经验阈值，并非完整性证明）。缺少初始化数据时会拒绝生成存档，但仍会保存已找到的照片数据。重试时请换一个新的 --out 文件名，以免覆盖之前的备份。查看输出的照片数量、相册索引及警告。

如之前另有同一账号的照片 JSON，可通过 --photos 合并：

~~~powershell
python .\tools\capture\wechat\build_frog_save.py --captures "$root\wechat-player-a-*-LOCAL_ONLY.jsonl" --photos "$root\player-a-merged-photos-PHOTO-DATA-ONLY.json" --out "$root\player-a-retry.frogsave"
~~~

不同账号的文件不要合并。未采集到的照片或服务器数据无法由脚本自动补齐。即便文件名包含 PHOTO-DATA-ONLY，生成的存档和照片文件也必须私下保管。

## 6. 导入 Amy 离线普通版

1. 从 [Amy 的发布页](https://github.com/Amy22707/Travel-Frog/releases) 或 [使用教程](https://amy22707.github.io/studio/travel-frog/) 下载**普通版**，不要选择图鉴版。
2. 打开存档管理，选择「导入存档」，选中 .frogsave。
3. 核对蛙蛙名字、三叶草、道具、相册数量和每张照片的构图，以及其他收藏。若有缺失，不要覆盖原存档；保留日志并尝试补采。
4. 在离线版重新导出一份 .frogsave，另行私人备份。手机、电脑之间可以通过此文件手动迁移，上游离线版并不会自动跨设备同步。

## 7. 安卓独立 APP 玩家

微信小游戏和安卓独立 APP 的客户端结构不同。请按照 [Amy 的官方服务器存档备份教程](https://amy22707.github.io/studio/travel-frog/) 中「从官服保存自己的进度」一节操作。使用支持 root 的 Android 设备或雷电模拟器、ADB、Python；在修改任何文件前备份并确认脚本版本。

上游提供 tools/capture/prepare_capture_client.py 和 tools/capture/parse_warehouse_capture.py。前者用于匹配版本的独立 APP 日志采集，后者解析 logcat，生成 protocol_full_LOCAL_ONLY.jsonl，可导入普通版。若找不到指定文件、脚本不匹配或操作后游戏异常，请停止并按上游说明恢复原文件。离线版正常游玩不需要 root。

## 8. 可选：小游戏包检查

wxapkg_inspect_extract.py 是重新编写的只读工具，仅用于本人合法取得、已经解密的 wxapkg 副本。不支持解密，不修改原包，也不包含游戏资源。**迁移存档不需要此步骤。** 我们曾尝试替换缓存包，结果游戏无法加载，因此未发布该实验脚本。

~~~powershell
python .\tools\capture\wechat\wxapkg_inspect_extract.py "$root\package-copy.wxapkg"
~~~

如输入为加密包或格式不匹配，请停止。不要替换微信正在使用的缓存。原始游戏代码、图片、音频、商标等权利归原权利人所有。本教程为非官方、个人存档保存用途；感谢 Amy22707 及 WMPFDebugger 社区。
