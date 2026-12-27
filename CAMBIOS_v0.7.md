# ProcTact v0.7.0-alpha — diseño, implementación y validación

**Estado:** nueva versión alpha; v0.6.0-alpha se mantiene disponible. Python 3.11+, psutil 6/7, Tkinter/ttk, Pillow y pystray en Windows. Licencia MIT. Objetivo Windows 10/11 x64; pruebas unitarias, ventanas desechables y compilación verificadas en Windows 11 x64, Windows 10 pendiente. Sin elevación, telemetría remota, limpieza artificial de RAM ni cambios en servicios.

## Archivos

| Archivo nuevo | Responsabilidad |
|---|---|
| `proctact/catalog.py` | Catálogo por familia, regla por categoría y ruta, migración, bloqueo y protección de launchers. |
| `proctact/windows_safety.py` | Verificación conservadora de sesión, cuenta, identidad, elevación/integridad, procesos críticos, servicios, relación con objetivo. |
| `proctact/session_close.py` | Plan, confirmación, WM_CLOSE, seguimiento no bloqueante y reapertura explícita; historial independiente. |
| `proctact/resource_pressure.py` | RAM disponible/uso, consumidores, presets y límites. |
| `proctact/profile_ui.py` | Diálogos de reglas de perfil y monitor CPU/RAM bilingües. |
| `proctact/ui_helpers.py` | Agrupación de consumo, deltas correctamente orientados y barra de título oscura opcional. |
| `tests/test_catalog_v07.py` | Categorías, reglas y protecciones simuladas. |
| `tests/test_graceful_v07.py` | Cierre simulado, timeout, persistencia y reapertura. |
| `tests/test_pressure_v07.py` | Presión, presets, listas y cálculo visual. |

Archivos modificados: `gui.py` (interfaz y ciclo de sesión), `boost.py` (guardia previa a **nuevos** cambios de prioridad), `monitor.py` (porcentaje de RAM real), `automation.py` (filtro de ejecutables obsoletos), `__init__.py` (versión), documentación. `Journal`, `Entry`, `ExclusiveLock`, la lógica de restauración y las 32 pruebas originales se conservan. No se cambia el formato ni la ubicación de `priority-journal.json`. La suite original se incluye íntegra.

## Política por perfil

Ejemplo conceptual, almacenado bajo una ruta de juego en `%LOCALAPPDATA%\ProcTact\automatic-settings.json` (JSON real: las rutas están escapadas):

```json
{
  "last_target": "C:\\Games\\MyGame.exe",
  "profiles": {
    "C:\\Games\\MyGame.exe": {
      "name": "MyGame",
      "excluded": ["c:\\apps\\important.exe"],
      "rules": {
        "categories": {
          "browsers_editors": "priority",
          "communication": "keep",
          "peripherals": "keep",
          "launchers": "keep",
          "sync_media": "keep",
          "custom": "keep"
        },
        "app_actions": {
          "c:\\apps\\discord.exe": "close",
          "c:\\apps\\spotify.exe": "priority"
        },
        "blocked_paths": ["c:\\apps\\important.exe"],
        "protected_launchers": ["c:\\steam\\steam.exe"],
        "independent_launchers": [],
        "standalone_target": false,
        "smart_preset": "balanced",
        "thresholds": {
          "min_app_cpu": 2.0,
          "system_threshold": 60.0,
          "target_threshold": 1.0,
          "ram_alert": 85.0
        },
        "close_timeout": 5.0
      }
    }
  },
  "smart": true,
  "auto_profiles": false,
  "language": "es"
}
```

Prioridad: protecciones del motor > objetivo y launcher activo > lista de bloqueo > override exacto por ruta > categoría > intacta. El catálogo no es una lista de procesos que se deban terminar. Las familias nuevas quedan intactas por defecto; los navegadores/editores conservan la regla de v0.6. Las apps personalizadas necesitan autorización por ruta absoluta. Una regla `keep` es una inclusión explícita sin intervención; la lista de bloqueo prevalece. Las exclusiones antiguas se migran a bloqueos. Los identificadores internos no se traducen.

Categorías contempladas: navegadores y editores, comunicación (Discord, Teams, Slack, Zoom, Telegram, Signal), periféricos/RGB (Razer, Logitech, Corsair, SteelSeries, Wallpaper Engine), launchers (Steam, Epic, Battle.net, EA, Ubisoft, GOG), sincronización/media/correo (OneDrive, Google Drive, Dropbox, Spotify, Outlook, Thunderbird), personalizadas. Los nombres varían según versión y no todas las apps muestran una ventana adecuada para WM_CLOSE.

