#!/usr/bin/env python3
"""LG-TV-Installer v1.3.1: instalador automatizado para televisores LG webOS."""
import argparse
import atexit
import getpass
import math
import os
import base64
import ipaddress
import json
import locale
from pathlib import Path
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

# --- Constantes ---

SCRIPT_DIR = Path(__file__).resolve().parent
CATALOGO = SCRIPT_DIR / "aplicaciones.json"
CACHE = Path(tempfile.gettempdir()) / "LG-TV-Installer"
_UNIX = platform.system() != "Windows"
_CONTROL = str(Path(tempfile.gettempdir()) / f"lgtv-ssh-{os.getpid()}-%h")
_PASSWORDS = {}
_ASKPASS_DIR = None
_AUTH_RE = re.compile(r"permission denied|authentication failed|auth fail|no supported authentication|auth cancel", re.I)
_HOSTKEY_RE = re.compile(r"host key verification failed|host key.*changed|reject hostkey|hostkey has been changed", re.I)
_OTA = "touch /var/luna/preferences/webosbrew_block_updates && test -f /var/luna/preferences/webosbrew_block_updates"
_VERIFY_OTA = """set -e
test -f /var/luna/preferences/webosbrew_block_updates
# Verificar la redireccion efectiva que Homebrew Channel aplica al arrancar.
for host in snu.lge.com su-dev.lge.com su.lge.com su-ssl.lge.com; do
    awk -v h="$host" '$1=="127.0.0.1" || $1=="::1" {for(i=2;i<=NF && $i !~ /^#/;i++) if($i==h) found=1} END{exit !found}' /etc/hosts
done"""
_BOOT_CMD = "cat /proc/sys/kernel/random/boot_id 2>/dev/null || :; cat /proc/uptime 2>/dev/null || :"
_LUMA_CMD = 'test "$(cat /var/lib/webosbrew/homechooser/home 2>/dev/null)" = com.ecklf.luma && test -e /var/lib/webosbrew/init.d/homechooser'
HBC = "/media/developer/apps/usr/palm/applications/org.webosbrew.hbchannel/appinfo.json"
IPK_SHELL = "set -eu\napp='__ID__'\nurl='__URL__'\nipk=\"/tmp/$app.ipk\"\nout=\"/tmp/$app-install.log\"\ncurl -fsSL \"$url\" -o \"$ipk\"\nluna-send -n 100 -w 180000 luna://com.webos.appInstallService/dev/install \"{\\\"id\\\":\\\"$app\\\",\\\"ipkUrl\\\":\\\"$ipk\\\",\\\"subscribe\\\":true}\" </dev/null >\"$out\" 2>&1 &\npid=$!\nn=0\nwhile [ \"$n\" -lt 180 ] && kill -0 \"$pid\" 2>/dev/null; do\n    grep -Eq '\"statusValue\"[[:space:]]*:[[:space:]]*30|\"returnValue\"[[:space:]]*:[[:space:]]*false|\"errorCode\"' \"$out\" && break\n    sleep 1\n    n=$((n+1))\ndone\nkill \"$pid\" 2>/dev/null || :\nwait \"$pid\" 2>/dev/null || :\ncat \"$out\"\ngrep -Eq '\"statusValue\"[[:space:]]*:[[:space:]]*30' \"$out\"\ntest -f \"/media/developer/apps/usr/palm/applications/$app/appinfo.json\"\nrm -f \"$ipk\" \"$out\"\necho \"INSTALADO $app\""
OYG_SHELL = "set -eu\nforce='__FORCE__'\nif [ \"$force\" = auto ]; then\n    rel=$(sed -n 's/.*\"webos_release\"[[:space:]]*:[[:space:]]*\"\\([^\"]*\\)\".*/\\1/p' /var/run/nyx/os_info.json 2>/dev/null | head -n 1)\n    [ -n \"$rel\" ] || rel=$(sed -n 's/.* release \\([0-9][0-9.]*\\).*/\\1/p' /etc/starfish-release 2>/dev/null | head -n 1)\n    echo \"webOS detectado: $rel\"\n    case \"${rel%%.*}\" in\n        5|6|7|8|9) export OYG_FORCE_UNSUPPORTED=1; echo \"Own Your Glass: modo experimental original automatico.\" ;;\n    esac\nelse\n    export OYG_FORCE_UNSUPPORTED=\"$force\"\nfi\ncurl -fsSL https://raw.githubusercontent.com/JulioFerrero/own-your-glass/main/scripts/install-app.sh -o /tmp/oyg-install-app.sh\nsh /tmp/oyg-install-app.sh\ncurl -fsSL https://github.com/JulioFerrero/own-your-glass/archive/refs/heads/main.tar.gz -o /tmp/oyg-toolkit.tar.gz\ntar xzf /tmp/oyg-toolkit.tar.gz -C /tmp\nsh /tmp/own-your-glass-main/install.sh\nOYG_NETWORK_BLOCK=1 OYG_NETWORK_STRICT=1 /var/lib/own-your-glass/oyg harden\n/var/lib/own-your-glass/oyg verify\nrm -f /tmp/oyg-install-app.sh /tmp/oyg-toolkit.tar.gz"

