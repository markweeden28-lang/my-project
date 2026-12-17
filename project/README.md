# MedTrack 300: Hospital Admission & 300-Bed Facility Management System
#### Video Demo: https://youtu.be/LZuFefmgaSA
#### Description:

**MedTrack 300** is a comprehensive Python hospital admission, clinical intake, insurance verification, and bed management system engineered for a **300-bed acute-care medical facility** (*Metro General Medical Center*). Managing a mid-sized hospital requires coordinating clinical acuity, specialized ward capacities, infection-control isolation precautions, payer verification, treatment orders, bed turnover, and financial reporting simultaneously. MedTrack 300 models this complete operational lifecycle through an interactive, color-coded terminal interface backed by an object-oriented Python architecture, persistent JSON storage, CSV data import/export, and Matplotlib visual analytics dashboards.

### What the Project Does

MedTrack 300 enforces an exact **300-bed licensed facility capacity** distributed realistically across eight specialized hospital departments:

| Ward Code | Hospital Department | Licensed Beds | Isolation-Capable Beds | Daily Ward Rate |
| :--- | :--- | :---: | :---: | :---: |
| `ED` | Emergency Department / Observation | 30 | 6 | $2,400.00 |
| `ICU` | Intensive Care Unit (ICU) | 30 | 12 | $4,850.00 |
| `MEDSURG` | Medical-Surgical | 110 | 16 | $1,650.00 |
| `CARDIO` | Cardiology / Telemetry | 35 | 4 | $2,900.00 |
| `ORTHO` | Orthopedics & Trauma | 35 | 4 | $2,250.00 |
| `PEDS` | Pediatrics | 30 | 8 | $1,950.00 |
| `MATERNITY` | Maternity / OB-GYN | 20 | 2 | $2,100.00 |
| `BEHAV` | Behavioral Health | 10 | 2 | $1,750.00 |
| **Total** | **All Facility Wards** | **300** | **54** | — |

Key capabilities built into the application include:

