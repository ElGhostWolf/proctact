# ProcTact

[English](README.md) · **v0.6.0-alpha** · Windows 11 / x64 · MIT

ProcTact es un asistente de rendimiento local y de código abierto para Windows. Selecciona un juego para medir la competencia por CPU, ajustar temporalmente la prioridad de aplicaciones de fondo compatibles y registrar los cambios. No garantiza un aumento de FPS.

## Descargar y usar en Windows x64

[**Descargar ProcTact v0.6.0-alpha (ZIP portable)**](https://github.com/ElGhostWolf/proctact/releases/download/v0.6.0-alpha/ProcTact-windows-x64.zip) · [Notas de la versión y suma SHA-256](https://github.com/ElGhostWolf/proctact/releases/tag/v0.6.0-alpha)

1. Extrae todo el ZIP en una carpeta.
2. Abre `ProcTact\ProcTact.exe` y conserva la carpeta `_internal` junto al ejecutable.

No necesitas instalar Python, usar un instalador ni abrir CMD. Es un binario alpha sin firma digital; no desactives las protecciones del equipo.

## Uso

- **Optimizar:** elige un juego o programa en Aplicaciones y pulsa Activar. La biblioteca incluye aplicaciones de escritorio con rutas directas y procesos con ventanas visibles. Extrae iconos locales de archivos EXE por recursos Win32, con icono ProcTact de respaldo. No descarga logos ni ejecuta estos archivos. Si no aparece un portable, ábrelo y busca o añade su .exe.
- **Modo inteligente** (predeterminado): requiere dos muestras consecutivas de actividad para ajustar una app compatible. La agrupación por ejecutable exige al menos 2% de CPU normalizada en esa aplicación, y CPU total ≥60% o CPU del objetivo ≥1%. Los umbrales son reglas iniciales, no un diagnóstico perfecto de cuello de botella. Si no hay presión medible no ajusta nada; un ajuste ya aplicado se mantiene mientras el juego esté abierto para evitar fluctuaciones. **Modo directo** (Aplicaciones) es la alternativa para verificar los cambios sin esperar esos umbrales; sigue limitado a las familias compatibles y las mismas protecciones.
- **Perfiles auto:** elegir una app guarda el perfil. Cada perfil conserva sus exclusiones. Si Perfiles auto está activado, detectar otro juego guardado puede cambiar el objetivo, con restauración previa del perfil anterior. No se activa optimización sin tu confirmación. Si varios objetivos están abiertos, se conserva el actual. Es preferible usar el ejecutable real; un launcher abierto mantiene la sesión hasta que se cierre.
- **Automático:** solo apps compatibles de fondo de tu cuenta, con prioridad Normal, pasan a Por debajo de normal: Chrome, Edge, Firefox, Brave, Opera, Vivaldi, VS Code, Notepad++, Sublime Text, Paint.NET, Inkscape, GIMP y variantes previstas. No todos los procesos. Excluye servicios, antivirus, sistema, voz, audio, grabación, launchers, anticheat y otras apps no contempladas. Puedes excluir las apps compatibles por perfil. El contador verifica la prioridad real, no sólo llamadas de ajuste. Detener y restaurar siempre desarma; al cerrar el objetivo restaura. Si ProcTact se interrumpe, reabrirlo recupera el journal pendiente. No se vuelve a armar automáticamente al reabrir.
- **Bandeja:** botón Bandeja oculta la ventana solo después de crear el icono del área de notificaciones. Clic derecho: Abrir ProcTact, Detener y restaurar, Salir. El monitor sigue ejecutándose, con intervalo más lento y sin redibujar la UI mientras está oculta. El botón X realmente cierra y restaura (no oculta).
- **Informe:** al terminar una sesión activa, guarda un resumen local (duración, CPU media, RAM disponible, máximo de ajustes verificados, nombres y eventos). Si había mediciones previas del mismo juego sin activar, se incluyen como referencia; si no, se indican como ausentes. Es una descripción, no evidencia causal ni medición de FPS. Rendimiento → Último informe exporta el último resumen. Exportar sesión guarda muestras recientes. Comparar dos CSV PresentMon de la misma escena, duración, configuración y estado de energía para métricas FPS; repite varias veces. No hay captura FPS incorporada.

## Seguridad y privacidad

Solo modifica prioridad CPU de procesos autorizados de la misma cuenta y verifica la restauración. No cierra ni suspende procesos, instala drivers, desactiva Defender, cambia servicios, modifica pagefile/registro ni inyecta código. Prioridad CPU no libera RAM ni limita disco. Journal duradero antes del ajuste, identidad de proceso (PID/fecha/ruta/usuario), prioridad original verificada y no sobrescribe cambios externos. Si queda alguna restauración pendiente, pulsa Restaurar/reabre; no borres el journal. Una sola instancia controla ajustes. No requiere administrador ni arranca automáticamente.

Configuración, perfiles, journal y último informe están en `%LOCALAPPDATA%\ProcTact`; el archivo de recuperación contiene rutas locales y no se comparte. El informe exportado omite rutas completas/PIDs, pero revisa nombres de procesos y archivos antes de compartir. No hay cuentas ni telemetría remota.

## Desarrollo y compilación desde el código fuente

Estos pasos solo son necesarios para desarrollar o compilar, no para utilizar el ZIP portable:

1. Instala Python 3.11+ (se recomienda Python 3.13 x64) desde [python.org](https://www.python.org/downloads/windows/).
2. Ejecuta `setup.bat` para crear una `.venv` local, instalar dependencias y ejecutar las pruebas.
3. Ejecuta `launch.bat` para abrir la interfaz sin consola; si falla, usa `debug-launch.bat`.
4. Ejecuta `build-portable.bat` en Windows para compilar y probar `dist\ProcTact\ProcTact.exe`. Conserva toda la carpeta `dist\ProcTact` al distribuirla.

## CLI de solo lectura

```powershell
.\.venv\Scripts\python.exe -m proctact monitor --target "C:\Games\MyGame\Game.exe" --duration 30 --out session.json
.\.venv\Scripts\python.exe -m proctact compare examples/before.csv examples/after.csv --out comparison.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Ejemplos sintéticos: no son benchmarks reales. CPU normalizada por núcleos lógicos; memoria disponible del sistema/RSS, no RAM liberable; E/S no equivale necesariamente a disco físico. FPS = 1000 / media de tiempo de cuadro; 1% low = 1000 / media del 1% más lento; P99 por rango más cercano; proporción >50 ms. Según la columna, PresentMon puede medir cuadros presentados y no nativos.

## Validación

32 pruebas automatizadas superadas en Linux y [Windows CI](https://github.com/ElGhostWolf/proctact/actions/runs/52144502088), incluidas política inteligente, perfiles, informes, prioridades simuladas, journal y restauración, filtrado, comparación e icono de marca. Importación de GUI verificada. La compilación portable de Windows x64 superó su prueba empaquetada (Tcl 8.6.15, selector de idioma, backend de bandeja e icono). Falta validar la GUI, bandeja y restauración en uso real. No hay resultados de FPS reales.

References: [PresentMon](https://github.com/GameTechDev/PresentMon), [psutil](https://github.com/giampaolo/psutil), [PyInstaller](https://pyinstaller.org/en/stable/), [pystray](https://pystray.readthedocs.io/en/latest/usage.html), [Windows CPU scheduling priorities](https://learn.microsoft.com/en-us/windows/win32/procthread/scheduling-priorities).

### Cambios en v0.6.0-alpha

El botón **English / Español** de la cabecera cambia menús, estados, avisos, bandeja y comparación A/B. El idioma queda guardado localmente. Detén y restaura el modo antes de cambiar el idioma. Las claves JSON de exportación permanecen en inglés para mantener compatibilidad.

El flujo `.github/workflows/windows.yml` compila Windows x64 en GitHub Actions. La [ejecución exitosa](https://github.com/ElGhostWolf/proctact/actions/runs/52144502088) aprobó las 32 pruebas, la compilación y la prueba empaquetada. Un flujo de publicación independiente verificó el ZIP y su suma SHA-256 y los adjuntó a la [versión preliminar pública](https://github.com/ElGhostWolf/proctact/releases/tag/v0.6.0-alpha). Antes de publicar una versión estable, falta validar la interfaz, bandeja y restauración reales en Windows, además de medir el rendimiento en juegos.