# --- Internacionalización ---

IDIOMAS = json.loads((SCRIPT_DIR / "idiomas.json").read_text(encoding="utf-8"))


def _detectar_idioma():
    """Detecta el idioma del sistema. Devuelve 'es' o 'en'."""
    try:
        loc = locale.getlocale()[0] or locale.getdefaultlocale()[0] or ""
    except (ValueError, AttributeError):
        loc = ""
    return "es" if "es" in loc.lower() else "en"


LANG = _detectar_idioma()


def t(key, **kwargs):
    """Devuelve texto traducido por clave con fallback a español."""
    texto = IDIOMAS.get(key, {}).get(LANG) or IDIOMAS.get(key, {}).get("es", key)
    return texto.format(**kwargs) if kwargs else texto


# --- Funciones auxiliares ---


class SSHConnectionError(RuntimeError):
    """La autenticación o la clave del servidor impiden continuar."""


def descargar(url, destino):
    """Descarga un archivo desde una URL a la ruta destino."""
    with urllib.request.urlopen(url, timeout=90) as respuesta:
        with destino.open("wb") as archivo:
            shutil.copyfileobj(respuesta, archivo)


def _askpass():
    """Helper temporal del OpenSSH existente; no instala paquetes."""
    global _ASKPASS_DIR
    if _ASKPASS_DIR is None:
        _ASKPASS_DIR = tempfile.TemporaryDirectory(prefix="lgtv-askpass-")
        atexit.register(_ASKPASS_DIR.cleanup)
        path = Path(_ASKPASS_DIR.name) / "askpass"
        path.write_text('#!' + (shutil.which("sh") or "/bin/sh") + '\ncase "$1" in *[Pp]assword*) printf "%s\\n" "$LGTV_SSH_PASSWORD";; *) exit 1;; esac\n', encoding="utf-8")
        path.chmod(0o700)
    return str(Path(_ASKPASS_DIR.name) / "askpass")


def _auth_failed(result):
    return result.returncode == 255 and bool(_AUTH_RE.search(getattr(result, "stderr", "") or ""))


def _check_connection(result):
    if result.returncode == 255:
        if _HOSTKEY_RE.search(getattr(result, "stderr", "") or ""):
            raise SSHConnectionError(t("ssh_hostkey_fallo"))
        if _auth_failed(result):
            raise SSHConnectionError(t("ssh_auth_fallo"))


