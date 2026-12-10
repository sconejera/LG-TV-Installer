param(
    [ValidateSet('1','2')][string]$Fase,
    [string]$IP,
    [switch]$OygExperimental
)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = 'SilentlyContinue'
$catalogo = Get-Content (Join-Path $PSScriptRoot 'aplicaciones.json') -Raw | ConvertFrom-Json
$cache = Join-Path $env:TEMP 'LG-TV-Installer'
New-Item -ItemType Directory -Path $cache -Force | Out-Null

function Seleccionar-TV {
    $udp = New-Object Net.Sockets.UdpClient
    $encontrados = @{}
    try {
        $udp.Client.ReceiveTimeout = 700
        $st = 'urn:lge-com:service:webos-second-screen:1'
        $msg = "M-SEARCH * HTTP/1.1`r`nHOST: 239.255.255.250:1900`r`nMAN: "+[char]34+"ssdp:discover"+[char]34+"`r`nMX: 2`r`nST: $st`r`n`r`n"
        $bytes = [Text.Encoding]::ASCII.GetBytes($msg)
        $dest = New-Object Net.IPEndPoint ([Net.IPAddress]::Parse('239.255.255.250'),1900)
        [void]$udp.Send($bytes,$bytes.Length,$dest)
        $reloj = [Diagnostics.Stopwatch]::StartNew()
        while ($reloj.Elapsed.TotalSeconds -lt 4) {
            $origen = New-Object Net.IPEndPoint ([Net.IPAddress]::Any,0)
            try {
                $data = $udp.Receive([ref]$origen)
                $respuesta = [Text.Encoding]::ASCII.GetString($data)
                if ($respuesta -match 'webos|lge-com') { $encontrados[$origen.Address.ToString()] = $true }
            } catch [Net.Sockets.SocketException] {}
        }
    } finally { $udp.Close() }
    $lista = @($encontrados.Keys | Sort-Object)
    if ($lista.Count -gt 0) {
        for ($i=0; $i -lt $lista.Count; $i++) { Write-Host "$($i+1). $($lista[$i])" }
        $op = Read-Host 'Numero del televisor (Enter para IP manual)'
        $n=0
        if ([int]::TryParse($op,[ref]$n) -and $n -ge 1 -and $n -le $lista.Count) { return $lista[$n-1] }
    }
    return (Read-Host 'IP del televisor LG')
}

function SSH([string]$Comando, [switch]$Silencioso) {
    $argsSsh = @('-o','ConnectTimeout=5','-o','NumberOfPasswordPrompts=1')
    if ($Silencioso) { $argsSsh += @('-o','BatchMode=yes') }
    & ssh.exe @argsSsh "root@$IP" $Comando
}
function Ejecutar-TV([string]$Comando) {
    # Envio ASCII/base64 para evitar que Windows altere las comillas o los LF.
    $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Comando.Replace([string][char]13,'')))
    SSH "printf %s $b64 | base64 -d | sh"
    if ($LASTEXITCODE -ne 0) { throw "Operacion remota fallida (SSH: $LASTEXITCODE)." }
}
function Tiene-Root([switch]$Silencioso) {
    $salida = @(SSH 'id -u; test -f /media/developer/apps/usr/palm/applications/org.webosbrew.hbchannel/appinfo.json && echo HBC_OK' -Silencioso:$Silencioso)
    return ($LASTEXITCODE -eq 0 -and $salida -contains '0' -and $salida -contains 'HBC_OK')
}
function Descargar([string]$Url,[string]$Destino) {
    Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $Destino
}
function ManifestBro {
    $zip = Join-Path $cache 'manifestbro.zip'
    Descargar 'https://github.com/slatinsky/manifestbro/archive/refs/heads/main.zip' $zip
    Expand-Archive -Path $zip -DestinationPath $cache -Force
    $dir = Join-Path $cache 'manifestbro-main'
    # Forzar ManifestBro: auto puede seleccionar FlipperBro, que pide Developer Mode.
    Push-Location $dir
    try { & .\launcher-windows.bat --tv-ip $IP --method manifestbro }
    finally { Pop-Location }
}
function SlopBro {
    $pyFile = Join-Path $cache 'slopbro_packed.py'
    Descargar 'https://github.com/throwaway96/slopbro/releases/download/v0.1.0/slopbro_packed.py' $pyFile
    $portable = Join-Path $cache 'manifestbro-main\python\python.exe'
    $python = $null
    if (Test-Path $portable) { $python = $portable }
    else {
        foreach ($candidate in @('python.exe','py.exe')) {
            if (Get-Command $candidate -ErrorAction SilentlyContinue) {
                & $candidate -c 'import sys; sys.exit(sys.version_info < (3,8))'
                if ($LASTEXITCODE -eq 0) { $python = $candidate; break }
            }
        }
    }
    if (-not $python) { throw 'No se encontro Python 3.8+ ni el Python portatil de ManifestBro.' }
    Push-Location $cache
    try { & $python $pyFile $IP }
    finally { Pop-Location }
}
function Verificar-Root {
    Write-Host 'En Homebrew Channel, abre Settings, activa SSH y Block system updates; reinicia desde Homebrew.'
    [void](Read-Host 'Presiona Enter cuando el televisor haya reiniciado')
    return (Tiene-Root)
}

