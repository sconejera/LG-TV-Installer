param(
    [ValidateSet('1','2')][string]$Fase,
    [string]$IP,
    [switch]$OygExperimental,
    [ValidateSet('es','en')][string]$Lang
)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = 'SilentlyContinue'

# Cargar catálogo de aplicaciones y cadenas de idioma desde el directorio del script
$catalogo = Get-Content (Join-Path $PSScriptRoot 'aplicaciones.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$idiomas  = Get-Content (Join-Path $PSScriptRoot 'idiomas.json')      -Raw -Encoding UTF8 | ConvertFrom-Json
$cache    = Join-Path $env:TEMP 'LG-TV-Installer'
New-Item -ItemType Directory -Path $cache -Force | Out-Null

# Detectar idioma: parámetro > cultura del sistema > inglés por defecto
if (-not $Lang) {
    $cultura = (Get-Culture).TwoLetterISOLanguageName
    $Lang = if ($cultura -eq 'es') { 'es' } else { 'en' }
}

function T([string]$Key, [hashtable]$Vars=@{}) {
    # Devolver cadena localizada con sustitución de variables {clave}
    $obj = $idiomas.$Key
    if (-not $obj) { return $Key }
    $texto = $obj.$Lang
    if (-not $texto) { $texto = $obj.'en' }
    if (-not $texto) { return $Key }
    foreach ($k in $Vars.Keys) {
        $texto = $texto.Replace("{$k}", $Vars[$k])
    }
    return $texto
}

# Banner y descargo de responsabilidad al inicio
Write-Host (T 'banner')
Write-Host ''
Write-Host (T 'disclaimer') -ForegroundColor Yellow
Write-Host ''

# ── Funciones de red y SSH ──────────────────────────────────────────────────

function Seleccionar-TV {
    # Descubrimiento SSDP de televisores LG en la red local
    Write-Host (T 'detectando_tv')
    $udp = New-Object Net.Sockets.UdpClient
    $encontrados = @{}
    try {
        $udp.Client.ReceiveTimeout = 700
        $st = 'urn:lge-com:service:webos-second-screen:1'
        $msg = "M-SEARCH * HTTP/1.1`r`nHOST: 239.255.255.250:1900`r`nMAN: " + [char]34 + "ssdp:discover" + [char]34 + "`r`nMX: 2`r`nST: $st`r`n`r`n"
        $bytes = [Text.Encoding]::ASCII.GetBytes($msg)
        $dest = New-Object Net.IPEndPoint ([Net.IPAddress]::Parse('239.255.255.250'), 1900)
        [void]$udp.Send($bytes, $bytes.Length, $dest)
        $reloj = [Diagnostics.Stopwatch]::StartNew()
        while ($reloj.Elapsed.TotalSeconds -lt 4) {
            $origen = New-Object Net.IPEndPoint ([Net.IPAddress]::Any, 0)
            try {
                $data = $udp.Receive([ref]$origen)
                $respuesta = [Text.Encoding]::ASCII.GetString($data)
                if ($respuesta -match 'webos|lge-com') { $encontrados[$origen.Address.ToString()] = $true }
            } catch [Net.Sockets.SocketException] {}
        }
    } finally { $udp.Close() }
    $lista = @($encontrados.Keys | Sort-Object)
    if ($lista.Count -gt 0) {
        for ($i = 0; $i -lt $lista.Count; $i++) { Write-Host "$($i+1). $($lista[$i])" }
        $op = Read-Host (T 'tv_numero')
        $n = 0
        if ([int]::TryParse($op, [ref]$n) -and $n -ge 1 -and $n -le $lista.Count) { return $lista[$n - 1] }
    } else {
        Write-Host (T 'ssdp_fallo')
    }
    return (Read-Host (T 'tv_ip_manual'))
}

# OpenSSH de Windows no implementa ControlMaster: reutilizar la contraseña en memoria.
$script:SSHPassword = 'alpine'
$script:SSHExit = 255
$script:SSHError = ''
$script:AskPassPath = $null
$script:AuthPattern = 'permission denied|authentication failed|auth fail|no supported authentication|auth cancel'
$script:HostKeyPattern = 'host key verification failed|host key.*changed|hostkey has been changed|reject hostkey|remote host identification has changed'
$script:BootCommand = 'cat /proc/sys/kernel/random/boot_id 2>/dev/null || :; cat /proc/uptime 2>/dev/null || :'
$script:OtaCommand = 'touch /var/luna/preferences/webosbrew_block_updates && test -f /var/luna/preferences/webosbrew_block_updates'
$script:OtaVerify = @'
set -e
test -f /var/luna/preferences/webosbrew_block_updates
# Verificar la redireccion efectiva que Homebrew Channel aplica al arrancar.
for host in snu.lge.com su-dev.lge.com su.lge.com su-ssl.lge.com; do
    awk -v h="$host" '$1=="127.0.0.1" || $1=="::1" {for(i=2;i<=NF && $i !~ /^#/;i++) if($i==h) found=1} END{exit !found}' /etc/hosts
done
'@

function Get-AskPass {
    if (-not $script:AskPassPath) {
        # Usar el compilador .NET incluido en Windows PowerShell; archivo temporal, no una dependencia.
        $path = Join-Path $cache ('ssh-askpass-' + [guid]::NewGuid().ToString('N') + '.exe')
        $script:AskPassPath = $path
        $source = @'
using System;
public static class LgtvAskPass {
    public static int Main(string[] args) {
        if (args.Length == 0 || args[0].IndexOf("password", StringComparison.OrdinalIgnoreCase) < 0) return 1;
        string value = Environment.GetEnvironmentVariable("LGTV_SSH_PASSWORD");
        if (value == null) return 1;
        Console.WriteLine(value);
        return 0;
    }
}
'@
        Add-Type -TypeDefinition $source -Language CSharp -OutputAssembly $path -OutputType ConsoleApplication -ErrorAction Stop | Out-Null
    }
    return $script:AskPassPath
}

function Invoke-SSHNative([string]$Comando, [switch]$ConPassword) {
    $argsSsh = @('-o', 'ConnectTimeout=5', '-o', 'StrictHostKeyChecking=accept-new')
    if ($ConPassword) {
        $argsSsh += @('-o', 'BatchMode=no', '-o', 'NumberOfPasswordPrompts=1', '-o', 'PreferredAuthentications=password,keyboard-interactive')
        $helper = Get-AskPass
    } else { $argsSsh += @('-o', 'BatchMode=yes') }
    $names = @('SSH_ASKPASS','SSH_ASKPASS_REQUIRE','DISPLAY','LGTV_SSH_PASSWORD')
    $old = @{}
    foreach ($name in $names) { $old[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
    $errFile = [IO.Path]::GetTempFileName()
    try {
        if ($ConPassword) {
            $env:SSH_ASKPASS = $helper
            $env:SSH_ASKPASS_REQUIRE = 'force'
            $env:DISPLAY = ':0'
            $env:LGTV_SSH_PASSWORD = $script:SSHPassword
        }
        # Los mensajes de stderr de un ejecutable no deben convertirse en excepciones PowerShell.
        $ErrorActionPreference = 'Continue'
        $stdout = @(& ssh.exe @argsSsh "root@$IP" $Comando 2> $errFile)
        $code = $LASTEXITCODE
        $stderr = Get-Content -LiteralPath $errFile -Raw -ErrorAction SilentlyContinue
        return [pscustomobject]@{ Code = $code; Out = $stdout; Err = [string]$stderr }
    } finally {
        Remove-Item -LiteralPath $errFile -Force -ErrorAction SilentlyContinue
        foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $old[$name], 'Process') }
    }
}

function SSH([string]$Comando, [switch]$Silencioso) {
    $r = Invoke-SSHNative $Comando
    if ($r.Code -eq 255 -and $r.Err -match $script:AuthPattern) {
        $r = Invoke-SSHNative $Comando -ConPassword
        if ($r.Code -eq 255 -and $r.Err -match $script:AuthPattern -and -not $Silencioso) {
            $secret = Read-Host (T 'ssh_password_prompt' @{ip=$IP}) -AsSecureString
            $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
            try { $script:SSHPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
            finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr); $secret.Dispose() }
            $r = Invoke-SSHNative $Comando -ConPassword
        }
    }
    $script:SSHExit = $r.Code
    $script:SSHError = $r.Err
    if (-not $Silencioso -and $r.Err) { Write-Host $r.Err }
    $r.Out
}

