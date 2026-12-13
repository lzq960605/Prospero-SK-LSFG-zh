# build-win.ps1 - PowerShell port of build.sh (the Git Bash one is broken on this machine)
# Usage: pwsh -File build-win.ps1 [-SkipLsfg]
param([switch]$SkipLsfg, [switch]$ZH)
$ErrorActionPreference = 'Stop'

$ROOT = $PSScriptRoot
$S    = 'C:\Users\lzq18\Desktop\ps5sdk\ps5-payload-sdk'
$LLVM = 'C:\Program Files\LLVM\bin'
$PY   = 'C:\Users\lzq18\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
$OUT  = Join-Path $ROOT 'build'

if (-not (Test-Path $S))   { throw "SDK not found: $S" }
if (-not (Test-Path $LLVM)){ throw "LLVM not found: $LLVM" }
New-Item -ItemType Directory -Force -Path $OUT | Out-Null

# the SDK's win folder has prospero-lld.exe, which clang runs for the PS5 link
$env:PATH = "$LLVM;$S\win;$env:PATH"
$env:PS5_PAYLOAD_SDK = $S
$Sv = $S -replace '\\','/'      # forward slashes for clang args
$OUTv = $OUT -replace '\\','/'
$ROOTv = $ROOT -replace '\\','/'

$LPZ_VERSION = 'v0.1.11'
# ---- version header (avoids passing a quoted string through PowerShell) ----
$verHdr = Join-Path $ROOT 'build_version.h'
Set-Content -LiteralPath $verHdr -Value "#ifndef LPZ_VERSION`n#define LPZ_VERSION `"$LPZ_VERSION`"`n#endif" -Encoding Ascii
$verArgs = @('-include', ($verHdr -replace '\\','/'))
$EXTRA_CFLAGS = '-DLPZ_HEADLESS -DLPZ_TIMING_ONLY -DLPZ_PERF_EXTRAS -DLPZ_NO_GUARD -DGK_HDR_AUTO -DGK_FOCUS_PAUSE -DGK_FOCUS_KEEP_LAST -DGK_BOOT3_NO_FINAL_NOTIFY -DGK_EXIT_GUARD -DGK_ONE_SESSION -DGK_LSFG_ONLY -DGK_DRS40 -DGK_MENU -DGK_GAME_PATCHES -DGK_CHARFIX -DGK_SHARP -DGK_POST'
$extra = $EXTRA_CFLAGS.Split(' ', [System.StringSplitOptions]::RemoveEmptyEntries)
$fontFile = 'font.bin'
if ($ZH) {
  $extra += '-DZH_CN'
  $fontFile = 'font_zh.bin'
  Write-Host 'ZH_CN build: Chinese menu + font_zh.bin' -ForegroundColor Magenta
}

$clang   = Join-Path $LLVM 'clang.exe'
$ldlld   = Join-Path $LLVM 'ld.lld.exe'
$objcopy = Join-Path $LLVM 'llvm-objcopy.exe'
$llvmn   = Join-Path $LLVM 'llvm-nm.exe'

$PS5CC = @(
  '--sysroot', $Sv, '-target', 'x86_64-sie-ps5', '-isysroot', $Sv,
  '-isystem', "$Sv/target/include", '-L', "$Sv/target/lib", '-L', "$Sv/target/user/homebrew/lib",
  '-fno-stack-protector', '-fno-plt', '-femulated-tls', '-Wall', '-O2',
  '-Wl,--build-id=sha1'
)
$PS5LIBS = @('-lc', '-lkernel_web', '-lSceLibcInternal', '-lSceNet', '-lSceNotification', '-lSceSystemService')

function Run([string]$exe, [string[]]$argv, [string]$cwd = $null) {
  $saved = (Get-Location).Path
  if ($cwd) { Set-Location $cwd }
  try {
    & $exe @argv
    if ($LASTEXITCODE -ne 0) { throw "$exe exited $LASTEXITCODE" }
  } finally { Set-Location $saved }
}

Write-Host "LPZ build $LPZ_VERSION" -ForegroundColor Cyan

