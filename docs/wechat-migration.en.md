# Migrating a WeChat Travel Frog: China Journey save

[简体中文教程](wechat-migration.zh-CN.md) · [Amy22707's original project](https://github.com/Amy22707/Travel-Frog) · [Offline edition user guide](https://amy22707.github.io/studio/travel-frog/)

This guide helps owners of the WeChat mini game preserve their own server-backed progress in Amy's **Normal edition**. You do not need a self-hosted server. The original migration preserved our frog, items and photos, but this public revision changes filtering and paths and has not been retested against a live WeChat session. It cannot restore missing server data after the service stops responding. Keep independent backups; never overwrite your only working save.

## 1. Requirements and download

Use Windows, your own working official game account, [Git](https://git-scm.com/download/win), [Node.js 22+](https://nodejs.org/en/download), [Python 3.10+](https://www.python.org/downloads/windows/), Yarn (per debugger instructions), and [WMPFDebugger](https://github.com/evi0s/WMPFDebugger). The third-party debugger modifies the running WeChat process; compatibility, stability and account risks remain. Prefer an official export if available. Use only your own device and account; close unrelated mini programs, keep debug ports private, and stop if anything becomes unstable.

PowerShell:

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

Keep logs and saves outside the checkout. The source repository does not contain all the original game assets; ordinary users can install Amy's release instead of building it.

## 2. Identify the actual runtime

Our historical Windows WeChat version was 4.1.13.65 with RadiumWMPF 25560. This is not a requirement to downgrade. Find WeChatAppEx.exe in Task Manager and open its file location; the number between RadiumWMPF and extracted identifies the runtime. Substitute your actual path:

~~~powershell
$rt = "$env:APPDATA\Tencent\xwechat\xplugin\Plugins\RadiumWMPF\25560\extracted\runtime"
Test-Path $rt
Get-Process WeChatAppEx -ErrorAction SilentlyContinue | Select-Object Id,ProcessName,Path
Get-FileHash "$rt\WeChatAppEx.exe" -Algorithm SHA256
Get-NetTCPConnection -LocalPort 62000 -ErrorAction SilentlyContinue
~~~

Copy relevant runtime files and any legitimate existing saves to private backup storage before proceeding. Runtime files are not a server save. Do not clear app data, log out, replace cached packages or weaken security protections.

## 3. Start the debugger

~~~powershell
Set-Location $root
git clone https://github.com/evi0s/WMPFDebugger.git
Set-Location WMPFDebugger
yarn install
~~~

Check the upstream supported-runtime list before starting. For historical runtime 25560, upstream [PR #277](https://github.com/evi0s/WMPFDebugger/pull/277) and [PR #279](https://github.com/evi0s/WMPFDebugger/pull/279) documented adaptations; verify their current status. Stop if your version is unsupported; do not reuse offsets from a different build.

~~~powershell
npx tsx src/index.ts
~~~

Historically the debugger used ports 9421 and 62000. Keep listeners inaccessible to LAN and internet. Follow upstream's target connection order. Close the graphical DevTools inspector before running the capture tool to avoid competing CDP connections.

## 4. Record your own game state

In another PowerShell window:

~~~powershell
$root = Join-Path $HOME 'frog-capture'
$repo = Join-Path $root 'Travel-Frog'
node "$repo\tools\capture\wechat\capture-frog-cdp.js" player-a "$root"
~~~

Wait for Network enabled. Make sure the target is connected and collect the initial game sync. Earlier attempts stalled while enabling network events; the new script times out after 45 seconds without acknowledgement. Check target connectivity and compatibility; a listening proxy alone is not evidence of successful capture. If reopening the game disconnects the target, reconnect in upstream order. The exact historical successful retry sequence was not preserved.

Visit the yard, room, inventory, handbook, clovers, album, gifts, story, travel notes, encyclopedia, furniture, crafts, flowers and events. **Open individual album photos** to preserve their exact layers; the album list alone may only include IDs. Do not spend items merely to capture data.

Press Ctrl+C. A timestamped wechat-player-a-…-LOCAL_ONLY.jsonl is written in $root. The public script records known save-related commands, request metadata and received game data rather than full login requests, and removes selected credential fields. It is not a complete sanitizer or a guarantee of coverage. Logs and generated saves remain private. Separate accounts by label and never combine their files. Shut down the debugger afterward.

## 5. Convert and import

~~~powershell
Set-Location $repo
python .\tools\capture\wechat\build_frog_save.py --captures "$root\wechat-player-a-*-LOCAL_ONLY.jsonl" --out "$root\player-a.frogsave"
~~~

The standard-library converter checks required role, item and clover data and at least 15 known state modules. This is a heuristic, not proof of completeness. If state is missing, it still preserves available photo data but refuses a full save. Use a new output name on retries. Optional same-account photo archive:

~~~powershell
python .\tools\capture\wechat\build_frog_save.py --captures "$root\wechat-player-a-*-LOCAL_ONLY.jsonl" --photos "$root\player-a-merged-photos-PHOTO-DATA-ONLY.json" --out "$root\player-a-retry.frogsave"
~~~

Download the **Normal** (not Gallery) edition from [Amy's releases](https://github.com/Amy22707/Travel-Frog/releases), open save management, choose Import Save, and select the .frogsave. Compare the frog name, clovers, items, photo count, compositions and collections to the original. Export a second backup from the offline game. Never upload private saves, captures, photo data or game resources. Amy's offline edition supports manual save transfer, not automatic cloud synchronization.

## 6. Standalone Android app

Use [Amy's official-server backup guide](https://amy22707.github.io/studio/travel-frog/) (从官服保存自己的进度) for the standalone Android client, not WeChat. It uses a supported rooted device or emulator (e.g. LDPlayer), ADB and Python; snapshot or back up the original app files first. Upstream tools/capture/prepare_capture_client.py enables logging for supported client versions; tools/capture/parse_warehouse_capture.py converts logcat to protocol_full_LOCAL_ONLY.jsonl for Normal import. Stop on a version mismatch and restore the original script as instructed upstream. Root is not needed for ordinary offline gameplay.

## 7. Optional package inspection

wxapkg_inspect_extract.py is a reconstructed read-only inspector/extractor for supported **already decrypted** package copies. It is not required for save migration. It does not decrypt or modify packages.

~~~powershell
python .\tools\capture\wechat\wxapkg_inspect_extract.py "$root\package-copy.wxapkg"
~~~

Do not replace the live WeChat cache. Our earlier package replacement experiment failed to load, so the patcher is intentionally excluded. No original game resources or personal saves are distributed here. Thanks to Amy22707 and WMPFDebugger contributors; game code, art, audio and trademarks belong to their respective rights holders. This is an unofficial personal preservation contribution.
