# market-tool

CLI para **extraer datos** desde imágenes de gráficos (stub de visión), guardarlos en **JSON**, exportar a **Excel** y un paso **predict** (mock). Arquitectura y extensiones: **`AGENTS.md`**.

## Requisitos

Antes de instalar, necesitás tener:

| Herramienta | Notas |
|-------------|--------|
| **Windows** | Esta guía usa **PowerShell**. En Mac/Linux los comandos son análogos. |
| **Git** | [Descarga](https://git-scm.com/download/win) — verificación: `git --version`. |
| **Python 3.10+** | [python.org](https://www.python.org/downloads/) — en el instalador, **Add python.exe to PATH**. |
| **Internet** | Solo la primera vez, para descargar paquetes. |

## Instalación

Ejecutá estos pasos **en orden**, desde PowerShell, en la carpeta donde clonás el repo (ajustá la URL del `git clone`).

1. **Código**
   ```powershell
   git clone <URL_DE_TU_REPO>
   cd python-template
   ```

2. **PowerShell: permitir activar el venv** (una vez por usuario en la PC)
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
   ```
   Cerrá y volvé a abrir la terminal, `cd` otra vez al repo.

3. **Entorno virtual y activación**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   Deberías ver `(.venv)` al inicio de la línea.

4. **Dependencias y paquete** (con `(.venv)` activo)
   ```powershell
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   python -m pip install -e .
   ```

5. **Configuración**
   ```powershell
   copy .env.example .env
   ```

6. **Comprobar**
   ```powershell
   poe start
   poe test
   ```
   (`poe start` muestra la ayuda del CLI; `poe test` corre la batería de tests.)

Si los pasos 4–6 dan OK, la instalación terminó.

## Uso

Las tareas están definidas en `pyproject.toml` (sección `[tool.poe.tasks]`), al estilo de **`npm run`**. El gestor es **[Poe the Poet](https://poethepoet.natn.io/)** (`poe`).

| Acción | Comando corto | Equivalente largo |
|--------|----------------|---------------------|
| Ayuda del CLI | `poe start` | `python -m src.cli.main --help` |
| Tests (vía CLI) | `poe test` | `python -m src.cli.main test` |
| Pytest directo | `poe pytest` | `python -m pytest` |
| Pipeline ejemplo: extraer | `poe extract` | `… extract --input data/raw --output data/processed` |
| … exportar Excel | `poe export` | `… export …/curvas.xlsx` |
| … predict | `poe predict` | `… predict …/predict.json` |

Listar tareas: `poe --help`. Argumentos extra al comando subyacente: `poe start -- extract --help` (según [documentación de poe](https://poethepoet.natn.io/guides/passing_arguments.html)).

**Ejemplo encadenado:** imagen en `data/raw/`, luego `poe extract`, `poe export`, `poe predict`.

También podés usar el ejecutable **`market-tool`** (si está en el PATH) o **`python -m src.cli.main …`**; en Windows suele andar mejor `poe` o el módulo.

## Para desarrolladores

Visión, OCR y predicción: **`AGENTS.md`** y búsqueda de `EXTENSION POINT:` en el código.

## Tests con pytest

```powershell
poe pytest
python -m pytest -m unit
python -m pytest -m integration
```

## Desarrollo con IA (Cursor, Windsurf, …)

Leé **`AGENTS.md`** en la raíz del repo.

## Solución de problemas

- **`python` no se reconoce**  
  Reinstalá Python con **Add to PATH**, o usá el launcher: **`py -3`** en lugar de `python` en todos los comandos de instalación y uso.

- **`pip` no se reconoce**  
  En Windows es habitual. No hace falta el comando `pip` suelto: usá **`python -m pip`** o **`py -3 -m pip`**.

- **`Activate.ps1` — ejecución de scripts deshabilitada**  
  Corré el paso 2 de instalación (`Set-ExecutionPolicy … -Scope CurrentUser`) y reiniciá la terminal. Alternativa: abrí **CMD**, `cd` al repo y `.\.venv\Scripts\activate.bat`.

- **`market-tool` o `poe` no se reconoce**  
  Quedan en `Scripts` del venv (p. ej. `.\.venv\Scripts\poe.exe`, `market-tool.exe`). Podés usarlos por ruta o seguir con **`python -m src.cli.main`**. Para PATH global: *Variables de entorno* → agregá `Python3xx\` y `Python3xx\Scripts\` (`where python` ayuda).

- **`ModuleNotFoundError: No module named 'typer'`** (u otro paquete) con `(.venv)` activo  
  El venv está vacío hasta el paso 4: tenés que ejecutar **`python -m pip install -r requirements.txt`** y **`python -m pip install -e .`** con el venv activo. Si instalaste antes sin venv, eso quedó en otro Python.

- **No querés usar entorno virtual**  
  Saltá los pasos 2 y 3; en el paso 4 usá el mismo `python` global. Igual necesitás los tres `pip install`.

- **Windows abre la Microsoft Store al escribir `python`**  
  *Configuración → Aplicaciones → Alias de ejecución de aplicaciones* → desactivá alias de `python.exe` / `python3.exe`, o usá **`py -3`**.

- **Error de variables `.env`**  
  Compará tu `.env` con `.env.example`.