# ---------- step 2: GPU sequence (only if the shipped header is missing) ----------
$pipeH = Join-Path $ROOT 'source\lsfg\lsfg_pipe_mg.h'
if (-not (Test-Path $pipeH)) {
  if ($SkipLsfg) { throw "lsfg_pipe_mg.h missing and -SkipLsfg given" }
  Write-Host '[2] regenerating lsfg_pipe_mg.h' -ForegroundColor Yellow
  $env:LSFG_MIHAWK = '1'; $env:LSFG_NAME = 'MG'
  Run $PY @('-I', '-B', 'mklsfg.py') (Join-Path $ROOT 'source\lsfg')
  Remove-Item Env:LSFG_MIHAWK, Env:LSFG_NAME -ErrorAction SilentlyContinue
} else {
  Write-Host '[2] lsfg_pipe_mg.h present, skipping mklsfg' -ForegroundColor DarkGray
}

# ---------- step 3: font header + blob ----------
Write-Host '[3] font.bin -> font_bin.h' -ForegroundColor Yellow
$mihawk = Join-Path $ROOT 'source\mihawk'
$fontPy = @'
import sys
b = open(sys.argv[1], 'rb').read()
out = open(sys.argv[2], 'w', newline='')
out.write('#define FONT_LEN %d\nstatic const unsigned char FONT[%d] = {%s};\n'
          % (len(b), len(b), ','.join(str(x) for x in b)))
'@
$fontScript = Join-Path $env:TEMP 'mkfont_hdr.py'
Set-Content -LiteralPath $fontScript -Value $fontPy -Encoding Ascii
Run $PY @('-I', '-B', $fontScript, (Join-Path (Join-Path $ROOT 'source\menu') $fontFile), (Join-Path $mihawk 'font_bin.h')) $mihawk

Write-Host '[3] blob.c -> blob.o -> blob.elf -> blob.bin' -ForegroundColor Yellow
$blobFlags = @('-target','x86_64-unknown-none','-ffreestanding','-fno-pic','-fno-pie','-mno-red-zone',
               '-fno-stack-protector','-fno-builtin','-mgeneral-regs-only','-fno-jump-tables','-O2','-Wall')
Run $clang (@($blobFlags + $extra + @('-c','blob.c','-o',"$OUTv/blob.o"))) $mihawk
Run $ldlld @('-m','elf_x86_64','-T','blob.ld','-o',"$OUTv/blob.elf","$OUTv/blob.o") $mihawk
Run $objcopy @('-O','binary',"$OUTv/blob.elf","$OUTv/blob.bin")

# BLOB_ADDR / BLOB_MAX from state.h
$stateTxt = Get-Content -LiteralPath (Join-Path $mihawk 'state.h') -Raw
$blobAddr = ([regex]::Match($stateTxt, 'MH_BLOB_ADDR\s+([0-9A-Fa-fx]+)')).Groups[1].Value
$blobMax  = ([regex]::Match($stateTxt, 'MH_BLOB_MAX\s+([0-9A-Fa-fx]+)')).Groups[1].Value
if (-not $blobAddr -or -not $blobMax) { throw 'MH_BLOB_ADDR / MH_BLOB_MAX not found in state.h' }
Write-Host "    MH_BLOB_ADDR=$blobAddr  MH_BLOB_MAX=$blobMax"
$ldTxt = Get-Content -LiteralPath (Join-Path $mihawk 'blob.ld') -Raw
$addrLower = $blobAddr.ToLower().Replace('ull','').Replace('0x','')
if ($ldTxt -notmatch [regex]::Escape($blobAddr)) { throw "blob.ld does not link at MH_BLOB_ADDR ($blobAddr)" }

# blob_off.h from llvm-nm: mh_pad address - blob base
$nmOut = & $llvmn "$OUTv/blob.elf"
$padLine = $nmOut | Where-Object { $_ -match '\bmh_pad\b' }
if (-not $padLine) { throw 'mh_pad symbol not found' }
$padAddr = ($padLine -split '\s+')[0]
$off = [Convert]::ToUInt64($padAddr, 16) - [Convert]::ToUInt64($addrLower, 16)
$offHex = '0x{0:x}' -f $off
$padAddr32 = $padAddr.TrimStart('0'); if ($padAddr32 -eq '') { $padAddr32 = '0' }
Set-Content -LiteralPath (Join-Path $mihawk 'blob_off.h') -Value "#define BLOB_PAD_OFF (0x$padAddr32 - $($blobAddr.ToLower()))" -Encoding Ascii
Write-Host "    BLOB_PAD_OFF = mh_pad($padAddr) - $blobAddr"