def ssh(ip, comando, silencioso=False, capturar=False):
    """Claves existentes primero; contraseña por defecto o de la sesión después."""
    opciones = ["-o", "ConnectTimeout=5", "-o", "StrictHostKeyChecking=accept-new"]
    if _UNIX:
        opciones += ["-o", "ControlMaster=auto", "-o", f"ControlPath={_CONTROL}", "-o", "ControlPersist=300"]

    def llamar(extra, env=None):
        return subprocess.run(["ssh"] + opciones + extra + [f"root@{ip}", comando],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)

    def con_password(password):
        env = os.environ.copy()
        env.update(SSH_ASKPASS=_askpass(), SSH_ASKPASS_REQUIRE="force", DISPLAY=env.get("DISPLAY") or ":0",
                   LGTV_SSH_PASSWORD=password)
        return llamar(["-o", "NumberOfPasswordPrompts=1", "-o", "BatchMode=no",
                       "-o", "PreferredAuthentications=password,keyboard-interactive"], env)

    resultado = llamar(["-o", "BatchMode=yes"])
    if _auth_failed(resultado) and _UNIX:
        password = _PASSWORDS.get(ip, "alpine")
        resultado = con_password(password)
        if _auth_failed(resultado) and not silencioso:
            password = getpass.getpass(t("ssh_password_prompt", ip=ip))
            resultado = con_password(password)
        if resultado.returncode != 255:
            _PASSWORDS[ip] = password
    elif _auth_failed(resultado) and not silencioso:
        resultado = llamar(["-o", "NumberOfPasswordPrompts=1"])

    if not capturar and resultado.stdout:
        print(resultado.stdout, end="")
    if not silencioso and resultado.stderr:
        print(resultado.stderr, end="", file=sys.stderr)
    return resultado


def ejecutar_tv(ip, comando):
    """Ejecuta un script en el televisor codificado en base64."""
    b64 = base64.b64encode(comando.encode("utf-8")).decode("ascii")
    resultado = ssh(ip, f"printf %s {b64} | base64 -d | sh")
    _check_connection(resultado)
    if resultado.returncode:
        raise RuntimeError(t("operacion_remota_fallida", code=resultado.returncode))


def tiene_root(ip, silencioso=False):
    resultado = ssh(ip, f"id -u; test -f {HBC} && echo HBC_OK", silencioso=silencioso, capturar=True)
    if not silencioso or _HOSTKEY_RE.search(getattr(resultado, "stderr", "") or ""):
        _check_connection(resultado)
    if silencioso and _auth_failed(resultado):
        return tiene_root(ip, silencioso=False)
    lineas = (resultado.stdout or "").splitlines()
    return resultado.returncode == 0 and "0" in lineas and "HBC_OK" in lineas


def verificar_root(ip):
    return tiene_root(ip, silencioso=True)


