# LG-TV-Installer

Instalador para Windows, Linux y Android para televisores LG webOS root y apps streaming. Dos fases independientes, sin Developer Mode. PC o teléfono y TV deben estar encendidos y conectados a la misma red local.

## Qué instala

| Fase | Componentes |
| --- | --- |
| 1 — Root y Homebrew | ManifestBro (root + Homebrew Channel en el mismo procedimiento), SlopBro como alternativa, SSH persistente y bloqueo de actualizaciones OTA |
| 2 — Aplicaciones y optimización | Luma, Home Chooser, YouTube Cobalt AdFree, Xuper y Own Your Glass (SAFE + STRICT + Debloat) |

Si ya tienes root, Homebrew Channel y SSH activos, puedes ir directamente a la fase 2.

## Windows 10/11

1. En esta página de GitHub pulsa **Code → Download ZIP**, extrae el archivo y abre la carpeta extraída. Alternativamente, si tienes Git, abre CMD y ejecuta:

   ```cmd
   git clone https://github.com/sconejera/LG-TV-Installer.git
   cd LG-TV-Installer
   ```

2. Comprueba que el cliente OpenSSH de Windows esté disponible:

   ```cmd
   ssh -V
   ```

   Si no está instalado, abre PowerShell como administrador y ejecuta:

   ```powershell
   Add-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0
   ```

3. Haz doble clic en **INSTALAR.bat**. O inicia el menú desde CMD:

   ```cmd
   INSTALAR.bat
   ```

4. Elige fase 1 o 2. También puedes iniciar una fase directamente:

   ```cmd
   INSTALAR.bat -Fase 1
   INSTALAR.bat -Fase 2
   ```

   Si no aparece el televisor, introduce su IP manualmente. Ejemplo (reemplaza la IP por la de tu TV):

   ```cmd
   INSTALAR.bat -Fase 2 -IP 192.168.1.50
   ```

El lanzador original de ManifestBro usa Python 3.8+ si está disponible o descarga su Python portátil automáticamente. Acepta la solicitud de firewall de Windows cuando la presente el lanzador.

## Linux

En Debian, Ubuntu o derivados, abre una terminal e instala los requisitos:

```bash
sudo apt update
sudo apt install -y python3 git openssh-client
```

En Fedora:

```bash
sudo dnf install -y python3 git openssh-clients
```

En Arch Linux:

```bash
sudo pacman -S --needed python git openssh
```

Descarga y ejecuta:

```bash
git clone https://github.com/sconejera/LG-TV-Installer.git
cd LG-TV-Installer
python3 instalador.py
```

O inicia una fase directamente:

```bash
python3 instalador.py --fase 1
python3 instalador.py --fase 2
```

Si necesitas indicar la IP:

```bash
python3 instalador.py --fase 2 --ip 192.168.1.50
```

ManifestBro utiliza el puerto TCP 50000 del equipo que ejecuta la fase 1. Si hay firewall, debe permitir la conexión entrante desde el TV. Por ejemplo, con UFW activo, reemplazando la IP por la del TV:

```bash
sudo ufw allow from 192.168.1.50 to any port 50000 proto tcp
```

## Android — APK independiente

La aplicación Android incorpora el motor Python original, cliente SSH y selección gráfica de las dos fases. No requiere Termux ni root en el teléfono. Compatible con Android 7.0+ (ARM de 32/64 bits y x86_64).