# blob_bin.h
$blobBinLen = (Get-Item (Join-Path $OUT 'blob.bin')).Length
$maxInt = [Convert]::ToInt64(($blobMax -replace '0x','').Replace('ull',''), 16)
if ($blobBinLen -gt $maxInt) { throw "blob.bin $blobBinLen > MH_BLOB_MAX $blobMax" }
$binPy = @'
import sys
b = open(sys.argv[1], 'rb').read()
open(sys.argv[2], 'w', newline='\n').write('static const unsigned char BLOB[%d] = {%s};\n'
    % (len(b), ','.join(str(x) for x in b)))
'@
$binScript = Join-Path $env:TEMP 'mkblob_hdr.py'
Set-Content -LiteralPath $binScript -Value $binPy -Encoding Ascii
Run $PY @('-I','-B',$binScript,(Join-Path $OUT 'blob.bin'),(Join-Path $mihawk 'blob_bin.h')) $mihawk
Write-Host "    blob.bin $blobBinLen bytes (max $maxInt)"

# ---------- step 4: injector ----------
Write-Host '[4] lpz_mihawk.elf' -ForegroundColor Yellow
Run $clang (@($PS5CC + @('-DMODE=2','-DAUTO','-DNO_LSFG') + $verArgs + $extra +
             @('-o',"$OUTv/lpz_mihawk.elf",'main.c','weights.c','../shared/fps_compat.c') + $PS5LIBS)) $mihawk

# ---------- step 5: boot3 ----------
Write-Host '[5] lpz_boot3.elf' -ForegroundColor Yellow
$boot3 = Join-Path $ROOT 'source\boot3'
$env:CLANG = $clang; $env:OBJCOPY = $objcopy
Push-Location $boot3
try { & $PY @('-I','-B','mkcave3.py') | Out-Null } finally { Pop-Location }
if ($LASTEXITCODE -ne 0) { throw 'mkcave3.py failed' }
if (-not (Test-Path (Join-Path $boot3 'cave.h'))) { throw 'mkcave3.py did not write cave.h' }
Write-Host '    cave.h regenerated'
Remove-Item Env:CLANG, Env:OBJCOPY -ErrorAction SilentlyContinue
Run $clang (@($PS5CC + @() + $verArgs + @('-DWAIT_FOREVER') + $extra +
             @('-o',"$OUTv/lpz_boot3.elf",'main.c','../shared/fps_compat.c') + $PS5LIBS)) $boot3

# ---------- step 6: launcher ----------
Write-Host '[6] lpz_framegen.elf (single release elf)' -ForegroundColor Yellow
$auto = Join-Path $ROOT 'source\auto'
$icon = Join-Path $ROOT 'assets\notify-icon.png'
$iconFlag = "-DNOTIFY_ICON=$($icon -replace '\\','/')"
Run $clang (@($PS5CC + @() + $verArgs + $extra + @($iconFlag,
             "-DBOOT3_ELF=$OUTv/lpz_boot3.elf", "-DMIHAWK_ELF=$OUTv/lpz_mihawk.elf",
             '-o',"$OUTv/lpz_framegen.elf",'main.c','../shared/fps_compat.c') + $PS5LIBS)) $auto

$final = Join-Path $OUT 'lpz_framegen.elf'
if (-not (Test-Path $final)) { throw 'build produced no elf' }
$f = Get-Item $final
$h = (Get-FileHash -LiteralPath $final -Algorithm SHA256).Hash.ToLower()
Write-Host ''
Write-Host ("OK  {0}  {1:N0} bytes" -f $f.FullName, $f.Length) -ForegroundColor Green
Write-Host "sha256 $h" -ForegroundColor Green
