# ProcTact

[English](README.md) · **v0.7.0-alpha** · Windows 10/11 x64 objetivo · MIT

Asistente de rendimiento local y de código abierto: mide presión de recursos, selecciona un juego o aplicación y aplica únicamente las reglas de fondo que autorices.

## Descargar para Windows x64

[**Descargar v0.7.0-alpha (ZIP portable)**](https://github.com/ElGhostWolf/proctact/releases/download/v0.7.0-alpha/ProcTact-v0.7.0-alpha-windows-x64.zip) · [Notas de la versión y SHA-256](https://github.com/ElGhostWolf/proctact/releases/tag/v0.7.0-alpha)

Extrae todo el ZIP, abre `ProcTact/ProcTact.exe` y conserva `_internal` junto al EXE. No requiere instalar Python, instalador, CMD ni administrador. Es una versión **alpha sin firma digital**: no desactives las protecciones de Windows.

## Novedades de v0.7

- Categorías ampliadas (comunicación, periféricos/RGB, launchers secundarios, nube/música/correo) con opt-in y reglas por ruta exacta: intacta, prioridad CPU o cierre limpio. Las nuevas categorías quedan intactas por defecto.
- Confirmación separada antes de WM_CLOSE, timeout configurable sin terminación forzada, reapertura voluntaria de salidas observadas. No recupera documentos ni sesiones.
- Protección de servicios, tokens elevados, cuentas/sesiones distintas, árbol del objetivo y launcher activo. Si no es posible comprobar seguridad, no actúa.
- RAM disponible, porcentaje de uso, consumidores de CPU/RSS, tres presets Smart y umbrales personalizados.
- Dashboard compacto, acciones por app, biblioteca más limpia, tarjetas A/B, tamaño mínimo calculado; al reducir ventana, la tabla se encoge con scroll y los botones inferiores permanecen visibles.
- El journal de prioridades original y su formato de restauración se conservan.

## Validación

67 pruebas automatizadas aprobadas en Windows 11 x64. Con ventanas desechables en Windows 11 se confirmó Normal → Por debajo de normal → Normal, recuperación al salir del objetivo o cerrar ProcTact, WM_CLOSE sin terminación forzada, timeout dejando viva una app que rechazó el cierre y reapertura mediante un PID nuevo. También se verificó el uso desde la interfaz portable.

El EXE final superó la prueba de redimensionamiento en ventana normal a escalado Tk equivalente a 100% y 125% (96/120 DPI, sin modificar la configuración global de pantalla). Mínimos medidos en el equipo de prueba: 940×814 y 974×872 píxeles de área cliente; el programa calcula el mínimo según las dimensiones reales de los widgets. [Informes de validación](validation/).

Son pruebas funcionales y de seguridad, **no una mejora de FPS o RAM medida**. Windows 10 y más combinaciones de juegos y launchers siguen pendientes. Utiliza capturas PresentMon comparables antes de atribuir mejoras.

## Desarrollo

En una carpeta nueva de Windows con Python 3.11+ ejecuta `setup.bat` y `launch.bat`. Para generar el portable, `build-portable.bat`. Pruebas: `python -m unittest discover -s tests -v` en la venv. Prueba de layout: `python portable_entry.py --layout-check validation/layout-local.json`.

Los perfiles y journals permanecen locales. No ejecutes dos versiones simultáneamente ni borres un journal pendiente. Guarda tu trabajo y revisa cada cierre antes de confirmarlo. [Arquitectura y límites](CAMBIOS_v0.7.md) · [Seguridad](SECURITY.md) · [Licencia](LICENSE). La [v0.6.0-alpha](https://github.com/ElGhostWolf/proctact/releases/tag/v0.6.0-alpha) sigue disponible.