1. **Live 300-Bed Capacity Dashboard**: Displays real-time occupancy counts, percentages, color-coded visual utilization bars, isolation-capable bed availability, Environmental Services (EVS) cleaning queues, maintenance flags, and automated facility capacity alerts (Normal Operations, High Capacity Warning at 85%+, and Critical Diversion Alert at 95%+).
2. **End-to-End Patient Admission Intake**: Guides staff through five structured stages:
   - **Demographics & Safety**: Medical Record Number (MRN), full name, date of birth (with automatic age calculation), sex, blood type, contact information, emergency contact, known drug allergies, and chronic conditions.
   - **Insurance & Financial Coverage**: Tracks whether the patient is **Insured** or **Uninsured**, payer type (Private PPO/HMO, Medicare, Medicaid, TRICARE/VA, Workers' Compensation, Auto/Liability, Uninsured/Self-Pay, Charity Care/Financial Assistance, Pending Medicaid Enrollment), carrier/provider name, policy and group numbers, copay, remaining deductible, and pre-authorization status.
   - **Polymorphic Ailment Classification (Injury vs. Illness vs. Maternity/Surgical/Behavioral)**: Captures specific injury types (Fracture, Laceration, Blunt Trauma/Concussion, Burn, Motor Vehicle Accident, Fall/Head Injury, Crush, Sports Injury) along with body site, mechanism, and severity; OR specific illness types (Infectious, Cardiovascular, Respiratory, Neurological/Stroke, Gastrointestinal, Endocrine/Metabolic, Oncology, Renal, Autoimmune) along with onset classification, contagious status, and isolation precautions (Contact, Droplet, Airborne); OR Maternity/Elective Surgery/Behavioral admissions, plus chief complaint, primary diagnosis, ICD-10 code, and ESI 1–5 triage acuity.
   - **Admission Vital Signs & Alerts**: Records blood pressure, heart rate, temperature, respiratory rate, and SpO2, automatically validating physiological bounds and flagging clinical alerts (Hypotension, Hypertensive Crisis, Bradycardia/Tachycardia, Fever/Hypothermia, Abnormal RR, and Hypoxia).
   - **Treatment Plan & Smart Bed Placement**: Records the primary treatment needed, detailed orders, medications, diagnostic tests, diet order, code status, attending physician, and estimated length of stay (LOS). The system automatically recommends the best clinical ward and an appropriate bed (prioritizing isolation-capable rooms for contagious patients and overflow routing when a ward is full).
3. **Patient Chart Management, Transfers & Discharges**: Staff can inspect any active or historical chart, append timestamped progress notes, add medications/tests, update vital signs or pre-authorization status, transfer patients across wards (automatically routing the vacated bed to `Cleaning/Turnover`), and discharge patients with dispositions (`Home`, `Home Health`, `SNF`, `Rehab`, `AMA`, etc.) and itemized estimated gross charges, insurer coverage, and patient out-of-pocket responsibility.
4. **EVS Bed Turnover & Maintenance**: Lets staff clear cleaned beds back to `Available` individually or in batch, and flag unoccupied beds for `Maintenance`.
5. **Multi-Criteria Search, Analytics & Visual Reports**: Supports filtering by keyword, ward, insured vs. uninsured status, specific payer type, ailment category, triage acuity, or isolation status. Exports a complete clinical census CSV, an insurance & billing CSV, a formatted executive text report, a JSON backup, and two publication-quality Matplotlib PNG charts (`ward_occupancy_chart.png` and `clinical_insurance_dashboard.png`), plus supports bulk CSV import of new admissions.
6. **Global `F1` / `F3` Keyboard Navigation Across All Menus**: Mirrors clinical EHR terminal ergonomics by supporting **`F1` (Save & Return to Main Menu)** and **`F3` (Quit & Return / Discard unsaved changes)** on every submenu (and Save & Exit / Quit on the Main Menu). Works with both physical `F1`/`F3` keys on Windows (via `msvcrt`) and typed `F1`/`F-1` or `F3`/`F-3`, backed by in-memory snapshot rollback (`create_snapshot()` / `restore_snapshot()`) so pressing `F3` cleanly cancels any staged edits without corrupting facility data.

---

### Descriptions of Each File in the Project

- **`TermProject.py`**: The primary executable entry point for MedTrack 300. It defines `main()` and thirteen additional top-level functions at the same module indentation level (`validate_date_input`, `validate_positive_float`, `validate_positive_int`, `read_hotkey_input`, `display_bed_board`, `admit_new_patient`, `view_or_update_patient_chart`, `discharge_or_transfer_patient`, `manage_bed_turnover`, `search_and_filter_admissions`, `generate_facility_analytics`, `export_hospital_reports`, and `import_csv_admissions`). It orchestrates the Rich-powered interactive CLI menu using Python `match`/`case` dispatch, global `F1`/`F3` Save/Quit hotkey handling, defensive input validation, and graceful `KeyboardInterrupt`/`EOFError` auto-saving.
- **`models.py`**: Contains the facility constants (300-bed ward configuration, clinical enumerations, insurance coverage tables), a custom exception hierarchy (`HospitalError`, `InvalidAdmissionDataError`, `BedUnavailableError`, `RecordNotFoundError`, `PersistenceError`), and all core OOP domain classes (`Patient`, `InsuranceInfo`, `VitalSigns`, abstract base class `Ailment` with subclasses `InjuryAilment`, `IllnessAilment`, and `OtherConditionAilment`, plus `TreatmentPlan`, `Bed`, and `AdmissionRecord`).
- **`hospital_system.py`**: Implements the `HospitalSystem` engine responsible for initializing all 300 beds, generating unique MRN and Admission IDs, executing clinical bed recommendation and overflow routing, managing admissions/transfers/discharges/EVS turnover, performing multi-criteria searches, computing clinical and financial analytics, reading/writing JSON files atomically with corrupt-file backup recovery, and bulk-importing admissions from CSV files.
- **`reports.py`**: Handles file output and visual analytics generation, producing `hospital_census.csv`, `insurance_billing_report.csv`, `facility_summary_report.txt`, and Matplotlib PNG dashboards (`ward_occupancy_chart.png` and `clinical_insurance_dashboard.png`) using the headless `Agg` backend.
- **`sample_data.py`**: A deterministic realistic census generator (`populate_sample_hospital_data`) that populates the 300-bed facility with 212 active inpatients across all 8 wards, 28 historical discharged patients, 12 beds awaiting EVS cleaning, and 4 beds under maintenance—allowing immediate demonstration of realistic hospital operations without manual entry.
- **`exports/sample_import.csv`**: A ready-to-use CSV file containing three sample admissions (insured orthopedic fracture, uninsured contagious respiratory illness, and Medicare cardiac arrhythmia) to demonstrate bulk CSV importing.
- **`test_TermProject.py`**: A `pytest` automated test suite verifying the 300-bed capacity invariant, top-level validators, OOP polymorphism and serialization round-trips, insurance billing calculations, abnormal vital flags, transfer/discharge/EVS bed state transitions, corrupt JSON recovery, CSV import, and report exports.
- **`requirements.txt`**: Lists the third-party Python libraries required by the project (`rich`, `matplotlib`, `pytest`), one per line.
- **`PRESENTATION_SCRIPT.md`**: A structured 5-minute presentation video script and live demo checklist aligned with the course submission guidelines.
- **`intro_slide.html`**: A standalone full-screen HTML opening title slide displaying the project title, presenter name, GitHub username, location, and recording date for the start of the presentation video.
- **`README.md`**: Complete project documentation explaining functionality, file layout, design decisions, and setup instructions.

---

### Justifications for Key Design Decisions

1. **Polymorphic `Ailment` Class Hierarchy (`ABC` + Subclasses)**: Injuries, medical illnesses, and maternity/surgical/behavioral conditions share core clinical fields (chief complaint, primary diagnosis, ICD-10 code) yet require distinct domain attributes (e.g., `body_site` and `mechanism` for injuries versus `is_contagious` and `isolation_precaution` for illnesses) and distinct ward-routing logic. Modeling `Ailment` as an abstract base class with concrete subclasses (`InjuryAilment`, `IllnessAilment`, `OtherConditionAilment`) enforces a clean polymorphic interface (`recommend_ward()`, `clinical_summary()`, `requires_isolation`, `to_dict()`) and avoids fragile monolithic conditional tables.
2. **Separation of Concerns Across Modules**: While `TermProject.py` serves as the single entry point and hosts `main()` plus all top-level workflow and validation functions, isolating data models (`models.py`), bed/admission business rules (`hospital_system.py`), reporting/charts (`reports.py`), and sample generation (`sample_data.py`) makes each component independently testable, readable, and maintainable—mirroring production software engineering practices.
3. **Custom Exception Hierarchy & Defensive Recovery**: Clinical and bed-capacity invariants must never silently corrupt state (for example, assigning two patients to the same bed, setting an occupied bed to maintenance, or accepting impossible vital signs like SpO2 of 150%). Dedicated domain exceptions (`BedUnavailableError`, `InvalidAdmissionDataError`, `RecordNotFoundError`, `PersistenceError`) allow the CLI to display actionable messages and recover cleanly. Likewise, JSON persistence writes to a temporary file before calling `os.replace()` (atomic write) to prevent partial writes, and `load_from_file()` automatically backs up and recovers from corrupted JSON files instead of crashing.
4. **Realistic Bed Lifecycle (`Available` -> `Occupied` -> `Cleaning/Turnover` -> `Available`)**: Real hospitals cannot immediately place a new patient into a bed the second someone is discharged. Transitioning vacated beds into `Cleaning/Turnover` accurately reflects Environmental Services (EVS) workflows and makes the 300-bed capacity board operationally authentic.
5. **Library Selection (`rich`, `matplotlib`, `pytest`)**: `rich` transforms a standard command-line interface into a scannable hospital command center with tables, panels, acuity color badges, and ward occupancy bars without the heavy cross-platform setup of a desktop GUI framework. `matplotlib` (with the non-interactive `Agg` backend) reliably generates executive-ready PNG charts across Windows, macOS, and Linux. `pytest` verifies correctness automatically across edge cases.

---

### Installation & Usage

1. **Install Python 3.10+** (if not already installed) from [python.org](https://www.python.org/downloads/).
2. **Install required libraries**:
   ```bash
   pip install -r requirements.txt
   ```
3. **Run MedTrack 300**:
   ```bash
   python TermProject.py
   ```
   On first launch, press `y` to load the realistic 300-bed sample hospital census (212 active inpatients, 28 historical discharges, 12 cleaning beds, and 4 maintenance beds).
4. **Run the automated test suite**:
   ```bash
   pytest -v
   ```