function Instalar-IPK($app) {
    $release = Invoke-RestMethod -Uri ("https://api.github.com/repos/{0}/releases/latest" -f $app.repo)
    $assets = @($release.assets | Where-Object { $_.name -like "$($app.id)_*.ipk" })
    if ($assets.Count -ne 1) { throw "No se encontro un unico IPK de $($app.nombre)." }
    $asset = $assets[0]
    if ($asset.browser_download_url -notmatch '^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/releases/download/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.ipk$') { throw 'URL IPK inesperada.' }
    Write-Host "Instalando $($app.nombre) $($release.tag_name)"
    $shell = @'
set -eu
app='__ID__'
url='__URL__'
ipk="/tmp/$app.ipk"
out="/tmp/$app-install.log"
curl -fsSL "$url" -o "$ipk"
luna-send -n 100 -w 180000 luna://com.webos.appInstallService/dev/install "{\"id\":\"$app\",\"ipkUrl\":\"$ipk\",\"subscribe\":true}" </dev/null >"$out" 2>&1 &
pid=$!
n=0
while [ "$n" -lt 180 ] && kill -0 "$pid" 2>/dev/null; do
    grep -Eq '"statusValue"[[:space:]]*:[[:space:]]*30|"returnValue"[[:space:]]*:[[:space:]]*false|"errorCode"' "$out" && break
    sleep 1
    n=$((n+1))
done
kill "$pid" 2>/dev/null || :
wait "$pid" 2>/dev/null || :
cat "$out"
grep -Eq '"statusValue"[[:space:]]*:[[:space:]]*30' "$out"
test -f "/media/developer/apps/usr/palm/applications/$app/appinfo.json"
rm -f "$ipk" "$out"
echo "INSTALADO $app"
'@
    Ejecutar-TV ($shell.Replace('__ID__',$app.id).Replace('__URL__',$asset.browser_download_url))
}

function Instalar-OYG {
    $flag = if ($OygExperimental) { '1' } else { 'auto' }
    $shell = @'
set -eu
force='__FORCE__'
if [ "$force" = auto ]; then
    rel=$(sed -n 's/.*"webos_release"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' /var/run/nyx/os_info.json 2>/dev/null | head -n 1)
    [ -n "$rel" ] || rel=$(sed -n 's/.* release \([0-9][0-9.]*\).*/\1/p' /etc/starfish-release 2>/dev/null | head -n 1)
    echo "webOS detectado: $rel"
    case "${rel%%.*}" in
        5|6|7|8|9) export OYG_FORCE_UNSUPPORTED=1; echo "Own Your Glass: modo experimental original automatico." ;;
    esac
else
    export OYG_FORCE_UNSUPPORTED="$force"