La APK se publica automáticamente en [Releases](https://github.com/sconejera/LG-TV-Installer/releases) cuando la compilación y la verificación de firma terminan correctamente. Descarga `LG-TV-Installer.apk` desde **Assets** del release. También se conserva el artefacto **LG-TV-Installer-APK** en [GitHub Actions](https://github.com/sconejera/LG-TV-Installer/actions/workflows/android-apk.yml). Cada versión se publica una sola vez.

1. Conecta Android y el LG a la misma Wi-Fi.
2. Abre LG TV Installer. Introduce la IP del TV o deja el campo vacío para detección automática.
3. Pulsa fase 1 para Root + Homebrew, o fase 2 si el televisor ya tiene Homebrew y SSH.
4. Sigue los mensajes y los pasos con el control remoto que aparecen en pantalla.

Para compilar localmente con Java 17, Gradle 8.9, Python 3.11 y Android SDK 35:

```bash
gradle -p android :app:assembleDebug
```

Salida: `android/app/build/outputs/apk/debug/app-debug.apk`.

La APK se firma con la clave debug de Android durante el build. Pendiente de pruebas en un dispositivo real.

## Android (alternativa Termux)

No necesitas root en Android. Instala **Termux** desde [F-Droid](https://f-droid.org/packages/com.termux/). Conecta el dispositivo al mismo Wi-Fi que el TV, abre Termux y ejecuta:

```bash
pkg update
pkg install -y python git openssh
git clone https://github.com/sconejera/LG-TV-Installer.git
cd LG-TV-Installer
python3 instalador.py
```

Fases independientes:

```bash
python3 instalador.py --fase 1
python3 instalador.py --fase 2
```

Si Android no descubre el TV por SSDP, usa su IP (visible en los ajustes de red del televisor):

```bash
python3 instalador.py --fase 1 --ip 192.168.1.50
python3 instalador.py --fase 2 --ip 192.168.1.50
```

Mantén Termux abierto durante la ejecución. No hace falta Developer Mode en el TV.

## Fase 1: root y Homebrew Channel

1. Ejecuta la fase 1 desde el sistema que prefieras.
2. Selecciona el televisor detectado o escribe su IP.
3. ManifestBro obtiene root e instala Homebrew Channel simultáneamente. Acepta el emparejamiento que aparece en pantalla. Si Homebrew no aparece, responde N para utilizar SlopBro como método alternativo.
4. Abre Homebrew Channel en el televisor. En Settings activa SSH y Block system updates.
5. Reinicia desde Homebrew Channel.
6. Cuando termine el reinicio, pulsa Enter en el instalador. Si SSH solicita credenciales, utiliza las configuradas en el TV.
7. El instalador comprueba que SSH ejecuta como root (UID 0) y que Homebrew Channel sigue instalado.

No se instala Homebrew por separado. Si ya lo tienes instalado y SSH activo, no es necesario repetir el root.

## Fase 2: aplicaciones y optimización

1. Ejecuta la fase 2. El instalador comprueba root, SSH y Homebrew.
2. Habilita la marca de bloqueo OTA e instala los IPK originales de Luma, Home Chooser, YouTube Cobalt AdFree y Xuper.
3. Instala Own Your Glass y aplica su perfil CLI: SAFE por defecto, STRICT de red y Debloat por defecto.
4. Cuando se abra Home Chooser, selecciona **Luma** y confirma con el control remoto.
5. Reinicia desde Homebrew y pulsa Enter al terminar. Se comprueban SSH, paquetes, marca OTA y Own Your Glass.
6. Comprueba el botón Home y abre las aplicaciones en pantalla.

Own Your Glass detecta automáticamente webOS 5–9 mediante la versión del sistema y activa el modo experimental original. En webOS 6.6 no necesitas indicar un parámetro adicional cuando la versión se detecta correctamente. El proyecto original declara soporte oficial para webOS 3, 4 y 10+. Si la detección de versión no funciona, puedes forzar ese modo:

```cmd
INSTALAR.bat -Fase 2 -OygExperimental
```

```bash
python3 instalador.py --fase 2 --oyg-experimental
```

## Actualizar el instalador

Si descargaste con Git, desde la carpeta LG-TV-Installer ejecuta en cualquiera de los tres sistemas:

```
git pull
```

Si descargaste el ZIP, vuelve a descargarlo desde GitHub.

## Compatibilidad y estado

- ManifestBro declara compatibilidad con webOS 5.3–11.2, con excepciones según firmware.
- SlopBro declara webOS 4–11, pero determinados firmware 10/11 publicados desde octubre de 2026 corrigieron su vulnerabilidad.
- No se utiliza FlipperBro porque requiere Developer Mode.
- El LG 50UP7500PSF con webOS 6.6 es el equipo de referencia del proyecto. La instalación manual previa no equivale a una prueba integral de estos scripts.
- Pendientes pruebas de ejecución completas en Windows, Linux y Android y en el televisor. No se garantiza root universal.

## Proyectos originales

- [ManifestBro](https://github.com/slatinsky/manifestbro)
- [SlopBro](https://github.com/throwaway96/slopbro)
- [Homebrew Channel](https://github.com/webosbrew/webos-homebrew-channel)
- [Luma](https://github.com/ecklf/lg-luma)
- [Home Chooser](https://github.com/webosbrew/home-chooser)
- [YouTube Cobalt AdFree](https://github.com/RF1705/youtube-webos-cobalt-adfree)
- [Xuper](https://github.com/cristianco7/XUPER-HYDRA-PORT-WEBOS)
- [Own Your Glass](https://github.com/JulioFerrero/own-your-glass)
