"""Adaptacion del motor CLI para Android: UI, SSH y Python embebido."""
import builtins
import contextlib
import ipaddress
import json
import os
from pathlib import Path
import re
import runpy
import sys
from types import SimpleNamespace
import zipfile

import instalador as motor


class Log:
    encoding = "utf-8"

    def __init__(self, ui):
        self.ui = ui

    def write(self, text):
        self.ui.appendLog(re.sub(r"\x1b\[[0-9;]*m", "", text))
        return len(text)

    def flush(self):
        pass

    def reconfigure(self, **kwargs):
        pass

    def isatty(self):
        return False


def run_upstream(path, args, manifest=False):
    """Ejecuta el proyecto original dentro del interprete de la APK."""
    argv, cwd, oldpath = sys.argv[:], os.getcwd(), sys.path[:]
    stdout, stderr = sys.stdout, sys.stderr
    servers = []
    webserver = None
    start_server = None
    try:
        os.chdir(path.parent)
        sys.path.insert(0, str(path.parent))
        sys.argv = [str(path)] + args
        if manifest:
            from lib import webserver
            start_server = webserver.start_server

            def tracked(*a, **kw):
                server = start_server(*a, **kw)
                servers.append(server)
                return server

            webserver.start_server = tracked
        try:
            runpy.run_path(str(path), run_name="__main__")
        except SystemExit as e:
            if e.code not in (None, 0):
                print("Metodo termino:", e.code)
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()
        if webserver is not None:
            webserver.start_server = start_server
            from lib import logs
            if logs.log_file:
                logs.log_file.close()
                logs.log_file = None
        sys.stdout, sys.stderr = stdout, stderr
        sys.argv = argv
        sys.path[:] = oldpath
        os.chdir(cwd)


def manifestbro(ip):
    archivo = motor.CACHE / "manifestbro.zip"
    motor.descargar("https://github.com/slatinsky/manifestbro/archive/refs/heads/main.zip", archivo)
    with zipfile.ZipFile(archivo) as source:
        source.extractall(motor.CACHE)
    run_upstream(motor.CACHE / "manifestbro-main" / "launcher.py",
                 ["--tv-ip", ip, "--method", "manifestbro"], manifest=True)


def slopbro(ip):
    archivo = motor.CACHE / "slopbro_packed.py"
    motor.descargar("https://github.com/throwaway96/slopbro/releases/download/v0.1.0/slopbro_packed.py", archivo)
    run_upstream(archivo, [ip])


def run(ui, phase, address, lang="es", selected_json=None, optimize=True):
    stream = Log(ui)
    old_input = builtins.input
    old_ssh = motor.ssh
    old_limpiar_ssh = motor._limpiar_ssh
    old_manifest = motor.manifestbro
    old_slop = motor.slopbro
    old_lang = getattr(motor, "LANG", "es")

    def input_ui(message=""):
        answer = ui.prompt(message, False)
        if answer is None:
            raise KeyboardInterrupt
        return str(answer)

    def ssh_ui(ip, command, silencioso=False, capturar=False):
        response = json.loads(str(ui.ssh(ip, command, silencioso)))
        if response["stderr"] and not silencioso:
            print(response["stderr"], end="")
        if not capturar and response["stdout"]:
            print(response["stdout"], end="")
        return SimpleNamespace(returncode=response["returncode"], stdout=response["stdout"], stderr=response["stderr"])

    with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
        try:
            builtins.input = input_ui
            motor.ssh = ssh_ui
            # JSch cierra sus sesiones en Java: no existe OpenSSH en la APK.
            motor._limpiar_ssh = lambda ip: None
            motor.manifestbro = manifestbro
            motor.slopbro = slopbro
            motor.LANG = lang
            motor.CACHE = Path(os.environ["HOME"]) / "LG-TV-Installer"
            motor.CACHE.mkdir(parents=True, exist_ok=True)
            ip = str(ipaddress.IPv4Address(address.strip() or motor.seleccionar_tv()))
            print("Televisor:", ip)
            if phase == "1":
                motor.fase1(ip)
            elif phase == "2":
                motor.fase2(ip, False, json.loads(selected_json) if selected_json is not None else None, bool(optimize))
            else:
                raise ValueError("Fase invalida")
        except KeyboardInterrupt:
            print("\nCancelado.")
        except Exception as e:
            print("\nERROR:", e)
        finally:
            builtins.input = old_input
            motor.ssh = old_ssh
            motor._limpiar_ssh = old_limpiar_ssh
            motor.manifestbro = old_manifest
            motor.slopbro = old_slop
            motor.LANG = old_lang