function Comprobar-Conexion {
    if ($script:SSHExit -eq 255) {
        if ($script:SSHError -match $script:HostKeyPattern) { throw [System.UnauthorizedAccessException]::new((T 'ssh_hostkey_fallo')) }
        if ($script:SSHError -match $script:AuthPattern) { throw [System.UnauthorizedAccessException]::new((T 'ssh_auth_fallo')) }
    }
}

function Ejecutar-TV([string]$Comando) {
    $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Comando.Replace([string][char]13, '')))
    SSH "printf %s $b64 | base64 -d | sh"
    Comprobar-Conexion
    if ($script:SSHExit -ne 0) { throw (T 'operacion_remota_fallida' @{code = "$script:SSHExit"}) }
}

function Tiene-Root([switch]$Silencioso) {
    $cmd = 'id -u; test -f /media/developer/apps/usr/palm/applications/org.webosbrew.hbchannel/appinfo.json && echo HBC_OK'
    $salida = @(SSH $cmd -Silencioso:$Silencioso)
    if ($Silencioso -and $script:SSHExit -eq 255 -and $script:SSHError -match $script:AuthPattern) {
        $salida = @(SSH $cmd)
    }
    Comprobar-Conexion
    return ($script:SSHExit -eq 0 -and $salida -contains '0' -and $salida -contains 'HBC_OK')
}

