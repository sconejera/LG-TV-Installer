# LG-TV-Installer

Instalador para Windows y televisores LG webOS desbloqueo y apps de streaming. PC y TV en la misma red. No requiere Developer Mode.

## Ejecucion

Doble clic en INSTALAR.bat o desde CMD:

    INSTALAR.bat -Fase 1
    INSTALAR.bat -Fase 2

Puedes especificar IP con -IP. No hay IP fija. Si SSDP no detecta el TV, introduce la IP manualmente.

### Fase 1 — Root y Homebrew Channel

ManifestBro original instala Homebrew Channel durante el procedimiento de root. Acepta el emparejamiento en el TV. Si Homebrew no aparece, el instalador ofrece el procedimiento alternativo SlopBro. Ninguno necesita Developer Mode. No se invoca FlipperBro. En Homebrew, activa SSH y Block system updates y reinicia; el instalador verifica uid 0 y el paquete Homebrew por SSH. Si ya existe root, no lo repite. El lanzador oficial de ManifestBro usa Python instalado o su Python portatil.

### Fase 2 — Aplicaciones y optimizacion

Con root SSH y Homebrew comprobados: marca OTA, instala IPK publicados por los proyectos de Luma, Home Chooser, YouTube Cobalt AdFree y Xuper, instala Own Your Glass original y aplica su perfil CLI (SAFE por defecto, STRICT de red y debloat por defecto). Se hace OYG al final para evitar que sus cambios de red interfieran con las descargas. Home Chooser se abre para seleccionar Luma con el control remoto. Tras reiniciar se comprueba SSH, archivos de las aplicaciones, bandera OTA y verificacion OYG. La reproduccion y el boton Home se comprueban visualmente.

Own Your Glass declara soporte para webOS 3, 4 y 10+. En webOS 5–9 (incluido el TV de referencia webOS 6.6), su modo experimental original se activa explicitamente:

    INSTALAR.bat -Fase 2 -OygExperimental

## Proyectos originales

- https://github.com/slatinsky/manifestbro
- https://github.com/throwaway96/slopbro
- https://github.com/webosbrew/webos-homebrew-channel
- https://github.com/ecklf/lg-luma
- https://github.com/webosbrew/home-chooser
- https://github.com/RF1705/youtube-webos-cobalt-adfree
- https://github.com/cristianco7/XUPER-HYDRA-PORT-WEBOS
- https://github.com/JulioFerrero/own-your-glass

## Estado

Primera implementacion. Root depende del firmware. ManifestBro declara webOS 5.3–11.2 con excepciones; SlopBro declara webOS 4–11, con firmware 10/11 posterior a octubre de 2026 corregido. No se garantiza compatibilidad universal. Las operaciones requieren los pasos fisicos indicados. No se ha ejecutado el instalador en Windows ni en un televisor desde este entorno.
