# BEM-OSM Patcher (Internal) — Product Brief

## 1) Goal

Build an internal wizard-style app that takes a **geometry-only OSM** (from Pollination) and applies **step-by-step scripts** to produce a simulation-ready OSM:

- HVAC (via user-defined protocol input)
- Operating schedules (from real operation data)
- Internal loads (ASHRAE-based)
- Sizing parameters
- QA checks + step outputs

**OpenStudio version:** 3.9  
**Deployment:** internal-only

## 2) Core Concept

- Each step: `Load OSM → Apply Step Script → Validate → Save OSM + JSON report`
- HVAC is defined by a simple DSL (“BEM-Protocol”) similar to Measure arguments:
    - user inputs rules, the engine parses/validates/compiles them, then modifies the OSM.

## 3) MVP Scope (First Demo)

### Steps (minimal but end-to-end)

1. **Naming Rules**
    - enforce naming convention (rules stored in machine-readable config; Markdown is documentation only)
2. **Thermostat / Setpoints**
    - create & assign dual setpoint thermostats to zones
3. **BEM-Protocol Parser (Preview-only)**
    - parse input lines and show “which zones will get which system” (no HVAC build yet)
4. **Step Report**
    - export `step_report.json` with applied args, created/modified counts, errors/warnings

**Success criteria:** a user can load an OSM, run steps, and get a saved updated OSM per step with clear validation feedback.

## 4) HVAC Standard (Template Strategy)

Define company “HVAC templates” as two layers:

- **Topology templates** (what objects/loops exist and how they connect)
    - e.g., VAV + CHW/HW, FCU + CHW/HW, NONE
- **Parameter defaults** (setpoints, efficiencies, sizing defaults, control flags)
    - exposed as overridable inputs

Store templates in **YAML/JSON** (versioned). Generate human docs from these files.

### v1 Templates (must-have)

- `VAV_CHW_HW`
- `FCU_CHW_HW` (or DX option)
- `NONE`

## 5) BEM-Protocol (DSL) Draft

One line = one rule.

**Format**
`(ZoneMask) > Terminal > AirLoop >> PlantLoop > HeatSource > HeatRejection`

**Examples**

- `(Office_.*) > VAV > A_01 >> P_CHW > CH_01 > CT_01`
- `(Restroom_.*) > FCU > A_02 >> P_HW > B_01`
- `(Corridor_.*|Stair_.*) > NONE`

**Validation rules (minimum)**

- zero zone match → ERROR
- duplicate matches → WARNING + apply priority policy

**Priority policy (decision required)**

- [ ] top-to-bottom wins
- [ ] most specific wins
- [ ] explicit `priority=` supported

## 6) UI (Target Layout)

Right panel tabs:

- Geometry / HVAC / Schedules / Loads / Sizing / QA

HVAC tab:

- Protocol help box + examples
- Multiline input editor
- Apply button
- Validation output (errors/warnings)
- Code reference table (terminal/system codes)

## 7) Outputs

Per step:

- `StepXX_<name>.osm`
- `StepXX_<name>.json` (report)

Project-level:

- `project_manifest.json` (all steps, inputs, versions)

## 8) Development Plan (Phased)

### Phase 1 — Engine Skeleton

- step runner (load/apply/save) + JSON reporting
- implement Naming + Thermostat steps

### Phase 2 — UI Skeleton

- file load/save, step execution, report viewer
- HVAC tab with protocol editor

### Phase 3 — DSL + Validation

- parser + validation + “apply preview”
- priority policy implemented

### Phase 4 — HVAC v1

- build templates for VAV/FCU/NONE
- connect to plant loops + add required setpoints

### Phase 5 — Schedules + Loads + Sizing + QA

- operating schedules from data
- ASHRAE loads via SpaceType library
- sizing defaults
- QA checks (missing thermostats, missing setpoints, loop issues)

## 9) Open Decisions

- DSL priority policy
- Plant loops: per-floor vs building-shared
- Operating schedule input format: CSV vs JSON
- Packaging/update method for internal deployment
