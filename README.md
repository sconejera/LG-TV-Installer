# LG-TV-Installer

[![Build](https://github.com/sconejera/LG-TV-Installer/actions/workflows/android-apk.yml/badge.svg)](https://github.com/sconejera/LG-TV-Installer/actions/workflows/android-apk.yml)
[![GitHub stars](https://img.shields.io/github/stars/sconejera/LG-TV-Installer)](https://github.com/sconejera/LG-TV-Installer/stargazers)
[![Latest release](https://img.shields.io/github/v/release/sconejera/LG-TV-Installer)](https://github.com/sconejera/LG-TV-Installer/releases/latest)
[![License: GPL-3.0](https://img.shields.io/github/license/sconejera/LG-TV-Installer)](LICENSE)

```
 ╔═══════════════════════════════╗
 ║       S C O N E L @ B S       ║
 ║     · LG TV Installer ·       ║
 ╚═══════════════════════════════╝
```

## Español

> **AVISO:** Este software modifica el sistema operativo del televisor. El uso es bajo tu propia responsabilidad. Los autores no se hacen responsables de daños al dispositivo.

Instalador automático para televisores LG webOS en **Windows**, **Linux** y **Android**. Root automático con cascada de 2 métodos (ManifestBro, SlopBro). 8 apps de streaming y optimización. Sin Developer Mode. PC o teléfono y TV deben estar encendidos y conectados a la misma red local. Contraseña SSH por defecto: **alpine**.

### Qué instala

| Fase | Componentes |
| --- | --- |
| 1 — Root y Homebrew | Cascada automática: ManifestBro → SlopBro. SSH persistente y bloqueo de actualizaciones OTA |
| 2 — Aplicaciones y optimización | 8 apps seleccionables + Own Your Glass opcional (SAFE + STRICT + Debloat) |

Si ya tienes root, Homebrew Channel y SSH activos, puedes ir directamente a la fase 2.

### Aplicaciones incluidas

| App | Descripción |
| --- | --- |
| Luma | Launcher alternativo personalizable |
| Hearth | Launcher alternativo personalizable |
| Home Chooser | Elige qué launcher se abre con el botón Home |
| YouTube Cobalt AdFree | YouTube sin anuncios con motor Cobalt |
| Xuper | Reproductor multimedia con soporte amplio de formatos |
| StremCompat | Stremio para webOS: películas y series por streaming |
| Chromium | Navegador web Chromium |
| YTNative | YouTube nativo de alto rendimiento |

### Windows 10/11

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

5. El instalador intenta primero las claves SSH disponibles y la contraseña predeterminada. Si no funcionan, solicita la contraseña del televisor.

El lanzador original de ManifestBro usa Python 3.8+ si está disponible o descarga su Python portátil automáticamente. Acepta la solicitud de firewall de Windows cuando la presente el lanzador.

### Linux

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

### Android — APK independiente (v1.3.1)

La aplicación Android v1.3.1 incorpora el motor Python original, cliente SSH, nueva interfaz gráfica y selector de idioma. No requiere Termux ni root en el teléfono. Compatible con Android 7.0+ (ARM de 32/64 bits y x86_64).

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

### Android (alternativa Termux)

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

### Fase 1: root y Homebrew Channel

> [!IMPORTANT]
> **Homebrew Channel instalado = root inicial obtenido mediante el paso 1.** Si Homebrew Channel aparece tras instalarlo con LG-TV-Installer, el proceso ha obtenido acceso root inicial. Para mantener el root de forma persistente, abre Homebrew Channel en el televisor, entra en **Settings (Ajustes)** y activa **SSH Server** y **Block system updates**. Comprueba que **Root status** indique `ok`. Reinicia desde Homebrew Channel cuando el instalador lo indique y espera a que verifique el root y la conexión SSH después del reinicio. Deja SSH activado antes de iniciar la fase 2.

La fase 1 utiliza una cascada automática de dos métodos. Acepta el emparejamiento cuando aparezca, activa SSH y reinicia el TV cuando el instalador lo indique.

1. Ejecuta la fase 1 desde el sistema que prefieras.
2. Selecciona el televisor detectado o escribe su IP.
3. ManifestBro obtiene root e instala Homebrew Channel simultáneamente. Acepta el emparejamiento que aparece en pantalla. Si ManifestBro falla, el instalador intenta SlopBro automáticamente.
4. Abre Homebrew Channel en el televisor. En Settings activa SSH Server y Block system updates. Comprueba que Root status indique `ok`.
5. Reinicia desde Homebrew Channel. El instalador detecta el reinicio y reconecta SSH automáticamente.
6. El instalador verifica un nuevo arranque, UID 0, Homebrew Channel, la marca OTA y la redirección de servidores de actualización.

No se instala Homebrew por separado. Si ya lo tienes instalado y SSH activo, no es necesario repetir el root.

### Fase 2: aplicaciones y optimización

La fase 2 muestra las ocho aplicaciones con una explicación y permite elegir cuáles instalar. Own Your Glass (reduce publicidad, rastreo y procesos innecesarios del sistema) es una opción de optimización independiente. Todo está marcado inicialmente; desmarca lo que no quieras y pulsa Instalar (Enter en consola).

1. Ejecuta la fase 2 y selecciona las aplicaciones y la optimización. El instalador comprueba root, SSH y Homebrew.
2. Habilita la marca de bloqueo OTA e instala los IPK originales de las aplicaciones seleccionadas entre: Luma, Hearth, Home Chooser, YouTube Cobalt AdFree, Xuper, StremCompat, Chromium y YTNative.
3. Si seleccionaste Own Your Glass, lo instala y aplica su perfil CLI: SAFE por defecto, STRICT de red y Debloat por defecto.
4. Si seleccionaste Luma y Home Chooser, se abre Home Chooser: selecciona **Luma** con el control remoto.
5. Reinicia desde Homebrew. El instalador detecta el reinicio automáticamente y verifica SSH, bloqueo OTA y los paquetes seleccionados, además de Own Your Glass y Luma si corresponde.
6. Comprueba el botón Home y abre las aplicaciones en pantalla.

### Own Your Glass

Own Your Glass detecta automáticamente webOS 5-9 mediante la versión del sistema y activa el modo experimental original. En webOS 6.6 no necesitas indicar un parámetro adicional cuando la versión se detecta correctamente. El proyecto original declara soporte oficial para webOS 3, 4 y 10+. Si la detección de versión no funciona, puedes forzar ese modo:

```cmd
INSTALAR.bat -Fase 2 -OygExperimental
```

```bash
python3 instalador.py --fase 2 --oyg-experimental
```

### Actualizar el instalador

Si descargaste con Git, desde la carpeta LG-TV-Installer ejecuta en cualquiera de los tres sistemas:

```
git pull
```

Si descargaste el ZIP, vuelve a descargarlo desde GitHub.

### Compatibilidad y estado

- **ManifestBro:** webOS 5.3-11.2, con excepciones según firmware.
- **SlopBro:** webOS 4-11, pero determinados firmware 10/11 publicados desde octubre de 2026 corrigieron su vulnerabilidad.
- No se utiliza FlipperBro porque requiere Developer Mode.
- Más de 50 TVs rooteados en la comunidad.
- Equipo de referencia: LG 50UP7500PSF con webOS 6.6.
- Pendientes pruebas de ejecución completas en Windows, Linux y Android y en el televisor. No se garantiza root universal.

### Proyectos originales

- [ManifestBro](https://github.com/slatinsky/manifestbro)
- [SlopBro](https://github.com/throwaway96/slopbro)

- [Homebrew Channel](https://github.com/webosbrew/webos-homebrew-channel)
- [Luma](https://github.com/ecklf/lg-luma)
- [Hearth](https://github.com/rudra-avatar/Hearth)
- [Home Chooser](https://github.com/webosbrew/home-chooser)
- [YouTube Cobalt AdFree](https://github.com/RF1705/youtube-webos-cobalt-adfree)
- [Xuper](https://github.com/cristianco7/XUPER-HYDRA-PORT-WEBOS)
- [StremCompat](https://github.com/StremCompat/webos)
- [WebOS-Chromium](https://github.com/sarahahzub/WebOS-Chromium)
- [YTNative](https://github.com/danzig666/ytnative)
- [Own Your Glass](https://github.com/JulioFerrero/own-your-glass)

---

## English

> **NOTICE:** This software modifies the TV's operating system. Use at your own risk. The authors are not responsible for any damage to the device.

Automatic installer for LG webOS TVs on **Windows**, **Linux** and **Android**. Automatic root with 2-method cascade (ManifestBro, SlopBro). 8 streaming and optimization apps. No Developer Mode required. PC or phone and TV must be powered on and connected to the same local network. Default SSH password: **alpine**.

### What it installs

| Phase | Components |
| --- | --- |
| 1 — Root and Homebrew | Automatic cascade: ManifestBro → SlopBro. Persistent SSH and OTA update blocking |
| 2 — Apps and optimization | 8 selectable apps + optional Own Your Glass (SAFE + STRICT + Debloat) |

If you already have root, Homebrew Channel and SSH active, you can skip to phase 2.

### Included apps

| App | Description |
| --- | --- |
| Luma | Customizable alternative launcher |
| Hearth | Customizable alternative launcher |
| Home Chooser | Choose which launcher opens with the Home button |
| YouTube Cobalt AdFree | Ad-free YouTube powered by Cobalt engine |
| Xuper | Media player with wide format support |
| StremCompat | Stremio for webOS: movies and series via streaming |
| Chromium | Chromium web browser |
| YTNative | High-performance native YouTube |

### Windows 10/11

1. On this GitHub page click **Code → Download ZIP**, extract and open the folder. Alternatively, if you have Git, open CMD and run:

   ```cmd
   git clone https://github.com/sconejera/LG-TV-Installer.git
   cd LG-TV-Installer
   ```

2. Check that the Windows OpenSSH client is available:

   ```cmd
   ssh -V
   ```

   If not installed, open PowerShell as administrator and run:

   ```powershell
   Add-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0
   ```

3. Double-click **INSTALAR.bat**. Or start the menu from CMD:

   ```cmd
   INSTALAR.bat
   ```

4. Choose phase 1 or 2. You can also start a phase directly:

   ```cmd
   INSTALAR.bat -Fase 1
   INSTALAR.bat -Fase 2
   ```

   If the TV is not detected, enter its IP manually. Example (replace with your TV's IP):

   ```cmd
   INSTALAR.bat -Fase 2 -IP 192.168.1.50
   ```

5. The installer tries available SSH keys and the default password first. If they fail, it asks for the TV password.

The original ManifestBro launcher uses Python 3.8+ if available or downloads its portable Python automatically. Accept the Windows firewall prompt when the launcher presents it.

### Linux

On Debian, Ubuntu or derivatives, open a terminal and install the requirements:

```bash
sudo apt update
sudo apt install -y python3 git openssh-client
```

On Fedora:

```bash
sudo dnf install -y python3 git openssh-clients
```

On Arch Linux:

```bash
sudo pacman -S --needed python git openssh
```

Download and run:

```bash
git clone https://github.com/sconejera/LG-TV-Installer.git
cd LG-TV-Installer
python3 instalador.py
```

Or start a phase directly:

```bash
python3 instalador.py --fase 1
python3 instalador.py --fase 2
```

If you need to specify the IP:

```bash
python3 instalador.py --fase 2 --ip 192.168.1.50
```

ManifestBro uses TCP port 50000 on the machine running phase 1. If a firewall is active, it must allow the incoming connection from the TV. For example, with UFW active, replacing the IP with the TV's IP:

```bash
sudo ufw allow from 192.168.1.50 to any port 50000 proto tcp
```

### Android — Standalone APK (v1.3.1)

The Android v1.3.1 app includes the original Python engine, SSH client, new UI and language selector. No Termux or phone root required. Compatible with Android 7.0+ (32/64-bit ARM and x86_64).

The APK is published automatically to [Releases](https://github.com/sconejera/LG-TV-Installer/releases) when the build and signature verification complete successfully. Download `LG-TV-Installer.apk` from the release **Assets**. The **LG-TV-Installer-APK** artifact is also available in [GitHub Actions](https://github.com/sconejera/LG-TV-Installer/actions/workflows/android-apk.yml). Each version is published once.

1. Connect Android and the LG to the same Wi-Fi.
2. Open LG TV Installer. Enter the TV IP or leave blank for auto-detection.
3. Tap phase 1 for Root + Homebrew, or phase 2 if the TV already has Homebrew and SSH.
4. Follow the on-screen messages and remote control prompts.

To build locally with Java 17, Gradle 8.9, Python 3.11 and Android SDK 35:

```bash
gradle -p android :app:assembleDebug
```

Output: `android/app/build/outputs/apk/debug/app-debug.apk`.

The APK is signed with the Android debug key during build. Pending real device testing.

### Android (Termux alternative)

No phone root needed. Install **Termux** from [F-Droid](https://f-droid.org/packages/com.termux/). Connect the device to the same Wi-Fi as the TV, open Termux and run:

```bash
pkg update
pkg install -y python git openssh
git clone https://github.com/sconejera/LG-TV-Installer.git
cd LG-TV-Installer
python3 instalador.py
```

Independent phases:

```bash
python3 instalador.py --fase 1
python3 instalador.py --fase 2
```

If Android can't discover the TV via SSDP, use its IP (visible in the TV's network settings):

```bash
python3 instalador.py --fase 1 --ip 192.168.1.50
python3 instalador.py --fase 2 --ip 192.168.1.50
```

Keep Termux open during execution. No Developer Mode needed on the TV.

### Phase 1: root and Homebrew Channel

> [!IMPORTANT]
> **Homebrew Channel installed = initial root obtained through step 1.** If Homebrew Channel appears after installation with LG-TV-Installer, the process has obtained initial root access. To retain persistent root, open Homebrew Channel on your TV, go to **Settings**, and enable **SSH Server** and **Block system updates**. Check that **Root status** displays `ok`. Restart from Homebrew Channel when prompted and wait for the installer to verify root and SSH connectivity after reboot. Leave SSH enabled before starting phase 2.

Phase 1 uses an automatic two-method cascade. Accept TV pairing when prompted, enable SSH and restart when instructed.

1. Run phase 1 from your preferred system.
2. Select the detected TV or enter its IP.
3. ManifestBro obtains root and installs Homebrew Channel simultaneously. Accept the pairing prompt on screen. If ManifestBro fails, the installer tries SlopBro automatically.
4. Open Homebrew Channel on the TV. In Settings enable SSH Server and Block system updates. Check that Root status displays `ok`.
5. Restart from Homebrew Channel. The installer detects the restart and reconnects SSH automatically.
6. The installer verifies a new boot, UID 0, Homebrew Channel, the OTA flag and update-server redirection.

Homebrew is not installed separately. If you already have it installed and SSH active, you don't need to repeat the root process.

### Phase 2: apps and optimization

Phase 2 displays all eight apps with descriptions and lets you choose which to install. Own Your Glass (reduces system ads, tracking and unnecessary processes) is a separate optimization option. Everything is checked initially; uncheck what you don't want and press Install (Enter in the console).

1. Run phase 2 and select the apps and optimization. The installer checks root, SSH and Homebrew.
2. Enables the OTA block flag and installs the original IPKs for the selected apps from: Luma, Hearth, Home Chooser, YouTube Cobalt AdFree, Xuper, StremCompat, Chromium and YTNative.
3. If selected, installs Own Your Glass and applies its CLI profile: SAFE default, STRICT network and Debloat default.
4. If you selected both Luma and Home Chooser, Home Chooser opens: select **Luma** with the remote.
5. Restart from Homebrew. The installer detects the restart automatically and verifies SSH, OTA blocking and the selected packages, plus Own Your Glass and Luma where applicable.
6. Check the Home button and open the apps on screen.

### Own Your Glass

Own Your Glass auto-detects webOS 5-9 via the system version and activates the original experimental mode. On webOS 6.6 no additional parameter is needed when the version is detected correctly. The original project declares official support for webOS 3, 4 and 10+. If version detection doesn't work, you can force that mode:

```cmd
INSTALAR.bat -Fase 2 -OygExperimental
```

```bash
python3 instalador.py --fase 2 --oyg-experimental
```

### Updating the installer

If you cloned with Git, from the LG-TV-Installer folder run on any of the three systems:

```
git pull
```

If you downloaded the ZIP, download it again from GitHub.

### Compatibility and status

- **ManifestBro:** webOS 5.3-11.2, with exceptions depending on firmware.
- **SlopBro:** webOS 4-11, but certain firmware 10/11 released since October 2026 patched its vulnerability.
- FlipperBro is not used because it requires Developer Mode.
- Over 50 TVs rooted in the community.
- Reference device: LG 50UP7500PSF with webOS 6.6.
- Full execution tests pending on Windows, Linux, Android and on the TV. Universal root is not guaranteed.

### Original projects

- [ManifestBro](https://github.com/slatinsky/manifestbro)
- [SlopBro](https://github.com/throwaway96/slopbro)

- [Homebrew Channel](https://github.com/webosbrew/webos-homebrew-channel)
- [Luma](https://github.com/ecklf/lg-luma)
- [Hearth](https://github.com/rudra-avatar/Hearth)
- [Home Chooser](https://github.com/webosbrew/home-chooser)
- [YouTube Cobalt AdFree](https://github.com/RF1705/youtube-webos-cobalt-adfree)
- [Xuper](https://github.com/cristianco7/XUPER-HYDRA-PORT-WEBOS)
- [StremCompat](https://github.com/StremCompat/webos)
- [WebOS-Chromium](https://github.com/sarahahzub/WebOS-Chromium)
- [YTNative](https://github.com/danzig666/ytnative)
- [Own Your Glass](https://github.com/JulioFerrero/own-your-glass)
