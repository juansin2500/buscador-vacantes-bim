# BIM Career Radar — Buscador de Vacantes BIM & Arquitectura

Aplicación web (local y lista para **GitHub Pages + GitHub Actions**) con motor de búsqueda silencioso en segundo plano diseñada a la medida del perfil técnico de **Juan David Leguizamón Vásquez** (Arquitecto, Modelador 3D, Coordinación BIM, Revit, AutoCAD, Rhino, Grasshopper, Twinmotion, ISO 19650).

## Características

- **Rastreo silencioso multi-portal** (`scraper.py`): consulta portales públicos y APIs abiertas (LinkedIn público, RIBA Jobs, World-Architects, Archinect, Arbeitnow, RemoteOK, Remotive, Jobicy y Himalayas) sin abrir ventanas visibles.
- **Filtro estricto de experiencia**: descarta automáticamente ofertas que exijan más de 3 años de experiencia o cargos Senior, Director, Principal, Gerente, BIM Manager o perfiles de software/cloud.
- **Filtro geográfico y modalidad**: acepta únicamente vacantes **Remotas** (Worldwide / LATAM / Europa / Colombia) o **Híbridas / Presenciales** en **Colombia o Europa**.
- **Porcentaje de afinidad (0–100%)** (`profile_matcher.py`): puntúa cada oferta según rol objetivo, herramientas de tu CV, afinidad de dominio, modalidad e idioma.
- **Base de datos SQLite sin duplicados** (`data/vacantes.db`) + exportación automática a `docs/jobs.json`.

---

## Opción A: Alojar gratis en GitHub Pages + Rastreo diario con GitHub Actions

El proyecto ya incluye todo configurado en `docs/` y `.github/workflows/daily_scrape.yml`:

1. **Crea un repositorio nuevo** en GitHub (por ejemplo `buscador-vacantes-bim`, público para usar GitHub Pages gratis) y sube el contenido de la carpeta `buscador-vacantes-bim`.
2. **Activa GitHub Pages:**
   - Ve a **Settings → Pages** en tu repositorio.
   - En **Build and deployment → Source**, elige **Deploy from a branch**.
   - Selecciona la rama **`main`** y la carpeta **`/docs`**, luego haz clic en **Save**.
   - En 1–2 minutos tu dashboard quedará público en: `https://<tu-usuario>.github.io/buscador-vacantes-bim/`
3. **Rastreo automático diario (GitHub Actions):**
   - El workflow `.github/workflows/daily_scrape.yml` corre automáticamente todos los días a las **7:00 AM hora Colombia (12:00 UTC)** y actualiza `docs/jobs.json`.
   - También puedes ejecutarlo cuando quieras desde la pestaña **Actions → Rastreo Diario de Vacantes BIM → Run workflow**.

---

## Opción B: Uso local en Windows

1. **Abrir el dashboard local:** haz doble clic en `iniciar_dashboard.bat` (abre `http://127.0.0.1:5050`).
2. **Actualizar vacantes manualmente:** haz clic en **"Actualizar vacantes ahora"** dentro del dashboard o ejecuta `actualizar_vacantes.bat`.
3. **Programar tarea diaria en Windows:** agrega `actualizar_vacantes.bat` al **Programador de tareas** (*Task Scheduler*); usa `pythonw.exe`, por lo que corre 100% en segundo plano guardando el registro en `logs\scraper.log`.