Para un launcher secundario, selecciona explícitamente la ruta y confirma que no inicia ni sostiene el juego; protege el launcher activo o confirma que el objetivo es standalone. El motor además protege ancestros y descendientes del juego y rutas de instalación típicas; si no puede verificar la relación, no actúa. Ningún detector genérico conoce todas las dependencias entre launchers y juegos, por eso ante duda hay que usar Intacta.

## Cierre limpio y reapertura

1. Configura la app (no la selecciones como objetivo). Guarda los documentos, termina llamadas y verifica sincronizaciones.
2. Activa optimización; el juego debe estar en ejecución. La GUI pide confirmación separada con rutas/PID de las ventanas elegibles. También puedes pedir cierre limpio manualmente durante esa sesión.
3. WindowsSafety vuelve a verificar el proceso, token, sesión, servicios y objetivo. Solo se publica `WM_CLOSE` a ventanas superiores visibles y tituladas de ese PID; no se emplea terminate, kill, suspensión, EmptyWorkingSet ni automatización de diálogos de guardar.
4. La respuesta de la ventana no está garantizada. Un timeout (1–30 s, inicial 5 s) deja el proceso intacto: **no se fuerza el cierre**. Apps de bandeja sin ventanas visibles pueden seguir vivas. Una ventana cerrada no significa que el proceso o todos sus helpers hayan salido. Solo se registra la salida observada del proceso y de otros procesos con la misma ruta, no una cantidad de RAM supuestamente liberada.
5. Tras detener o salir del objetivo, **Reabrir apps** ofrece las rutas registradas para ese perfil. Requiere confirmación nueva, evita duplicados, comprueba identidad de archivo y arranca el ejecutable original sin argumentos ni shell. Puede fallar para programas Store/actualizados que necesiten otro launcher. No se garantizan documentos, pestañas, estado de sincronización, llamadas ni perfiles.

El historial independiente es `%LOCALAPPDATA%\ProcTact\closed-apps.json`, indexado por ruta del objetivo y ruta de la app. Cada registro incluye `path`, `name`, `fingerprint` (tamaño, mtime en ns e identificador de archivo). Se escribe de forma atómica tras observar la salida. Si no se puede inicializar/escribir el historial, no se envía el cierre; si falla tras el cierre se informa. Si ProcTact se interrumpe entre el WM_CLOSE y la comprobación de salida, una reapertura puede no quedar registrada. No hay reapertura automática. No se comparte este archivo.

## Presión de RAM y CPU

`psutil.virtual_memory().available` es RAM disponible real según el sistema, en MiB; el porcentaje se deriva de `(total - available)/total * 100`. El RSS mostrado por proceso puede incluir memoria compartida y no equivale a la memoria que recuperaría un cierre. No se suman RSS para afirmar un ahorro global. La CPU por proceso se normaliza por núcleos lógicos, muestreo cada 2 s (3 s en bandeja). Se distinguen muestras no disponibles de cero. La estimación CPU objetivo/resto puede variar porque las ventanas de muestreo no son exactamente idénticas. El umbral RAM modifica la alerta, **no desencadena cierres automáticos**.

| Smart | CPU app mínima | CPU equipo | CPU objetivo | Aviso RAM |
|---|---:|---:|---:|---:|
| Conservador | 4% | 75% | 2% | 90% |
| Equilibrado | 2% | 60% | 1% | 85% |
| Agresivo | 1% | 45% | 0,5% | 80% |

Modo personalizado: CPU app y objetivo 0,1–100%, CPU equipo 10–100%, alerta RAM 50–99%. Se conservan las dos muestras de presión SMART y restauración original. El modo Directo no usa esos umbrales de CPU, pero comparte todas las protecciones. Auto perfiles selecciona otro perfil guardado cuando el motor está desactivado; exige activar de nuevo para respetar las reglas autorizadas.

## UX v0.7

