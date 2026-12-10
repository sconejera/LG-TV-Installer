#!/usr/bin/env python3
"""LG-TV-Installer: instalador para Linux y Android (Termux)."""
import argparse
import base64
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

CATALOGO = Path(__file__).resolve().with_name("aplicaciones.json")
CACHE = Path(tempfile.gettempdir()) / "LG-TV-Installer"
HBC = "/media/developer/apps/usr/palm/applications/org.webosbrew.hbchannel/appinfo.json"
IPK_SHELL = "set -eu\napp='__ID__'\nurl='__URL__'\nipk=\"/tmp/$app.ipk\"\nout=\"/tmp/$app-install.log\"\ncurl -fsSL \"$url\" -o \"$ipk\"\nluna-send -n 100 -w 180000 luna://com.webos.appInstallService/dev/install \"{\\\"id\\\":\\\"$app\\\",\\\"ipkUrl\\\":\\\"$ipk\\\",\\\"subscribe\\\":true}\" </dev/null >\"$out\" 2>&1 &\npid=$!\nn=0\nwhile [ \"$n\" -lt 180 ] && kill -0 \"$pid\" 2>/dev/null; do\n    grep -Eq '\"statusValue\"[[:space:]]*:[[:space:]]*30|\"returnValue\"[[:space:]]*:[[:space:]]*false|\"errorCode\"' \"$out\" && break\n    sleep 1\n    n=$((n+1))\ndone\nkill \"$pid\" 2>/dev/null || :\nwait \"$pid\" 2>/dev/null || :\ncat \"$out\"\ngrep -Eq '\"statusValue\"[[:space:]]*:[[:space:]]*30' \"$out\"\ntest -f \"/media/developer/apps/usr/palm/applications/$app/appinfo.json\"\nrm -f \"$ipk\" \"$out\"\necho \"INSTALADO $app\""
OYG_SHELL = "set -eu\nforce='__FORCE__'\nif [ \"$force\" = auto ]; then\n    rel=$(sed -n 's/.*\"webos_release\"[[:space:]]*:[[:space:]]*\"\\([^\"]*\\)\".*/\\1/p' /var/run/nyx/os_info.json 2>/dev/null | head -n 1)\n    [ -n \"$rel\" ] || rel=$(sed -n 's/.* release \\([0-9][0-9.]*\\).*/\\1/p' /etc/starfish-release 2>/dev/null | head -n 1)\n    echo \"webOS detectado: $rel\"\n    case \"${rel%%.*}\" in\n        5|6|7|8|9) export OYG_FORCE_UNSUPPORTED=1; echo \"Own Your Glass: modo experimental original automatico.\" ;;\n    esac\nelse\n    export OYG_FORCE_UNSUPPORTED=\"$force\"\nfi\ncurl -fsSL https://raw.githubusercontent.com/JulioFerrero/own-your-glass/main/scripts/install-app.sh -o /tmp/oyg-install-app.sh\nsh /tmp/oyg-install-app.sh\ncurl -fsSL https://github.com/JulioFerrero/own-your-glass/archive/refs/heads/main.tar.gz -o /tmp/oyg-toolkit.tar.gz\ntar xzf /tmp/oyg-toolkit.tar.gz -C /tmp\nsh /tmp/own-your-glass-main/install.sh\nOYG_NETWORK_BLOCK=1 OYG_NETWORK_STRICT=1 /var/lib/own-your-glass/oyg harden\n/var/lib/own-your-glass/oyg verify\nrm -f /tmp/oyg-install-app.sh /tmp/oyg-toolkit.tar.gz"


def seleccionar_tv():
    destino = ("239.255.255.250", 1900)
    mensaje = (
        'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\n'
        'MAN: "ssdp:discover"\r\nMX: 2\r\n'
        'ST: urn:lge-com:service:webos-second-screen:1\r\n\r\n'
    )
    encontrados = set()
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
        print("No se pudo usar SSDP; introduce la IP manualmente.")
    lista = sorted(encontrados)
    if lista:
        for i, direccion in enumerate(lista, 1):
            print(f"{i}. {direccion}")
        opcion = input("Numero del televisor (Enter para IP manual): ")
        if opcion.isdigit() and 1 <= int(opcion) <= len(lista):
            return lista[int(opcion) - 1]
    return input("IP del televisor LG: ").strip()


def descargar(url, destino):
    with urllib.request.urlopen(url, timeout=90) as respuesta:
        with destino.open("wb") as archivo:
            shutil.copyfileobj(respuesta, archivo)


def ssh(ip, comando, silencioso=False, capturar=False):
    opciones = ["ssh", "-o", "ConnectTimeout=5", "-o", "NumberOfPasswordPrompts=1"]
    if silencioso:
        opciones += ["-o", "BatchMode=yes"]
    return subprocess.run(
        opciones + [f"root@{ip}", comando],
        stdout=subprocess.PIPE if capturar else None,
        text=True,
    )


def ejecutar_tv(ip, comando):
    b64 = base64.b64encode(comando.encode("utf-8")).decode("ascii")
    resultado = ssh(ip, f"printf %s {b64} | base64 -d | sh")
    if resultado.returncode:
        raise RuntimeError(f"Operacion remota fallida (SSH: {resultado.returncode}).")