function Descargar([string]$Url, [string]$Destino) {
    Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $Destino
}

function Esperar-SSH([int]$Timeout = 180, [int]$Intervalo = 10) {
    Write-Host (T 'esperando_ssh')
    $reloj = [Diagnostics.Stopwatch]::StartNew()
    while ($reloj.Elapsed.TotalSeconds -lt $Timeout) {
        if (Tiene-Root -Silencioso) {
            Write-Host (T 'ssh_conectado')
            return $true
        }
        Start-Sleep -Seconds $Intervalo
    }
    Write-Host (T 'ssh_timeout')
    return $false
}

function Estado-Arranque {
    $salida = @(SSH $script:BootCommand -Silencioso)
    if ($script:SSHExit -eq 255 -and $script:SSHError -match $script:AuthPattern) {
        $salida = @(SSH $script:BootCommand)
    }
    Comprobar-Conexion
    if ($script:SSHExit -ne 0) { return $null }
    $boot = $null
    $uptime = $null
    foreach ($linea in $salida) {
        $linea = $linea.Trim()
        if ($linea -match '^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$') { $boot = $linea.ToLowerInvariant() }
        elseif ($linea -match '^([0-9]+(\.[0-9]+)?)\s+[0-9]+(\.[0-9]+)?$') {
            $valor = 0.0
            if ([double]::TryParse($Matches[1], [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$valor) -and -not [double]::IsInfinity($valor) -and -not [double]::IsNaN($valor)) { $uptime = $valor }
        }
    }
    if (-not $boot -and $null -eq $uptime) { return $null }
    return [pscustomobject]@{ Boot = $boot; Uptime = $uptime }
}

function Arranque-Distinto($Antes, $Despues) {
    if ($null -eq $Antes -or $null -eq $Despues) { return $false }
    if ($Antes.Boot -and $Despues.Boot) { return ($Antes.Boot -ne $Despues.Boot) }
    return ($null -ne $Antes.Uptime -and $null -ne $Despues.Uptime -and $Despues.Uptime -lt $Antes.Uptime)
}

function Esperar-Reinicio($Antes, [int]$Timeout = 300, [int]$Intervalo = 5) {
    if ($null -eq $Antes) { throw (T 'reinicio_no_verificado') }
    Write-Host (T 'esperando_reinicio')
    $reloj = [Diagnostics.Stopwatch]::StartNew()
    while ($reloj.Elapsed.TotalSeconds -lt $Timeout) {
        $despues = Estado-Arranque
        if ((Arranque-Distinto $Antes $despues) -and (Tiene-Root -Silencioso)) { return }
        Start-Sleep -Seconds $Intervalo
    }
    throw (T 'reinicio_no_verificado')
}

# ── Métodos de root ─────────────────────────────────────────────────────────

function ManifestBro {
    Write-Host (T 'ejecutando_manifestbro')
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
    Write-Host (T 'ejecutando_slopbro')
    $pyFile = Join-Path $cache 'slopbro_packed.py'
    Descargar 'https://github.com/throwaway96/slopbro/releases/download/v0.1.0/slopbro_packed.py' $pyFile
    # Buscar Python: primero el portable de ManifestBro, luego el del sistema
    $portable = Join-Path $cache 'manifestbro-main\python\python.exe'
    $python = $null
    if (Test-Path $portable) { $python = $portable }
    else {
        foreach ($candidate in @('python.exe', 'py.exe')) {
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

# ── Instalación de aplicaciones ─────────────────────────────────────────────

function Instalar-IPK($app) {
    $release = Invoke-RestMethod -Uri ("https://api.github.com/repos/{0}/releases/latest" -f $app.repo)
    if ($app.ipk_prefix) {
        # Filtrar assets por prefijo definido en la app + extensión .ipk
        $assets = @($release.assets | Where-Object { $_.name -like "$($app.ipk_prefix)*.ipk" })
        if ($app.ipk_filter -and $assets.Count -gt 1) {
            # Seleccionar el asset que contiene el filtro (ej. "1080p")
            $filtered = @($assets | Where-Object { $_.name -like "*$($app.ipk_filter)*" })
            if ($filtered.Count -gt 0) { $assets = $filtered }
        }
    } else {
        # Patrón clásico: {id}_*.ipk
        $assets = @($release.assets | Where-Object { $_.name -like "$($app.id)_*.ipk" })
    }
    if ($assets.Count -ne 1) { throw (T 'ipk_no_encontrado' @{nombre = $app.nombre}) }
    $asset = $assets[0]
    # URL relajada: cualquier descarga de release de GitHub terminada en .ipk
    if ($asset.browser_download_url -notmatch '^https://github\.com/.+/releases/download/.+\.ipk$') {
        throw (T 'url_ipk_inesperada')
    }
    Write-Host (T 'instalando_app' @{nombre = $app.nombre; version = $release.tag_name})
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
    Ejecutar-TV ($shell.Replace('__ID__', $app.id).Replace('__URL__', $asset.browser_download_url))
    Write-Host (T 'app_instalada' @{nombre = $app.nombre})
}

function Instalar-OYG {
    Write-Host (T 'oyg_instalando')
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
    Ejecutar-TV ($shell.Replace('__FORCE__', $flag))
}

function Seleccionar-Apps {
    $apps = @($catalogo.apps)
    $descKey = "descripcion_$Lang"
    $opciones = @($apps | ForEach-Object { "{0} — {1}" -f $_.nombre, $_.$descKey })
    $opciones += (T 'oyg_descripcion')
    $marcas = @(foreach ($opcion in $opciones) { $true })
    while ($true) {
        Write-Host (T 'apps_seleccion')
        for ($i = 0; $i -lt $opciones.Count; $i++) {
            $marca = if ($marcas[$i]) { 'x' } else { ' ' }
            Write-Host ("  [{0}] {1}. {2}" -f $marca, ($i + 1), $opciones[$i])
        }
        $respuesta = (Read-Host (T 'apps_prompt')).Trim()
        if (-not $respuesta) {
            $elegidas = @(for ($i = 0; $i -lt $apps.Count; $i++) {
                if ($marcas[$i]) { $apps[$i] }
            })
            return [pscustomobject]@{ Apps = $elegidas; Optimizar = $marcas[-1] }
        }
        $indices = @()
        $valido = $true
        foreach ($parte in ($respuesta -split '[,\s]+')) {
            $numero = 0
            if (-not [int]::TryParse($parte, [ref]$numero) -or $numero -lt 1 -or $numero -gt $opciones.Count) {
                $valido = $false
                break
            }
            $indices += ($numero - 1)
        }
        if (-not $valido) { Write-Host (T 'apps_numero_invalido'); continue }
        foreach ($i in ($indices | Select-Object -Unique)) { $marcas[$i] = -not $marcas[$i] }
    }
}

# ── Flujo principal ─────────────────────────────────────────────────────────

try {
    if (-not (Get-Command ssh.exe -ErrorAction SilentlyContinue)) { throw (T 'ssh_no_encontrado') }

    # Menú de fase
    if (-not $Fase) {
        Write-Host (T 'fase1_titulo')
        Write-Host (T 'fase2_titulo')
        $Fase = Read-Host (T 'fase_prompt')
        if ($Fase -notin @('1', '2')) { throw (T 'fase_invalida') }
    }

    if ($Fase -eq '2') {
        $seleccion = Seleccionar-Apps
        $appsElegidas = @($seleccion.Apps)
        $optimizar = $seleccion.Optimizar
        if ($appsElegidas.Count -eq 0 -and -not $optimizar) {
            Write-Host (T 'apps_ninguna')
            exit 0
        }
        $ids = @($appsElegidas | ForEach-Object { $_.id })
        $configurarLuma = ('com.ecklf.luma' -in $ids) -and ('org.webosbrew.homechooser' -in $ids)
    }

    # Selección de televisor por SSDP o IP manual
    if (-not $IP) { $IP = Seleccionar-TV }
    $ipObj = $null
    if (-not [Net.IPAddress]::TryParse($IP, [ref]$ipObj) -or $ipObj.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) {
        throw 'IP IPv4 invalida.'
    }
    $IP = $ipObj.ToString()

    if ($Fase -eq '1') {
        if (Tiene-Root -Silencioso) {
            Write-Host (T 'root_existente')
        } else {
            $rooteado = $false
            foreach ($metodo in @('ManifestBro','SlopBro')) {
                try { & $metodo }
                catch { Write-Host ("$metodo`: " + $_.Exception.Message) }
                Write-Host (T 'activa_ssh_instrucciones')
                if (Esperar-SSH -Timeout 180 -Intervalo 10) { $rooteado = $true; break }
            }
            if (-not $rooteado -and -not (Esperar-SSH -Timeout 300 -Intervalo 10)) { throw (T 'root_fallido') }
        }
        Ejecutar-TV $script:OtaCommand
        $antes = Estado-Arranque
        Esperar-Reinicio $antes
        Ejecutar-TV $script:OtaVerify
        Write-Host (T 'ota_bloqueado')
        Write-Host (T 'root_verificado')
        Write-Host (T 'fase1_completa')
    } else {
        if (-not (Tiene-Root -Silencioso)) { throw (T 'falta_root') }
        Ejecutar-TV $script:OtaCommand
        Write-Host (T 'apps_titulo')
        $descKey = "descripcion_$Lang"
        foreach ($app in $appsElegidas) { Write-Host ("  - {0}: {1}" -f $app.nombre, $app.$descKey) }
        $fallidos = @()
        foreach ($app in $appsElegidas) {
            try { Instalar-IPK $app }
            catch [System.UnauthorizedAccessException] { throw }
            catch {
                $fallidos += $app.nombre
                Write-Host (T 'app_fallo' @{nombre = $app.nombre; error = $_.Exception.Message})
            }
        }
        if ($optimizar) { Instalar-OYG }
        if ($fallidos.Count -gt 0) { throw (T 'fase2_incompleta' @{total = "$($fallidos.Count)"}) }
        $antes = Estado-Arranque
        if ($null -eq $antes) { throw (T 'reinicio_no_verificado') }
        if ($configurarLuma) {
            Write-Host (T 'abrir_homechooser')
            Ejecutar-TV 'luna-send -n 1 luna://com.webos.applicationManager/launch ''{"id":"org.webosbrew.homechooser"}'' </dev/null'
        }
        Esperar-Reinicio $antes
        Write-Host (T 'fase2_verificando')
        Ejecutar-TV $script:OtaVerify
        Write-Host (T 'ota_bloqueado')
        if ($optimizar) {
            Ejecutar-TV '/var/lib/own-your-glass/oyg verify'
            Write-Host (T 'oyg_verificado')
        }
        foreach ($app in $appsElegidas) {
            Ejecutar-TV ("test -f /media/developer/apps/usr/palm/applications/{0}/appinfo.json" -f $app.id)
        }
        if ($configurarLuma) {
            try { Ejecutar-TV 'test "$(cat /var/lib/webosbrew/homechooser/home 2>/dev/null)" = com.ecklf.luma && test -e /var/lib/webosbrew/init.d/homechooser' }
            catch [System.UnauthorizedAccessException] { throw }
            catch { throw (T 'luma_no_detectado') }
            Write-Host (T 'luma_verificado')
        }
        Write-Host (T 'fase2_completa' @{total = "$($appsElegidas.Count)"})
    }
    exit 0
} catch {
    Write-Host ((T 'error_prefix') + ": " + $_.Exception.Message) -ForegroundColor Red
    exit 1
} finally {
    $script:SSHPassword = $null
    if ($script:AskPassPath) { Remove-Item -LiteralPath $script:AskPassPath -Force -ErrorAction SilentlyContinue }
}