- Banner compacto y tarjetas con borde, consumo estimado del objetivo, RAM disponible y barra de presión. GB/MB se muestran con la convención binaria de Windows (1024 MiB por GB); los datos internos siguen en MiB. Las utilidades internas concretas de Office/Windows se ocultan y no son objetivos elegibles. Los controles de acción se alinean a la derecha con etiqueta y selección explícita.
- Dashboard con apps de fondo en ejecución, CPU/RSS y acción guardada por app; doble clic abre reglas. Los cambios se guardan, no ejecutan cierres instantáneos.
- Tabla Aplicaciones: filtro de utilidades obsoletas, juegos y apps conocidas primero entre Estados equivalentes, búsqueda con guía; categoría, consumo y acción reemplazan Origen.
- Monitor independiente de mayores consumidores, con selección segura para editar reglas.
- Rendimiento: tarjetas promedio, 1% low y P99, colores y porcentajes (menor P99 es mejor), botón principal alineado a la derecha y aviso sin capturas; detalle/exportación conservados.
- Scrollbar con tema oscuro cuando ttk lo admite, barra de título DWM opcional según Windows/tema. No se migró de Tkinter ni se añadió drag & drop (no es nativo de Tkinter y requeriría una dependencia adicional).

## Tamaño mínimo y DPI

Las páginas y los diálogos usan una columna de grid: filas fijas con weight=0 y una región intermedia con weight=1, scrollbar y altura mínima. El programa calcula el mínimo a partir de los tamaños solicitados por Tk, no de un tamaño fijo que puede recortar botones. En el equipo Windows 11 de prueba (1920×1080), el mínimo fue 940×814 al escalado Tk equivalente de 100%, y 974×872 al de 125%. El EXE empaquetado se abrió en ventana normal, se redimensionó de mayor a mínimo y verificó que los controles seguían dentro del área de sus padres, la tabla se encogía y el scrollbar llegaba al final. No se modificó el escalado global de Windows. En pantallas más pequeñas, el mínimo dinámico puede superar el área disponible; conviene comprobar su resolución.

## Ejecutar y probar

En un equipo Windows compatible, extrae esta versión **en una carpeta nueva**. Es código fuente, no EXE.

1. Guarda/copias de seguridad de `automatic-settings.json` y de tus datos de perfil; **no borres priority-journal.json**. No ejecutes ProcTact 0.6 y 0.7 simultáneamente. La versión 0.6 no entiende las reglas nuevas y podría perderlas al guardar configuración.
2. Si quieres ejecutar desde código, Python 3.11+ y `setup.bat` crean la venv local; abre `launch.bat`.
3. Para tests desde esa carpeta:
   ```powershell
   .\.venv\Scripts\python.exe -m unittest discover -s tests -v
   ```
4. Para generar el portable en Windows, `build-portable.bat`. El ejecutable y `_internal` deberán viajar juntos. El build publicado 0.6 permanece intacto.

Pruebas de esta entrega: **67 unittest (32 originales + 35 nuevas)** aprobadas en Windows 11 x64; las 65 previas pasaron en Linux. También se verificó WM_CLOSE real con una ventana desechable, timeout sin forzar cierre, reapertura real, restauración de prioridad tras Stop, salida del objetivo, recuperación del journal en otra instancia y cierre real de GUI. El portable compilado superó smoke y arranque/cierre normal. Consulta validation/windows-native-result.json y validation/windows-native-notes.md. No se han medido FPS ni ahorro de RAM en juegos reales; no se valida cualquier launcher/app ni Windows 10.

### Checklist Windows antes de publicar

- Ejecutar suite y smoke empaquetado Windows; comprobar el tema y tamaños 100%, 125% y 150%, en español e inglés.
- Probar prioridad con un navegador de prueba, observar Below Normal y restauración a Normal en Administrador de tareas; cerrar juego, repetir en modo directo/inteligente.
- Probar cierre con una app descartable y sin documentos: permiso previo, ventana cerrada, proceso realmente ausente y reapertura con confirmación. Probar una app que pregunta guardar, cancelar la operación y comprobar timeout sin terminación. Comprobar una app que sigue en bandeja.
- Probar perfiles con juego + launcher conocido, proceso elevado, servicio y ruta desconocida **mediante simulación**; no tocar procesos críticos reales. Validar journal de prioridad preexistente y cambios externos.
- Realizar mediciones pareadas varias veces, misma escena/configuración/estado de energía, y observar RAM disponible y CPU, no solo cantidad de procesos. Conclusiones: si no hay diferencia por encima de variación de las capturas, no afirmar mejora.

Referencias técnicas oficiales: [WM_CLOSE](https://learn.microsoft.com/en-us/windows/desktop/winmsg/wm-close), [Cierre de ventanas](https://learn.microsoft.com/en-us/windows/desktop/learnwin32/closing-the-window), [Token information class](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ne-ntifs-_token_information_class), [Barra de título oscura DWM](https://learn.microsoft.com/en-us/windows/apps/desktop/modernize/ui/apply-windows-themes), [psutil](https://psutil.readthedocs.io/).
