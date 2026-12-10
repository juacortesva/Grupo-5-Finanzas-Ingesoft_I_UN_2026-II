# Estado del Proyecto y Memoria de Contexto — Asesor Financiero Personal

| | |
| :--- | :--- |
| **Equipo** | Grupo 5 (`@KevinVerjan`, `@Estebandido-exe`, `@josuarezvi`, `@juacortesva`) |
| **Ubicación** | `docs/project_status.md` |
| **Asignatura** | Ingeniería de Software I — Universidad Nacional de Colombia (UNAL) 2026-II |
| **Última Actualización** | 2026-12-10 |
| **Estado Global** | **Entrega 2 — Sistema Final Integrado (`REQ-01`)** (Fases 0 a 3 completadas: Backend FastAPI + Alembic + `pytest` unit/integration/e2e y Frontend React + `Vitest` consolidados sobre `CT-01`..`CT-12`) |
| **Referencias** | `docs/code_style.md`, `docs/estructura_repositorio.md`, `docs/adr/adr-0001.md` a `adr-0007.md`, `docs/req/REQ-01.md`, `docs/design/01_Architectural_and_Detailed_Design.md`, `docs/design/02_Interaction_and_Data_Design.md`, `docs/contracts/` |

---

## 1. Propósito de este Documento (Instrucciones para la IA)

Este archivo actúa como la **Fuente Única de Verdad (Single Source of Truth)** sobre el estado actual del repositorio, las decisiones de arquitectura aprobadas, las reglas de negocio y el plan de trabajo incremental del proyecto **Asesor Financiero Personal**.

Cualquier asistente de IA que reciba este documento debe:
1. **Respetar estrictamente la arquitectura, capas y convenciones** aquí descritas sin inventar módulos, colas de mensajes (brokers) ni tecnologías fuera del stack aprobado en `ADR-0001`.
2. **Distinguir entre lo que ya existe en el repositorio (Sección 3.1) y lo que está pendiente de construir (Sección 3.2 y Sección 6)**.
3. **Aplicar todas las restricciones de código de `docs/code_style.md`** (tipado estricto, aritmética `Decimal`, privacidad en logs y límites de complejidad).

---

## 2. Resumen del Sistema y Reglas Inmutables

### 2.1 Propósito del Sistema (`REQ-01`)
Aplicación web interactiva que permite a los usuarios descubrir y registrar su perfil financiero mediante una encuesta breve de *onboarding* (máximo 10 preguntas, menos de 3 minutos), evaluando sus respuestas contra una matriz de ponderación para asignar una categoría de inicio (`CONSERVATIVE`, `MODERATE`, `AGGRESSIVE`) que personalice su plan financiero.

### 2.2 Matriz de Decisiones Arquitectónicas y Reglas de Negocio

| Identificador | Regla / Decisión | Restricción Técnica Obligatoria |
| :--- | :--- | :--- |
| **`ADR-0001`** | **Stack Tecnológico e Infraestructura** | **Frontend:** React + Vite + TypeScript 5+. **Backend:** Python 3.11+ con FastAPI, SQLAlchemy 2.0 y Pydantic v2. **Base de Datos:** servidor PostgreSQL externo del curso (`g1-team-5-db`) conectado vía `DATABASE_URL` en `.env`. **Contenedores:** `docker-compose.yml` y `Dockerfile` solo para backend y frontend en desarrollo y en la VM del curso (`CentOS Stream 10`, directorio `/opt/projects-g1/team-5`). |
| **`ADR-0001` / `code_style.md`** | **Precisión Numérica Estricta (Cero `float`)** | **Prohibido usar `float`** para puntajes, pesos de preguntas, valores de opción o montos. En Python se usa exclusivamente `decimal.Decimal` inicializado desde `str` o `int` (ej. `Decimal("0.15")`). En PostgreSQL se usa `NUMERIC(precision, scale)` con `asdecimal=True`. En TypeScript viajan como `string`. |
| **`ADR-0002`** | **Construcción Híbrida Incremental** | **Fase 0:** *Walking Skeleton* (tubería E2E mínima tras limpiar tablas residuales y `alembic_version` en `g1-team-5-db`). **Fases 1 a 3:** *Vertical Slices* por escenario de `REQ-01`. Prohibido desarrollar por capas horizontales aisladas. |
| **`ADR-0003` / `estructura_repositorio.md`** | **Arquitectura Modular y Data Ownership** | División primaria por módulos de dominio (`survey/`, `categorization/`) y secundaria por capas (`router` $\rightarrow$ `service` $\rightarrow$ `engine`/`repository` $\rightarrow$ `models`). Ningún módulo puede importar `models.py` o `repository.py` de otro módulo; el cruce usa DTOs (`ScoredAnswerDTO`, `EvaluationResult`) y aislamiento por `client_id`. |
| **`ADR-0004`** | **Persistencia Progresiva y Locks** | Guardado unitario por respuesta (`save_answer`) con bloqueo pesimista (`SELECT ... FOR UPDATE`), índice único parcial `(client_id) WHERE status = 'DRAFT'` (`BR-02`) y transición atómica `UPDATE ... WHERE status = 'DRAFT'` al cerrar (`BR-03`). |
| **`ADR-0005`** | **Tolerancia Síncrona a Fallos** | Evaluación síncrona tras confirmar `COMPLETED`; ante falla de cálculo o persistencia definitiva registra `UNDER_EVALUATION` con `evaluation_status = 'ERROR'` y `total_score = null` sin brokers ni colas (`BR-06`), y propaga `EvaluationPersistenceError` en fallo doble. |
| **`ADR-0006`** | **Privacidad, Auth y 404** | El `user_id` (`client_id` en BD) se inyecta vía `Depends(get_current_user)` (nunca del body HTTP). Encuestas inexistentes o ajenas devuelven `404` (nunca `403`). **Prohibido registrar en logs (`logger.error`, `print`) respuestas, puntajes ni PII.** |
| **`ADR-0007`** | **Adaptadores API y `fetch` Nativo** | Frontend desacoplado detrás de `SurveyApiPort` (`mockSurveyApi` vs `httpSurveyApi`) conmutable por `VITE_USE_MOCK_API`, sobre cliente HTTP nativo tipado (`httpClient.ts`). |
| **`BR-01`** | **Acotación del Cuestionario** | La encuesta activa consta de **10 preguntas parametrizadas** (límite máximo admitido) en la tabla `question` con peso no negativo. La semilla `seed_phase0.py` carga las 10 con peso `0.20` cada una. |
| **`BR-02`** | **Unicidad de Borrador (`DRAFT`)** | Un cliente puede tener **a lo sumo un borrador (`DRAFT`) activo** a la vez; al reingresar retoma ese mismo borrador sin perder respuestas previas. |
| **`BR-03`** | **Completitud e Inmutabilidad (`COMPLETED`)** | La encuesta solo pasa a `COMPLETED` con todas las preguntas obligatorias respondidas. Una vez `COMPLETED`, es **inmutable** y rechaza modificaciones (`InvalidStateError`). |
| **`BR-04`** | **Categoría Única Vigente** | Todo cliente que completa la encuesta obtiene exactamente una categoría inicial vigente en `financial_profile` vinculada a la encuesta origen. |
| **`BR-05`** | **Desempate Conservador en Umbral** | Si el puntaje calculado se ubica exactamente en el límite (`<=`) entre dos categorías financieras, `ScoringEngine.determine_category` asigna por defecto la categoría de **menor riesgo** (más conservadora). |
| **`BR-06`** | **Asignación Provisional ante Fallo** | Si falla el cálculo o persistencia al evaluar, **no se lanza HTTP 500** ni se usan colas asíncronas. Se captura el error, se asigna `UNDER_EVALUATION` con `evaluation_status = 'ERROR'` y `total_score = null`, sin reabrir la encuesta `COMPLETED` (y propagando `EvaluationPersistenceError` ante fallo doble). |