def _limpiar_ssh(ip):
    if _UNIX:
        subprocess.run(["ssh", "-o", f"ControlPath={_CONTROL}", "-O", "exit", f"root@{ip}"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def esperar_ssh(ip, timeout=180, intervalo=10):
    print(t("esperando_ssh"))
    fin = time.monotonic() + timeout
    while time.monotonic() < fin:
        if verificar_root(ip):
            print(t("ssh_conectado"))
            return True
        time.sleep(min(intervalo, max(0, fin - time.monotonic())))
    print(t("ssh_timeout"))
    return False


def _estado_arranque(ip):
    r = ssh(ip, _BOOT_CMD, silencioso=True, capturar=True)
    if _auth_failed(r):
        r = ssh(ip, _BOOT_CMD, silencioso=False, capturar=True)
    _check_connection(r)
    if r.returncode != 0:
        return None
    boot = None
    uptime = None
    for line in (r.stdout or "").splitlines():
        line = line.strip()
        if re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", line):
            boot = line.lower()
        elif re.fullmatch(r"[0-9]+(?:\.[0-9]+)?\s+[0-9]+(?:\.[0-9]+)?", line):
            valor = float(line.split()[0])
            if math.isfinite(valor):
                uptime = valor
    return (boot, uptime) if boot or uptime is not None else None


def _arranque_distinto(antes, despues):
    if not antes or not despues:
        return False
    if antes[0] and despues[0]:
        return antes[0] != despues[0]
    return antes[1] is not None and despues[1] is not None and despues[1] < antes[1]


def esperar_reinicio(ip, antes, timeout=300, intervalo=5):
    if antes is None:
        raise RuntimeError(t("reinicio_no_verificado"))
    print(t("esperando_reinicio"))
    _limpiar_ssh(ip)
    fin = time.monotonic() + timeout
    while time.monotonic() < fin:
        despues = _estado_arranque(ip)
        if _arranque_distinto(antes, despues) and verificar_root(ip):
            return
        time.sleep(min(intervalo, max(0, fin - time.monotonic())))
    raise RuntimeError(t("reinicio_no_verificado"))


# --- Descubrimiento de televisores ---


def seleccionar_tv():
    """Descubre televisores LG por SSDP o pide IP manual."""
    destino = ("239.255.255.250", 1900)
    mensaje = (
        'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\n'
        'MAN: "ssdp:discover"\r\nMX: 2\r\n'
        'ST: urn:lge-com:service:webos-second-screen:1\r\n\r\n'
    )
    encontrados = set()
    print(t("detectando_tv"))
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(0.7)
            sock.sendto(mensaje.encode("ascii"), destino)
            fin = time.monotonic() + 4
            while time.monotonic() < fin:
                try:
                    respuesta, origen = sock.recvfrom(65535)
                except socket.timeout:
                    continue
                if re.search(rb"webos|lge-com", respuesta, re.I):
                    encontrados.add(origen[0])
    except OSError:
        print(t("ssdp_fallo"))
    lista = sorted(encontrados)
    if lista:
        for i, direccion in enumerate(lista, 1):
            print(f"{i}. {direccion}")
        opcion = input(t("tv_numero"))
        if opcion.isdigit() and 1 <= int(opcion) <= len(lista):
            return lista[int(opcion) - 1]
    return input(t("tv_ip_manual")).strip()


# --- Métodos de root ---


def manifestbro(ip):
    """Ejecuta ManifestBro para obtener root."""
    archivo = CACHE / "manifestbro.zip"
    descargar("https://github.com/slatinsky/manifestbro/archive/refs/heads/main.zip", archivo)
    with zipfile.ZipFile(archivo) as zip_ref:
        zip_ref.extractall(CACHE)
    carpeta = CACHE / "manifestbro-main"
    resultado = subprocess.run(
        [sys.executable, "launcher.py", "--tv-ip", ip, "--method", "manifestbro"],
        cwd=carpeta,
    )
    if resultado.returncode:
        print(f"ManifestBro: código de salida {resultado.returncode}")


def slopbro(ip):
    """Ejecuta SlopBro para obtener root sin Developer Mode."""
    archivo = CACHE / "slopbro_packed.py"
    descargar("https://github.com/throwaway96/slopbro/releases/download/v0.1.0/slopbro_packed.py", archivo)
    resultado = subprocess.run([sys.executable, str(archivo), ip], cwd=CACHE)
    if resultado.returncode:
        print(f"SlopBro: código de salida {resultado.returncode}")


# --- Instalación de aplicaciones ---


def instalar_ipk(ip, app):
    """Descarga e instala un IPK en el televisor desde GitHub Releases."""
    url_api = f"https://api.github.com/repos/{app['repo']}/releases/latest"
    with urllib.request.urlopen(url_api, timeout=90) as respuesta:
        release = json.load(respuesta)

    # Seleccionar asset IPK según campos de la app
    if "ipk_prefix" in app:
        assets = [
            a for a in release["assets"]
            if a["name"].startswith(app["ipk_prefix"]) and a["name"].endswith(".ipk")
        ]
        if "ipk_filter" in app and len(assets) > 1:
            filtrados = [a for a in assets if app["ipk_filter"] in a["name"]]
            if filtrados:
                assets = filtrados
    else:
        assets = [
            a for a in release["assets"]
            if a["name"].startswith(app["id"] + "_") and a["name"].endswith(".ipk")
        ]

    if len(assets) != 1:
        raise RuntimeError(t("ipk_no_encontrado", nombre=app["nombre"]))

    asset_url = assets[0]["browser_download_url"]
    if not re.fullmatch(r"https://github\.com/.+/releases/download/.+/[^/]+\.ipk", asset_url):
        raise RuntimeError(t("url_ipk_inesperada"))

    print(t("instalando_app", nombre=app["nombre"], version=release["tag_name"]), flush=True)
    ejecutar_tv(ip, IPK_SHELL.replace("__ID__", app["id"]).replace("__URL__", asset_url))
    print(t("app_instalada", nombre=app["nombre"]))


def instalar_oyg(ip, experimental):
    """Instala Own Your Glass en el televisor."""
    ejecutar_tv(ip, OYG_SHELL.replace("__FORCE__", "1" if experimental else "auto"))


def seleccionar_apps():
    """Checklist del catálogo para Windows/Linux/Termux en modo consola."""
    apps = json.loads(CATALOGO.read_text(encoding="utf-8"))["apps"]
    opciones = [f"{app['nombre']} — {app.get(f'descripcion_{LANG}', '')}" for app in apps]
    opciones.append(t("oyg_descripcion"))
    marcas = [True] * len(opciones)
    while True:
        print(t("apps_seleccion"))
        for numero, (nombre, marcada) in enumerate(zip(opciones, marcas), 1):
            print(f"  [{'x' if marcada else ' '}] {numero}. {nombre}")
        respuesta = input(t("apps_prompt")).strip()
        if not respuesta:
            return [app["nombre"] for app, marcada in zip(apps, marcas) if marcada], marcas[-1]
        try:
            indices = {int(n) - 1 for n in respuesta.replace(",", " ").split()}
            if not indices or any(i < 0 or i >= len(marcas) for i in indices):
                raise ValueError
        except ValueError:
            print(t("apps_numero_invalido"))
            continue
        for i in indices:
            marcas[i] = not marcas[i]


# --- Fases del instalador ---


def fase1(ip):
    """Obtener root y comprobar su persistencia y bloqueo OTA."""
    if verificar_root(ip):
        print(t("root_existente"))
    else:
        root_logrado = False
        for nombre, metodo, mensaje in (("ManifestBro", manifestbro, "ejecutando_manifestbro"),
                                        ("SlopBro", slopbro, "ejecutando_slopbro")):
            print(t(mensaje))
            try:
                metodo(ip)
            except Exception as exc:
                print(f"{nombre}: {exc}")
            print(t("activa_ssh_instrucciones"))
            if esperar_ssh(ip, timeout=180, intervalo=10):
                root_logrado = True
                break
        if not root_logrado and not esperar_ssh(ip, timeout=300, intervalo=10):
            raise RuntimeError(t("root_fallido"))

    ejecutar_tv(ip, _OTA)
    antes = _estado_arranque(ip)
    esperar_reinicio(ip, antes)
    ejecutar_tv(ip, _VERIFY_OTA)
    print(t("ota_bloqueado"))
    print(t("root_verificado"))
    print(t("fase1_completa"))


def fase2(ip, experimental, seleccion=None, optimizar=True):
    """Instalar y verificar únicamente las aplicaciones y opciones elegidas."""
    apps = json.loads(CATALOGO.read_text(encoding="utf-8"))["apps"]
    if seleccion is not None:
        apps = [app for app in apps if app["nombre"] in seleccion]
    if not apps and not optimizar:
        print(t("apps_ninguna"))
        return
    ids = {app["id"] for app in apps}
    configurar_luma = {"com.ecklf.luma", "org.webosbrew.homechooser"} <= ids
    if not verificar_root(ip):
        raise RuntimeError(t("falta_root"))
    ejecutar_tv(ip, _OTA)
    print(t("apps_titulo"))
    for app in apps:
        print(f"  · {app['nombre']} — {app.get(f'descripcion_{LANG}', '')}")

    fallidos = []
    for app in apps:
        try:
            instalar_ipk(ip, app)
        except SSHConnectionError:
            raise
        except Exception as exc:
            fallidos.append(app["nombre"])
            print(t("app_fallo", nombre=app["nombre"], error=str(exc)))
    if optimizar:
        print(t("oyg_instalando"))
        instalar_oyg(ip, experimental)
    if fallidos:
        raise RuntimeError(t("fase2_incompleta", total=str(len(fallidos))))
    antes = _estado_arranque(ip)
    if antes is None:
        raise RuntimeError(t("reinicio_no_verificado"))
    if configurar_luma:
        print(t("abrir_homechooser"))
        ejecutar_tv(ip, "luna-send -n 1 luna://com.webos.applicationManager/launch "
                        "'{\"id\":\"org.webosbrew.homechooser\"}' </dev/null")
    esperar_reinicio(ip, antes)

    print(t("fase2_verificando"))
    ejecutar_tv(ip, _VERIFY_OTA)
    print(t("ota_bloqueado"))
    if optimizar:
        ejecutar_tv(ip, "/var/lib/own-your-glass/oyg verify")
        print(t("oyg_verificado"))
    for app in apps:
        ejecutar_tv(ip, f"test -f /media/developer/apps/usr/palm/applications/{app['id']}/appinfo.json")
    if configurar_luma:
        try:
            ejecutar_tv(ip, _LUMA_CMD)
        except SSHConnectionError:
            raise
        except RuntimeError as exc:
            raise RuntimeError(t("luma_no_detectado")) from exc
        print(t("luma_verificado"))
    print(t("fase2_completa", total=len(apps)))


# --- Punto de entrada ---


def main():
    """Punto de entrada principal del instalador."""
    global LANG

    parser = argparse.ArgumentParser(description="LG-TV-Installer v1.3.1")
    parser.add_argument(
        "--fase", choices=("1", "2"),
        help="1: Root y Homebrew; 2: aplicaciones y optimización",
    )
    parser.add_argument(
        "--ip",
        help="IPv4 del televisor LG (omite para descubrir por SSDP)",
    )
    parser.add_argument(
        "--oyg-experimental", action="store_true",
        help="Forzar modo experimental de Own Your Glass",
    )
    parser.add_argument(
        "--lang", choices=("es", "en"),
        help="Idioma de la interfaz (es/en)",
    )
    args = parser.parse_args()

    # Aplicar idioma si se especificó por CLI
    if args.lang:
        LANG = args.lang

    # Banner y aviso legal
    print(t("banner"))
    print(t("disclaimer"))
    print()

    # Verificar dependencias
    if not shutil.which("ssh"):
        raise RuntimeError(t("ssh_no_encontrado"))

    CACHE.mkdir(parents=True, exist_ok=True)

    # Selección de fase
    fase = args.fase
    if not fase:
        print(t("fase1_titulo"))
        print(t("fase2_titulo"))
        fase = input(t("fase_prompt")).strip()

    if fase not in ("1", "2"):
        raise RuntimeError(t("fase_invalida"))

    seleccion, optimizar = None, True
    if fase == "2":
        seleccion, optimizar = seleccionar_apps()
        if not seleccion and not optimizar:
            print(t("apps_ninguna"))
            return 0

    # Selección de televisor
    ip = str(ipaddress.IPv4Address(args.ip or seleccionar_tv()))

    try:
        if fase == "1":
            fase1(ip)
        else:
            fase2(ip, args.oyg_experimental, seleccion, optimizar)
    finally:
        _limpiar_ssh(ip)

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print(f"\n{t('cancelado')}")
        sys.exit(130)
    except (OSError, RuntimeError, ValueError, EOFError) as exc:
        print(f"{t('error_prefix')}: {exc}", file=sys.stderr)
        sys.exit(1)