def tiene_root(ip, silencioso=False):
    resultado = ssh(
        ip, f"id -u; test -f {HBC} && echo HBC_OK",
        silencioso=silencioso, capturar=True,
    )
    lineas = resultado.stdout.splitlines()
    return resultado.returncode == 0 and "0" in lineas and "HBC_OK" in lineas


def manifestbro(ip):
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
        print(f"ManifestBro termino con codigo {resultado.returncode}.")


def slopbro(ip):
    archivo = CACHE / "slopbro_packed.py"
    descargar("https://github.com/throwaway96/slopbro/releases/download/v0.1.0/slopbro_packed.py", archivo)
    resultado = subprocess.run([sys.executable, str(archivo), ip], cwd=CACHE)
    if resultado.returncode:
        print(f"SlopBro termino con codigo {resultado.returncode}.")


def verificar_root(ip):
    print("En Homebrew Channel, abre Settings, activa SSH y Block system updates; reinicia desde Homebrew.")
    input("Presiona Enter cuando el televisor haya reiniciado: ")
    return tiene_root(ip)


def instalar_ipk(ip, app):
    url = f"https://api.github.com/repos/{app['repo']}/releases/latest"
    with urllib.request.urlopen(url, timeout=90) as respuesta:
        release = json.load(respuesta)
    assets = [
        a for a in release["assets"]
        if a["name"].startswith(app["id"] + "_") and a["name"].endswith(".ipk")
    ]
    if len(assets) != 1:
        raise RuntimeError(f"No se encontro un unico IPK de {app['nombre']}.")
    asset = assets[0]["browser_download_url"]
    if not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/releases/download/[\w.-]+/[\w.-]+\.ipk", asset, re.ASCII):
        raise RuntimeError("URL IPK inesperada.")
    print(f"Instalando {app['nombre']} {release['tag_name']}", flush=True)
    ejecutar_tv(ip, IPK_SHELL.replace("__ID__", app["id"]).replace("__URL__", asset))


def instalar_oyg(ip, experimental):
    ejecutar_tv(ip, OYG_SHELL.replace("__FORCE__", "1" if experimental else "auto"))


def fase1(ip):
    if tiene_root(ip, silencioso=True):
        print("Root y Homebrew existentes.")
    elif input("Si ya tienes Homebrew y SSH activos, escribe S; si no, Enter: ").upper() == "S":
        if not tiene_root(ip):
            raise RuntimeError("No se pudo verificar root y Homebrew existentes.")
    else:
        manifestbro(ip)
        if input("Homebrew Channel aparecio en el TV? (S/N): ").upper() != "S":
            print("ManifestBro no confirmado. Ejecutando alternativa SlopBro, sin Developer Mode.")
            slopbro(ip)
    if not verificar_root(ip):
        raise RuntimeError("Root y Homebrew no verificados tras reinicio. Completa fase 1.")
    print("FASE 1 VERIFICADA: root y Homebrew Channel accesibles por SSH despues del reinicio.")


def fase2(ip, experimental):
    if not tiene_root(ip):
        raise RuntimeError("Falta root SSH o Homebrew Channel. Completa fase 1.")
    ejecutar_tv(ip, "touch /var/luna/preferences/webosbrew_block_updates && test -f /var/luna/preferences/webosbrew_block_updates")
    apps = json.loads(CATALOGO.read_text(encoding="utf-8"))["apps"]
    for app in apps:
        instalar_ipk(ip, app)
    instalar_oyg(ip, experimental)
    ejecutar_tv(ip, """luna-send -n 1 luna://com.webos.applicationManager/launch '{"id":"org.webosbrew.homechooser"}' </dev/null""")
    print("Selecciona Luma en Home Chooser y confirma con el control remoto.")
    input("Presiona Enter despues de seleccionar Luma y reiniciar desde Homebrew: ")
    if not tiene_root(ip):
        raise RuntimeError("No se pudo verificar persistencia SSH despues del reinicio.")
    ejecutar_tv(ip, "set -e; test -f /var/luna/preferences/webosbrew_block_updates; /var/lib/own-your-glass/oyg verify")
    for app in apps:
        ejecutar_tv(ip, f"test -f /media/developer/apps/usr/palm/applications/{app['id']}/appinfo.json")
    print("FASE 2: paquetes, OTA y OYG verificados tras reinicio. Comprueba el boton Home y reproduccion en pantalla.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fase", choices=("1", "2"), help="1: Root y Homebrew; 2: aplicaciones y optimizacion")
    parser.add_argument("--ip", help="IPv4 del televisor LG (omite para descubrir por SSDP)")
    parser.add_argument("--oyg-experimental", action="store_true", help="Forzar modo experimental de Own Your Glass")
    args = parser.parse_args()
    if not shutil.which("ssh"):
        raise RuntimeError("Instala el cliente OpenSSH del sistema.")
    CACHE.mkdir(parents=True, exist_ok=True)
    fase = args.fase
    if not fase:
        print("1. Root persistente + Homebrew Channel")
        print("2. OTA + Luma + Home Chooser + YouTube Cobalt + Xuper + Own Your Glass")
        fase = input("Fase: ").strip()
    if fase not in ("1", "2"):
        raise RuntimeError("Fase invalida.")
    ip = str(ipaddress.IPv4Address(args.ip or seleccionar_tv()))
    if fase == "1":
        fase1(ip)
    else:
        fase2(ip, args.oyg_experimental)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nCancelado.")
        sys.exit(130)
    except (OSError, RuntimeError, ValueError, EOFError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