---

## 3. Estructura de Directorios (Realidad Actual vs. Arquitectura Objetivo)

### 3.1 Estado Actual en el Repositorio
El repositorio contiene la documentación de ingeniería aprobada, la **infraestructura de despliegue** (PR #22), el **Walking Skeleton + base de encuesta en `frontend/`** (PR #26), el **Walking Skeleton completo en `backend/`** y la **integración completa de las Fases 1 a 3 (`REQ-01`)** hasta el PR #45 (persistencia progresiva, reanudación de borrador, perfil financiero, resultado provisional `UNDER_EVALUATION`, UI completa y pruebas unitarias, de integración y E2E en verde):

```text
Grupo-5-Finanzas-Ingesoft_I_UN_2026-II/
├── README.md                                            # Ejecución local, semilla Fase 0, pruebas, despliegue VM y uso de IA
├── .env.example                                         # Plantilla de DATABASE_URL, FRONTEND_PORT, VITE_USE_MOCK_API y opciones backend
├── .gitignore
├── docker-compose.yml                                   # Proyecto team-5: servicios backend y frontend (+ db opcional con --profile local-db)
├── backend/
│   ├── Dockerfile                                       # Imagen Python 3.12 del backend
│   ├── entrypoint.sh                                    # alembic upgrade head + uvicorn
│   ├── .dockerignore
│   ├── pyproject.toml                                   # Dependencias y configuración de Ruff, Mypy y Pytest
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py                                       # Importa src.core.models, src.survey.models y src.categorization.models
│   │   ├── script.py.mako
│   │   └── versions/0001_initial_schema.py              # Esquema de 6 tablas + semilla inicial de Fase 0
│   ├── scripts/
│   │   └── seed_phase0.py                               # Semilla idempotente con catálogo provisional calibrado (Fase 0)
│   ├── src/
│   │   ├── main.py                                      # App FastAPI (/api/health, /api/docs, /api/surveys)
│   │   ├── core/ (config.py, database.py, models.py, auth_deps.py, exceptions.py, schemas.py)
│   │   ├── survey/ (router.py, service.py [incl. get_survey_manager], repository.py, models.py, schemas.py, enums.py)
│   │   └── categorization/ (service.py [incl. get_categorization_service], engine.py, repository.py, models.py, schemas.py, enums.py)
│   └── tests/
│       ├── conftest.py                                  # Soporta PostgreSQL real (TEST_DATABASE_URL) y fallback SQLite
│       ├── db_safety.py                                 # Guardia de seguridad para nombres de BD de prueba
│       ├── doubles/ (survey_doubles.py, categorization_doubles.py)  # Dobles de prueba (docs/contracts/dobles-de-prueba.md)
│       ├── unit/ (test_db_safety.py)
│       ├── integration/ (conftest.py, test_profile_repository.py, test_save_answer_repository.py, test_schema_constraints.py, test_schema_migration.py, test_seed_idempotency.py, test_survey_lifecycle_repository.py, test_survey_queries_repository.py)
│       ├── e2e/ (test_survey_end_to_end.py)
│       ├── survey/ (test_survey_contracts.py, test_survey_manager_unit.py, test_survey_provisional_result_http.py, test_survey_router_with_stub.py, test_survey_save_and_resume_http.py)
│       └── categorization/ (test_scoring_engine.py, test_scoring_engine_validations.py, test_categorization_service.py, test_categorization_service_unit.py)
├── frontend/
│   ├── Dockerfile                                       # Build con Node + nginx
│   ├── nginx.conf                                       # Sirve React y reenvía /api/ al backend
│   ├── .dockerignore
│   ├── .env.example                                     # VITE_USE_MOCK_API=false por defecto
│   ├── .prettierrc
│   ├── .prettierignore
│   ├── eslint.config.js
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   ├── tsconfig.app.json
│   ├── tsconfig.node.json
│   ├── vite.config.ts
│   └── src/
│       ├── App.tsx
│       ├── main.tsx
│       ├── index.css
│       ├── testSetup.ts
│       ├── vite-env.d.ts
│       ├── api/
│       │   ├── generated/.gitkeep
│       │   ├── healthService.ts
│       │   ├── healthService.test.ts
│       │   ├── httpClient.ts
│       │   └── httpClient.test.ts
│       ├── features/
│       │   ├── categorization/
│       │   │   ├── components/ (CategorySummaryPanel.tsx, EvaluationScoreBadge.tsx, FinancialDashboardPanel.tsx)
│       │   │   └── types.ts
│       │   └── survey/
│       │       ├── api/ (surveyApi.ts, httpSurveyApi.ts, mockSurveyApi.ts, mockSurveyApi.test.ts)
│       │       ├── components/ (AnswerOptionButton.tsx, QuestionCard.tsx, SurveyNavigation.tsx, SurveyProgressBar.tsx, SurveyQuestionStep.tsx, SurveyResultCard.tsx)
│       │       ├── hooks/ (useAnswerSaver.ts, useSurvey.ts, useSurveyFeedback.ts, useSurveyLoader.ts, useSurveyNavigation.ts, useSurveySubmission.ts)
│       │       ├── pages/ (ProvisionalEvaluation.test.tsx, SurveyView.tsx, SurveyView.test.tsx)
│       │       └── types.ts
│       └── shared/
│           ├── components/ (ConnectivityBanner.tsx, ErrorAlert.tsx)
│           └── utils/ (formatters.ts, formatters.test.ts)
└── docs/
    ├── code_style.md                                    # Estándares Ruff, ESLint, Decimal, Logs
    ├── estructura_repositorio.md                        # Reglas de monorepo y capas
    ├── project_status.md                                # Estado actualizado del proyecto (este archivo)
    ├── adr/
    │   ├── adr-0001.md                                  # Selección del Stack (React, FastAPI, PostgreSQL externo)
    │   ├── adr-0002.md                                  # Estrategia Walking Skeleton + Vertical Slices
    │   ├── adr-0003.md                                  # Partición modular y Data Ownership por client_id
    │   ├── adr-0004.md                                  # Persistencia progresiva, bloqueo pesimista e índice DRAFT
    │   ├── adr-0005.md                                  # Tolerancia síncrona a fallos (UNDER_EVALUATION)
    │   ├── adr-0006.md                                  # Ocultamiento 404, auth server-side y logs sin PII
    │   └── adr-0007.md                                  # Aislamiento de adaptadores API (mock vs HTTP) y fetch nativo
    ├── api/
    │   └── openapi.json                                 # Esquema OpenAPI 3.1.0 exportado desde backend/src/main.py
    ├── contracts/
    │   ├── 01-http-start-survey.md                      # CT-01 a CT-12: contratos por operación HTTP/Service/Repo
    │   ├── ...
    │   ├── 12-repo-save-category.md
    │   └── dobles-de-prueba.md                          # Catálogo y uso de los dobles de prueba (stubs y fakes)
    ├── design/
    │   ├── 01_Architectural_and_Detailed_Design.md      # Componentes, diagramas de clases y responsabilidades
    │   └── 02_Interaction_and_Data_Design.md            # Diagramas de secuencia, modelo ER y contratos
    ├── req/
    │   └── REQ-01.md                                    # Requerimiento Capstone validado (US-01, AC-01.1 a 01.3)
    └── rfc/
        └── rfc_proyecto.md                              # Propuesta conceptual inicial
```

### 3.2 Árbol Objetivo Completo del Monorepo (Integrando `docs/` Existente + Evolución de Dominio)
Esta es la estructura completa del repositorio para las Fases 0 a 3, conservando la carpeta `docs/`:

```text
Grupo-5-Finanzas-Ingesoft_I_UN_2026-II/
├── README.md                                            # Descripción general, semilla, pruebas y despliegue en la VM
├── .env.example                                         # Plantilla con DATABASE_URL hacia g1-team-5-db (sin credenciales reales)
├── docker-compose.yml                                   # Orquestación de backend y frontend (+ db opcional con --profile local-db)
├── docs/                                                # Documentación de Ingeniería
│   ├── code_style.md                                    # Estándares Ruff, ESLint, Decimal, Logs
│   ├── estructura_repositorio.md                        # Reglas de monorepo y capas
│   ├── project_status.md                                # Estado actualizado del proyecto
│   ├── adr/
│   │   ├── adr-0001.md .. adr-0007.md
│   ├── api/
│   │   └── openapi.json                                 # Contrato OpenAPI exportado desde FastAPI
│   ├── contracts/                                       # Contratos por operación (CT-01 a CT-12)
│   │   └── 01-http-start-survey.md .. 12-repo-save-category.md
│   ├── design/
│   │   ├── 01_Architectural_and_Detailed_Design.md
│   │   └── 02_Interaction_and_Data_Design.md
│   ├── req/
│   │   └── REQ-01.md
│   └── rfc/
│       └── rfc_proyecto.md
├── backend/                                             # API REST y Lógica de Negocio
│   ├── Dockerfile                                       # Imagen reproducible del backend FastAPI
│   ├── entrypoint.sh                                    # Arranque: migraciones Alembic + uvicorn
│   ├── pyproject.toml                                   # Configuración de dependencias, Ruff, Mypy y Pytest
│   ├── alembic/                                         # Migraciones de esquema sobre PostgreSQL externo (g1-team-5-db)
│   │   ├── env.py
│   │   └── versions/
│   ├── scripts/
│   │   └── seed_phase0.py                               # Semilla idempotente con catálogo provisional de Fase 0
│   ├── src/
│   │   ├── main.py                                      # Punto de entrada de FastAPI y registro de routers
│   │   ├── core/                                        # config.py, database.py, models.py (ClientModel), auth_deps.py, exceptions.py, schemas.py
│   │   ├── survey/                                      # Módulo Survey (REQ-01)
│   │   │   ├── router.py                                # SurveyRouter (endpoints HTTP)
│   │   │   ├── service.py                               # SurveyManager + get_survey_manager
│   │   │   ├── repository.py                            # SurveyRepository (contrato + implementación SQLAlchemy)
│   │   │   ├── models.py                                # Tablas survey, question, question_option, answer
│   │   │   ├── schemas.py                               # DTOs Pydantic de entrada/salida (CamelCaseSchema)
│   │   │   └── enums.py                                 # SurveyStatus (DRAFT, COMPLETED)
│   │   └── categorization/                              # Módulo Categorization (REQ-01)
│   │       ├── service.py                               # CategorizationService + get_categorization_service
│   │       ├── engine.py                                # ScoringEngine (umbrales Decimal y BR-05 aislados)
│   │       ├── repository.py                            # ProfileRepository (contrato + implementación SQLAlchemy)
│   │       ├── models.py                                # Tabla financial_profile
│   │       ├── schemas.py                               # EvaluationResult, ScoredAnswerDTO, ProfileEvaluation
│   │       └── enums.py                                 # FinancialCategory (...), EvaluationStatus (COMPLETED, ERROR)
│   └── tests/
│       ├── conftest.py                                  # Fixtures PostgreSQL real (TEST_DATABASE_URL) / fallback SQLite
│       ├── db_safety.py                                 # Guardia de seguridad para BD de pruebas
│       ├── doubles/                                     # Dobles de prueba (stubs y fakes)
│       ├── unit/                                        # Pruebas unitarias transversales
│       ├── integration/                                 # Pruebas de integración contra PostgreSQL real
│       ├── e2e/                                         # Pruebas de extremo a extremo y privacidad
│       ├── survey/                                      # Pruebas de contratos, bloqueo FOR UPDATE e índice parcial DRAFT
│       └── categorization/                              # Pruebas de ScoringEngine (BR-05) y CategorizationService (BR-06)
└── frontend/                                            # Aplicación Web Cliente React + Vite + TS
    ├── Dockerfile                                       # Imagen reproducible del frontend React + Vite
    ├── nginx.conf                                       # Sirve el build y reenvía /api/ al backend
    ├── package.json                                     # Dependencias y scripts (openapi-typescript, vitest)
    ├── tsconfig.json                                    # Configuración estricta de TypeScript
    └── src/
        ├── api/                                         # Cliente HTTP (httpClient.ts), healthService.ts y tipos OpenAPI
        │   └── generated/
        ├── features/
        │   ├── survey/                                  # Adaptadores API, componentes, hooks y páginas del cuestionario
        │   │   ├── api/
        │   │   ├── components/
        │   │   ├── hooks/
        │   │   ├── pages/
        │   │   └── types.ts
        │   └── categorization/                          # Panel de resumen por categoría financiera
        │       ├── components/
        │       └── types.ts
        └── shared/                                      # Componentes UI reutilizables y utilidades puras
            ├── components/
            └── utils/
```

---

## 4. Estándares de Código, Naming y Reglas de Capas (`docs/code_style.md`)

### 4.1 Convenciones de Nombres (Naming Case)
- **Idioma:** Todo el código fuente (clases, métodos, variables, tablas, columnas) se escribe en **inglés**. Textos de UI, mensajes de error al usuario, docstrings y comentarios explicativos van en **español**.
- **Python (Backend):** `snake_case` para funciones, métodos, variables y módulos (`evaluate_profile`, `user_id`, `engine.py`). `PascalCase` para clases, modelos y schemas (`SurveyManager`, `ScoringEngine`, `EvaluationResult`). `UPPER_SNAKE_CASE` para constantes y enums (`UNDER_EVALUATION`).
- **TypeScript / React (Frontend):** `camelCase` para variables, funciones y hooks (`evaluateProfile`, `userId`, `useSurvey.ts`). `PascalCase` para componentes UI (`SurveyView.tsx`), interfaces y tipos.
- **PostgreSQL:** Tablas y columnas en `snake_case` (`financial_profile`, `client_id`, `total_score`), valores de estado en `UPPER_SNAKE_CASE` (`'DRAFT'`, `'COMPLETED'`).
- **Frontera JSON (API REST):** Los payloads JSON utilizan `camelCase` (`surveyId`, `totalScore`), convertidos automáticamente en FastAPI heredando de `CamelCaseSchema` (`alias_generator=to_camel`, `populate_by_name=True`, `from_attributes=True`).

### 4.2 Equivalencia directa entre Diagramas UML y Python
- UML `evaluateProfile(userId, surveyId, answers)` $\rightarrow$ Python `evaluate_profile(self, user_id: UUID, survey_id: UUID, answers: list[ScoredAnswerDTO]) -> EvaluationResult`
- UML `calculateScore(answers)` $\rightarrow$ Python `calculate_score(self, answers: list[ScoredAnswerDTO]) -> Decimal`
- UML `determineCategory(score)` $\rightarrow$ Python `determine_category(self, score: Decimal) -> FinancialCategory`
- UML `findDraftByUserId(userId)` $\rightarrow$ Python `find_draft_by_user_id(self, user_id: UUID) -> Survey | None`

### 4.3 Límites Cuantitativos y Calidad
- **Longitud máxima de línea:** 88 caracteres en Python (`Ruff`) / 100 caracteres en TypeScript (`Prettier`).
- **Longitud máxima de función:** 35 líneas efectivas (sin contar docstring).
- **Parámetros por función:** Máximo 4 (agrupar en DTO/Schema si se requieren más).
- **Complejidad ciclomática:** Máximo 10 (`Ruff C901`).
- **Anidamiento máximo:** 3 niveles (uso obligatorio de *Early Return* / cláusulas de guarda).
- **Pruebas (`pytest` / `Vitest`):** Nomenclatura `test_<operacion>_when_<condicion>_then_<resultado_esperado>` y estructura visual **AAA (Arrange - Act - Assert)**.

### 4.4 Ley de Dirección de Capas
$$\text{router} \longrightarrow \text{service} \longrightarrow \begin{cases} \text{engine} \\ \text{repository} \longrightarrow \text{models} \end{cases}$$
- `router.py` solo maneja HTTP, extrae `user_id` autenticado y traduce excepciones de dominio a códigos HTTP. Prohibido incluir consultas ORM o lógica.
- `service.py` orquesta casos de uso, maneja tolerancia a fallos y expone la función proveedora de dependencias del módulo (`get_survey_manager`, `get_categorization_service`). Prohibido importar `HTTPException` de FastAPI.
- `engine.py` ejecuta matemática pura en memoria con `Decimal`. Prohibido tocar base de datos o librerías web.
- `repository.py` encapsula SQLAlchemy filtrando siempre por `user_id` (`WHERE client_id = :user_id`).

---

## 5. Diseño de Datos y Contratos (`02_Interaction_and_Data_Design.md`)

### 5.1 Esquema Relacional en PostgreSQL (`g1-team-5-db`)
1. **`client` (`src/core/models.py`):**
   - `client_id` (UUID, PK — corresponde a `user_id` en Python y `userId` en UML/API), `email` (VARCHAR, UNIQUE, NOT NULL), `created_at` (TIMESTAMP).
2. **`survey` (`src/survey/models.py`):**
   - `survey_id` (UUID, PK), `client_id` (UUID, FK $\rightarrow$ `client`), `status` (VARCHAR: `'DRAFT'`, `'COMPLETED'`), `started_at`, `completed_at` (nullable), `updated_at`.
   - *Restricciones:* Índice único parcial sobre `(client_id) WHERE status = 'DRAFT'` (máximo un borrador abierto por cliente, `BR-02`).
3. **`question` (`src/survey/models.py`):**
   - `question_id` (INT, PK), `text` (VARCHAR, NOT NULL), `weight` (NUMERIC, NOT NULL, $\ge 0$), `display_order` (INT, UNIQUE en catálogo activo), `is_required` (BOOLEAN), `is_active` (BOOLEAN).
   - *Restricciones:* Máximo 10 preguntas activas (`BR-01`).
4. **`question_option` (`src/survey/models.py`):**
   - `id` (INT, PK autoincremental), `question_id` (INT, FK $\rightarrow$ `question.question_id`, `ON DELETE CASCADE`), `option_number` (INT, $> 0$), `text` (VARCHAR, NOT NULL), `value` (NUMERIC, NOT NULL).
   - *Restricciones:* Restricción `UNIQUE (question_id, option_number)`. `value` solo se usa en backend para resolver `answer.option_value`; nunca se expone en `CT-01`.
5. **`answer` (`src/survey/models.py`):**
   - `answer_id` (UUID, PK), `survey_id` (UUID, FK $\rightarrow$ `survey`), `question_id` (INT, FK $\rightarrow$ `question`), `selected_option` (INT, $> 0$), `option_value` (NUMERIC, NOT NULL).
   - *Restricciones:* Restricción `UNIQUE (survey_id, question_id)`.
6. **`financial_profile` (`src/categorization/models.py`):**
   - `profile_id` (UUID, PK), `client_id` (UUID, FK $\rightarrow$ `client`, UNIQUE), `survey_id` (UUID, FK $\rightarrow$ `survey`, NOT NULL), `assigned_category` (VARCHAR: `'CONSERVATIVE'`, `'MODERATE'`, `'AGGRESSIVE'`, `'UNDER_EVALUATION'`), `evaluation_status` (VARCHAR: `'COMPLETED'`, `'ERROR'`), `total_score` (NUMERIC, NULLABLE), `assigned_at` (TIMESTAMP).
   - *Restricciones:* Relación 0..1 por cliente (se actualiza mediante *upsert* por `client_id`, `BR-04`). Si `evaluation_status = 'ERROR'`, entonces `assigned_category = 'UNDER_EVALUATION'` y `total_score IS NULL` (`BR-06`).

### 5.2 Contrato de Interfaz Clave: `evaluateProfile` (`CT-10`)
- **Operación:** `CategorizationService.evaluate_profile(user_id: UUID, survey_id: UUID, answers: list[ScoredAnswerDTO]) -> EvaluationResult`
- **Precondiciones:** Invocada desde `SurveyManager.complete_survey` tras haber persistido la encuesta como `COMPLETED` (`BR-03`). `answers` no está vacía y contiene `question_id`, `option_value` y `weight` ya resueltos por `survey`.
- **Postcondiciones (Éxito):** Calcula puntaje exacto en `ScoringEngine`, aplica `BR-05`, guarda `ProfileEvaluation(survey_id, assigned_category, EvaluationStatus.COMPLETED, total_score)` vía `ProfileRepository.save_category` (`BR-04`) y retorna `EvaluationResult(survey_id, assigned_category, EvaluationStatus.COMPLETED, total_score)`.
- **Manejo de Fallos (Escenario 3 / `ADR-0005`):** Si `answers` está vacía, lanza `InvalidInputError` sin tocar el perfil. Si ocurre cualquier excepción en cálculo o persistencia definitiva, registra log técnico seguro (`log_error`, sin PII ni respuestas), persiste perfil provisional con `ProfileEvaluation(survey_id, UNDER_EVALUATION, EvaluationStatus.ERROR, None)` (`BR-06`) y retorna `EvaluationResult(survey_id, UNDER_EVALUATION, EvaluationStatus.ERROR, None)`. Si también falla la escritura provisional, propaga `EvaluationPersistenceError`.
- **Contratos detallados (`CT-01` a `CT-12`):** Disponibles por operación en `docs/contracts/` (`01-http-start-survey.md` a `12-repo-save-category.md`, aprobados en `v1.2`).

---

## 6. Hoja de Ruta y Checklist de Ejecución (`ADR-0002`)

### [x] Etapa Previa: Ingeniería de Requerimientos, Diseño, ADRs y Contratos (100% Completada)
- [x] Especificación de requerimiento Capstone `REQ-01` (User Story, Criterios Gherkin, Caso de Uso y Diagrama de Flujo).
- [x] **Bitácora `2026-11-12` (Bloque 1 — `REQ-01`):** Alineación integral de `docs/req/REQ-01.md` con `02_Interaction_and_Data_Design.md` y `docs/code_style.md`, y rediseño atómico de las reglas de negocio (`BR-01` a `BR-06`) ordenadas según el ciclo de vida del caso de uso.
- [x] **Bitácora `2026-11-12` (Bloque 2 — Diseños y Naming):** Sincronización de `01_Architectural_and_Detailed_Design.md` (`v1.1`), `02_Interaction_and_Data_Design.md`, `adr-0002.md` (renombrado desde `adr_0002.md`), `code_style.md`, `estructura_repositorio.md` y `project_status.md` con `BR-01`..`BR-06`, `saveAnswer`/`save_answer`, `SurveyStatus` `{DRAFT, COMPLETED}`, excepciones unificadas y tablas PostgreSQL en `snake_case`. Clarificación de `CategorizationService` con estereotipo `<<external>>` en el Diagrama B y estandarización del encabezado de trazabilidad a `Scenario / Rule / Constraint`.
- [x] **Bitácora `2026-11-12` (Bloque 3 — Infraestructura, ADRs y Contratos):** Alineación de infraestructura con el servidor PostgreSQL externo del curso (`g1-team-5-db`), contenedores `docker-compose.yml`/`Dockerfile` exclusivos para backend y frontend en la VM `CentOS Stream 10` (`/opt/projects-g1/team-5`), inclusión del saneamiento previo de tablas residuales en `g1-team-5-db` antes de Alembic, formalización de `ADR-0003` a `ADR-0006` (y actualización de `ADR-0001`/`ADR-0002`), y reconciliación de `01`, `02` y `code_style.md` con `docs/contracts/` (`CT-01`..`CT-12`).
- [x] `ADR-0001`: Selección del Stack Tecnológico e Infraestructura (`g1-team-5-db` + Docker backend/frontend).
- [x] `ADR-0002`: Estrategia Híbrida (*Walking Skeleton* + *Vertical Slices*).
- [x] `ADR-0003`: Partición modular por dominio (`survey/`, `categorization/`), `ClientModel` transversal en `core/models.py` y propiedad de datos por `client_id`.
- [x] `ADR-0004`: Persistencia unitaria progresiva, bloqueo pesimista (`SELECT ... FOR UPDATE`) e índice único parcial de borrador.
- [x] `ADR-0005`: Tolerancia síncrona a fallos de evaluación (`UNDER_EVALUATION`) sin brokers de mensajería.
- [x] `ADR-0006`: Ocultamiento de existencia (`404` vs. `403`), inyección server-side de `user_id` y logs sin PII.
- [x] `ADR-0007`: Aislamiento de adaptadores API (`httpSurveyApi` activo por defecto vs `mockSurveyApi` opt-in con `VITE_USE_MOCK_API=true`) y cliente `fetch` nativo en frontend.
- [x] `01_Architectural_and_Detailed_Design.md`, `02_Interaction_and_Data_Design.md`, `code_style.md`, `estructura_repositorio.md` y `docs/contracts/` (`CT-01`..`CT-12` `v1.2`).

---

### [x] Fase 0: Walking Skeleton (Completada — Infraestructura VM, Frontend React y Backend FastAPI + Alembic)
*Objetivo: Dejar operativa toda la tubería tecnológica E2E antes de codificar las reglas financieras. Criterio de salida: clonar repo, limpiar la BD externa `g1-team-5-db`, ejecutar migraciones Alembic desde cero, levantar contenedores backend/frontend (`docker-compose.yml`) conectados a `g1-team-5-db` (incluyendo verificación en la VM `CentOS Stream 10`, directorio `/opt/projects-g1/team-5`), ver una petición viajando desde React hasta PostgreSQL y pasar `pytest` en verde.*

- [x] **Bitácora `2026-11-12` (Bloque 4 — Frontend Walking Skeleton y Base de Encuesta):** Inicialización de `frontend/` (React + Vite + TypeScript `strict`), ESLint (`no-explicit-any`, máx. 100 caracteres), Prettier, cliente HTTP (`src/api/httpClient.ts`), banner de conectividad (`/api/health` vs `VITE_USE_MOCK_API`), flujo completo de encuesta sobre contratos `CT-01`, `CT-06` y `CT-09` con adaptador mock aislado (`ADR-0007`) y suite Vitest en verde.
- [x] **Bitácora `2026-11-12` (Bloque 5 — Backend Walking Skeleton y Saneamiento de Integración):** Implementación de `backend/` (`src/core/`, `src/survey/`, `src/categorization/`), bloqueo pesimista `with_for_update()` en `save_answer` y `update_status`, alineación de `QuestionOptionDTO` (`{ selectedOption, label }`) con el frontend React, migración Alembic inicial de 6 tablas (`question_option` incluida) con semilla de Fase 0, y reorganización de pruebas en `backend/tests/survey/` y `backend/tests/categorization/`.
- [x] **Bitácora `2026-11-12` (Bloque 6 — Reconciliación 1:1 Código $\leftrightarrow$ Documentación y Ajustes de Producción VM):** Desacoplamiento total de `src/core/` eliminando `core/dependencies.py` y definiendo constructores `Depends` por módulo (`get_categorization_service` en `categorization/service.py` y `get_survey_manager` en `survey/service.py`), traslado de `ClientModel` a `src/core/models.py` (`ADR-0003`), eliminación de `database_url` por defecto en `src/core/config.py` (fail-fast sin `DATABASE_URL`), calibración y marcado explícito de datos provisionales de Fase 0 en `seed_phase0.py` y `mockSurveyApi.ts` (`65.00` $\rightarrow$ `MODERATE`), activación de modo HTTP real por defecto en frontend (`VITE_USE_MOCK_API=false`) con token provisional `dev-user-1` en builds de producción (`CT-02`), pruebas de índice parcial `DRAFT`, precisión `Decimal` y `FOR UPDATE` en `pytest` (16/16 en verde) y `Vitest` (20/20 en verde), y sincronización 1:1 de todos los documentos y diagramas.
- [x] **1. Saneamiento de BD Externa (`g1-team-5-db`) e Infraestructura Docker:**
  - [x] **Prerrequisito obligatorio antes de Alembic** (realizado el 2026-11-13: `g1-team-5-db` quedó sin tablas): Vaciar/limpiar las tablas residuales y `alembic_version` actualmente alojadas en el servidor PostgreSQL externo del curso (`g1-team-5-db`) provenientes de migraciones revertidas en `main`, para ejecutar Alembic desde cero sin conflictos de esquema.
  - [x] Crear `.env.example` (con `DATABASE_URL` apuntando a `g1-team-5-db`, sin credenciales reales) y `.gitignore` para Python, Node y entornos locales.
  - [x] Crear `backend/Dockerfile`, `frontend/Dockerfile` y `docker-compose.yml` en la raíz **exclusivamente** para el backend (FastAPI) y el frontend (React/Vite), permitiendo desarrollo reproducible y despliegue en la VM del curso (`CentOS Stream 10`, directorio `/opt/projects-g1/team-5`) contra `g1-team-5-db`.
- [x] **2. Esqueleto de Backend (`backend/`):**
  - [x] Configurar `backend/pyproject.toml` (dependencias: `fastapi`, `uvicorn`, `sqlalchemy`, `psycopg`, `alembic`, `pydantic`, `pydantic-settings`; dev: `pytest`, `ruff`, `mypy`, `httpx`).
  - [x] Implementar `src/core/config.py` (`database_url` obligatorio), `src/core/database.py`, `src/core/models.py` (`ClientModel`), `src/core/exceptions.py`, `src/core/schemas.py` (`CamelCaseSchema`) y `src/core/auth_deps.py` (dependencia de `user_id` con regla provisional de Fase 0).
  - [x] Configurar Alembic (`alembic/`) y generar la migración inicial sobre `g1-team-5-db` limpia con las 6 tablas del modelo ER (`client`, `survey`, `question`, `question_option`, `answer`, `financial_profile`) y semilla inicial de Fase 0 (`scripts/seed_phase0.py`).
  - [x] Crear estructura modular en `src/survey/` y `src/categorization/` junto con `GET /api/health` y los endpoints `CT-01`, `CT-06` y `CT-09` en `src/main.py`.
- [x] **3. Contrato OpenAPI y Esqueleto de Frontend (`frontend/`):**
  - [x] Inicializar aplicación React + Vite + TypeScript en `frontend/` con cliente HTTP (`httpClient.ts`), indicador `/api/health` y base de encuesta (`CT-01`, `CT-06`, `CT-09`) con adaptador HTTP real activo por defecto (`VITE_USE_MOCK_API=false`) y pruebas Vitest en verde (20/20).
  - [x] Configurar script `generate:api` (`openapi-typescript`) en `package.json` para exportar esquemas de FastAPI a `frontend/src/api/generated/`.
  - [x] Conectar pantalla base en React consumiendo el backend real (`VITE_USE_MOCK_API=false`) y ejecutar suite `pytest` en verde (16/16).

---

### [x] Fase 1: Vertical Slice 1 — Camino Feliz (`REQ-01` Escenario 1 + `BR-01`, `BR-03`, `BR-04`, `BR-05`)
- [x] Semilla/carga de catálogo de hasta 10 preguntas parametrizadas (`question`, `question_option`) con pesos `Decimal` (`BR-01`).
- [x] Implementación de `ScoringEngine.calculate_score` y `ScoringEngine.determine_category` (aplicando `BR-05` en umbrales exactos).
- [x] Implementación de `SurveyManager.start_survey` y `SurveyManager.complete_survey` transicionando a `COMPLETED` (`BR-03`), construyendo `list[ScoredAnswerDTO]` e invocando `CategorizationService.evaluate_profile`.
- [x] Implementación de `ProfileRepository.save_category` (upsert sobre `financial_profile` con `ProfileEvaluation`, `BR-04`).
- [x] Construcción de vistas en React para responder cuestionario completo y visualizar pantalla de confirmación con categoría asignada y resumen derivado del plan.
- [x] Pruebas unitarias de `ScoringEngine` (casos de borde `BR-05`) y prueba de integración E2E del flujo principal.

---

### [x] Fase 2: Vertical Slice 2 — Resiliencia y Categoría Provisional (`REQ-01` Escenario 3 + `BR-06`)
- [x] Implementación del bloque `try/except` en `CategorizationService.evaluate_profile` con logging seguro (`log_error`, sin PII, respuestas ni puntajes).
- [x] Guardado de contingencia en `financial_profile` con `assigned_category = 'UNDER_EVALUATION'`, `evaluation_status = 'ERROR'` y `total_score = None` (`BR-06`), propagando `EvaluationPersistenceError` ante fallo doble.
- [x] Adaptación de la vista de resultados en React para mostrar aviso de falla temporal con categoría provisional "En Evaluación" y acceso habilitado al panel principal (sin pantalla de error 500).
- [x] Pruebas automatizadas inyectando fallos simulados en motor/persistencia para verificar el retorno de `EvaluationResult` en estado `ERROR`.

---

### [x] Fase 3: Vertical Slice 3 — Abandono y Reanudación de Borrador (`REQ-01` Escenario 2 + `BR-02`, `BR-03`)
- [x] Implementación de `SurveyManager.save_answer` para guardado progresivo unitario, garantizando que una encuesta `COMPLETED` rechace modificaciones (`InvalidStateError`, `BR-03`) bajo bloqueo pesimista (`ADR-0004`).
- [x] Implementación de `SurveyRepository.find_draft_by_user_id` y `SurveyManager.resume_survey` (`BR-02`), delegando a la `Web App` el cálculo de la primera `question` obligatoria sin respuesta en `answer`.
- [x] Integración en React para guardado progresivo de respuestas y detección automática de borrador al reingresar, ubicando al usuario en la primera pregunta obligatoria pendiente.
- [x] Pruebas de integración verificando guardado progresivo, reanudación exacta e inmutabilidad de encuestas cerradas.

---

### [x] Consolidación Final — Entrega 2 (`2026-12-10`)
- [x] **Bitácora `2026-12-10` (Consolidación Entrega 2 — PRs `#36`, `#38`–`#45`):** Integración completa en `main` de la persistencia progresiva de respuestas (`PR #42`), ciclo de vida del catálogo/encuesta (`PR #43`), persistencia de perfil financiero (`PR #44`), consulta de borrador con aislamiento por propietario (`PR #41`), verificación de conexión, migración y restricciones en PostgreSQL (`PR #40`), exposición y presentación de resultado provisional `UNDER_EVALUATION` y manejo `503` (`PR #36`, `PR #39`), guardado y reanudación en interfaz React (`PR #38`), y verificación E2E y de privacidad (`PR #45`). Exportación del contrato OpenAPI en `docs/api/openapi.json` y sincronización documental final (`README.md`, `.env.example`, `docs/estructura_repositorio.md`, `docs/project_status.md`).

---

## 7. Preguntas Abiertas y Supuestos Registrados en Diseño

1. **Valores numéricos exactos de los umbrales de categoría (Calibración provisional en Fase 0):** `REQ-01` y `BR-05` especifican el comportamiento de desempate en el umbral, pero los valores definitivos de corte entre `CONSERVATIVE`, `MODERATE` y `AGGRESSIVE` dependen de definición de producto/finanzas. En Fase 0 (`ScoringEngine`, `backend/scripts/seed_phase0.py` y `frontend/src/features/survey/api/mockSurveyApi.ts`) se parametrizan explícitamente umbrales provisionales (`50.00` y `80.00`) y opciones calibradas para que responder opciones intermedias produzca `65.00` (`MODERATE`).
2. **Catálogo de opciones por pregunta (`selected_option`) — Resuelto (2026-11-12):** Formalizado en `02` §2.2 mediante la tabla `question_option (id, question_id, option_number, text, value)`. `CT-01` expone `{ selectedOption, label }` (ocultando `value`) y `CT-06` valida `selectedOption` contra `question_option.option_number` para resolver `answer.option_value`.
3. **Fallo doble en persistencia provisional y recuperación HTTP:** Si en el Escenario 3 también falla la escritura de `UNDER_EVALUATION` en la BD, no se introduce cola de mensajería (`ADR-0001`, `ADR-0005`). El mapeo HTTP en `CT-09` responde `503 Service Unavailable` para `EvaluationPersistenceError`, quedando pendiente para futuras iteraciones el contrato HTTP de consulta directa del perfil (`CategorizationRouter` / `ProfileRepository.find_by_user_id`) si se pierde la respuesta HTTP de `completeSurvey`.
4. **Autenticación y Resumen del Plan:** El módulo de login/registro no hace parte del alcance de diseño detallado de `REQ-01` (se asume `user_id` provisto por `Depends(get_current_user)` según `ADR-0006` y regla provisional de Fase 0 en `CT-02` con `ClientModel` en `src/core/models.py`), y el resumen del plan en el paso 6 es una vista derivada de la categoría asignada, no un módulo de persistencia independiente.