fi
curl -fsSL https://raw.githubusercontent.com/JulioFerrero/own-your-glass/main/scripts/install-app.sh -o /tmp/oyg-install-app.sh
sh /tmp/oyg-install-app.sh
curl -fsSL https://github.com/JulioFerrero/own-your-glass/archive/refs/heads/main.tar.gz -o /tmp/oyg-toolkit.tar.gz
tar xzf /tmp/oyg-toolkit.tar.gz -C /tmp
sh /tmp/own-your-glass-main/install.sh
OYG_NETWORK_BLOCK=1 OYG_NETWORK_STRICT=1 /var/lib/own-your-glass/oyg harden
/var/lib/own-your-glass/oyg verify
rm -f /tmp/oyg-install-app.sh /tmp/oyg-toolkit.tar.gz
'@
    Ejecutar-TV ($shell.Replace('__FORCE__',$flag))
}

try {
    if (-not (Get-Command ssh.exe -ErrorAction SilentlyContinue)) { throw 'Windows necesita su cliente OpenSSH.' }
    if (-not $Fase) {
        Write-Host '1. Root persistente + Homebrew Channel'
        Write-Host '2. OTA + Luma + Home Chooser + YouTube Cobalt + Xuper + Own Your Glass'
        $Fase = Read-Host 'Fase'
        if ($Fase -notin @('1','2')) { throw 'Fase invalida.' }
    }
    if (-not $IP) { $IP = Seleccionar-TV }
    $ipObj = $null
    if (-not [Net.IPAddress]::TryParse($IP,[ref]$ipObj) -or $ipObj.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) { throw 'IP IPv4 invalida.' }
    $IP=$ipObj.ToString()
    if ($Fase -eq '1') {
        if (Tiene-Root -Silencioso) {
            Write-Host 'Root y Homebrew existentes.'
        } else {
            $existente = Read-Host 'Si ya tienes Homebrew y SSH activos, escribe S; si no, Enter'
            if ($existente -eq 'S') {
                if (-not (Tiene-Root)) { throw 'No se pudo verificar root y Homebrew existentes.' }
            } else {
                ManifestBro
                if ((Read-Host 'Homebrew Channel aparecio en el TV? (S/N)') -ne 'S') {
                    Write-Host 'ManifestBro no confirmado. Ejecutando alternativa SlopBro, sin Developer Mode.'
                    SlopBro
                }
            }
        }
        if (-not (Verificar-Root)) { throw 'Root y Homebrew no verificados tras reinicio. No ejecutes fase 2 hasta completar fase 1.' }
        Write-Host 'FASE 1 VERIFICADA: root y Homebrew Channel accesibles por SSH despues del reinicio.'
    } else {
        if (-not (Tiene-Root)) { throw 'Falta root SSH o Homebrew Channel. Completa fase 1.' }
        Ejecutar-TV 'touch /var/luna/preferences/webosbrew_block_updates && test -f /var/luna/preferences/webosbrew_block_updates'
        foreach ($app in $catalogo.apps) { Instalar-IPK $app }
        # OYG al final para no interferir con las descargas o la deteccion inicial.
        Instalar-OYG
        Ejecutar-TV 'luna-send -n 1 luna://com.webos.applicationManager/launch ''{"id":"org.webosbrew.homechooser"}'''
        Write-Host 'Selecciona Luma en Home Chooser y confirma con el control remoto.'
        [void](Read-Host 'Presiona Enter despues de seleccionar Luma y reiniciar desde Homebrew')
        if (-not (Tiene-Root)) { throw 'No se pudo verificar persistencia SSH despues del reinicio.' }
        Ejecutar-TV 'set -e; test -f /var/luna/preferences/webosbrew_block_updates; /var/lib/own-your-glass/oyg verify'
        foreach ($app in $catalogo.apps) {
            Ejecutar-TV ("test -f /media/developer/apps/usr/palm/applications/{0}/appinfo.json" -f $app.id)
        }
        Write-Host 'FASE 2: paquetes, OTA y OYG verificados tras reinicio. Comprueba el boton Home y reproduccion en pantalla.'
    }
    exit 0
} catch {
    Write-Host ("ERROR: " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
