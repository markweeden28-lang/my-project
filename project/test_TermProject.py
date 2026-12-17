"""Automated unit and integration test suite for MedTrack 300.

Run with:
    pytest -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from hospital_system import HospitalSystem
from models import (
    TOTAL_FACILITY_BEDS,
    WARD_CONFIG,
    Ailment,
    BedUnavailableError,
    IllnessAilment,
    InjuryAilment,
    InsuranceInfo,
    InvalidAdmissionDataError,
    OtherConditionAilment,
    Patient,
    RecordNotFoundError,
    TreatmentPlan,
    VitalSigns,
)
from reports import (
    export_census_csv,
    export_executive_summary_txt,
    export_insurance_billing_csv,
)
from sample_data import populate_sample_hospital_data
from TermProject import (
    QuitAndReturnSignal,
    SaveAndReturnSignal,
    admit_new_patient,
    manage_bed_turnover,
    read_hotkey_input,
    validate_date_input,
    validate_positive_float,
    validate_positive_int,
)


def _make_sample_patient(mrn: str = "MRN-10001", dob: str = "1985-04-12") -> Patient:
    return Patient(
        patient_id=mrn,
        full_name="Jordan Taylor",
        date_of_birth=dob,
        sex="Female",
        blood_type="O+",
        phone="555-222-3333",
        allergies=["Penicillin"],
    )


def _make_sample_vitals(abnormal: bool = False) -> VitalSigns:
    if abnormal:
        return VitalSigns(82, 50, 128, 102.4, 28, 88)
    return VitalSigns(120, 78, 76, 98.6, 16, 99)


def _make_sample_treatment() -> TreatmentPlan:
    return TreatmentPlan(
        treatment_needed="IV Medications & Antibiotics",
        treatment_details="Broad-spectrum IV antibiotics and hydration",
        attending_physician="Dr. Elena Vance, MD",
        estimated_los_days=3,
        medications_ordered=["Ceftriaxone IV"],
        diagnostic_tests=["CBC", "BMP"],
    )


# =============================================================================
# 1. Facility Configuration & Top-Level Validation Tests
# =============================================================================

def test_facility_has_exact_300_beds(tmp_path: Path) -> None:
    hospital = HospitalSystem(data_file=tmp_path / "hospital.json")
    assert len(hospital.beds) == TOTAL_FACILITY_BEDS == 300
    assert sum(int(cfg["beds"]) for cfg in WARD_CONFIG.values()) == 300
    assert len(hospital.get_available_beds()) == 300


def test_top_level_validation_functions() -> None:
    assert validate_date_input("1990-05-20") == "1990-05-20"
    with pytest.raises(InvalidAdmissionDataError):
        validate_date_input("20-05-1990")
    with pytest.raises(InvalidAdmissionDataError):
        validate_date_input("2099-01-01")

    assert validate_positive_float("$1,250.50", "Deductible") == 1250.50
    with pytest.raises(InvalidAdmissionDataError):
        validate_positive_float("-10", "Copay")
    with pytest.raises(InvalidAdmissionDataError):
        validate_positive_float("0", "Amount", allow_zero=False)

    assert validate_positive_int("3", "Triage", 1, 5) == 3
    with pytest.raises(InvalidAdmissionDataError):
        validate_positive_int("9", "Triage", 1, 5)


# =============================================================================
# 2. OOP Polymorphism, Insurance Billing & Clinical Alerts Tests
# =============================================================================

def test_polymorphic_ailment_hierarchy_and_roundtrip() -> None:
    injury = InjuryAilment(
        injury_type="Fracture / Orthopedic",
        body_site="Right Femur",
        mechanism="Fall from ladder",
        severity="Severe",
        chief_complaint="Leg pain and deformity",
        primary_diagnosis="Closed Right Femur Fracture",
        icd10_code="S72.301A",
    )
    illness = IllnessAilment(
        illness_type="Infectious / Viral / Bacterial",
        onset_type="Acute",
        is_contagious=True,
        isolation_precaution="Airborne",
        chief_complaint="Fever and cough",
        primary_diagnosis="Active Pulmonary Tuberculosis",
        icd10_code="A15.0",
    )
    maternity = OtherConditionAilment(
        condition_type="Labor & Delivery",
        requires_monitoring=True,
        chief_complaint="Active contractions",
        primary_diagnosis="Full-Term Labor",
        icd10_code="O80",
    )

    assert isinstance(injury, Ailment)
    assert isinstance(illness, Ailment)
    assert isinstance(maternity, Ailment)

    assert injury.recommend_ward(patient_age=40, triage_acuity=3) == "ORTHO"
    assert illness.requires_isolation is True
    assert illness.recommend_ward(patient_age=50, triage_acuity=1) == "ICU"
    assert maternity.recommend_ward(patient_age=29, triage_acuity=3) == "MATERNITY"

    # Factory round-trip serialization
    for obj in (injury, illness, maternity):
        rebuilt = Ailment.from_dict(obj.to_dict())
        assert type(rebuilt) is type(obj)
        assert rebuilt.subtype == obj.subtype
        assert rebuilt.primary_diagnosis == obj.primary_diagnosis


def test_insurance_validation_and_billing_estimates() -> None:
    insured = InsuranceInfo(
        has_insurance=True,
        insurance_type="Private / Commercial PPO",
        provider_name="BlueCross",
        policy_number="POL-123",
        copay_amount=250.0,
        deductible_remaining=1000.0,
    )
    # Gross $10,000 -> $1,000 deductible + 20% of $9,000 ($1,800) + $250 copay = $3,050
    assert insured.estimate_patient_responsibility(10000.0) == 3050.0

    uninsured = InsuranceInfo(
        has_insurance=False,
        insurance_type="Uninsured / Self-Pay",
    )
    assert uninsured.estimate_patient_responsibility(10000.0) == 10000.0

    charity = InsuranceInfo(
        has_insurance=False,
        insurance_type="Charity Care / Financial Assistance",
    )
    assert charity.estimate_patient_responsibility(10000.0) == 3000.0

    # Mismatched insured flag and type must raise InvalidAdmissionDataError
    with pytest.raises(InvalidAdmissionDataError):
        InsuranceInfo(has_insurance=True, insurance_type="Uninsured / Self-Pay")


def test_vital_signs_abnormal_flags() -> None:
    normal_flags = _make_sample_vitals(abnormal=False).abnormal_flags()
    assert normal_flags == []

    abnormal_flags = _make_sample_vitals(abnormal=True).abnormal_flags()
    assert any("Hypotension" in f for f in abnormal_flags)
    assert any("Tachycardia" in f for f in abnormal_flags)
    assert any("Fever" in f for f in abnormal_flags)
    assert any("Hypoxia" in f for f in abnormal_flags)


# =============================================================================
# 3. Full Admission Lifecycle: Admit, Isolation, Transfer, Discharge, EVS
# =============================================================================

def test_admission_transfer_discharge_and_bed_turnover(tmp_path: Path) -> None:
    hospital = HospitalSystem(data_file=tmp_path / "hospital.json")
    patient = _make_sample_patient("MRN-50001")
    insurance = InsuranceInfo(
        has_insurance=True,
        insurance_type="Medicare",
        provider_name="CMS Medicare",
        policy_number="MED-001",
    )
    illness = IllnessAilment(
        illness_type="Infectious / Viral / Bacterial",
        onset_type="Acute",
        is_contagious=True,
        isolation_precaution="Droplet",
        chief_complaint="Fever and pneumonia",
        primary_diagnosis="Bacterial Pneumonia",
        icd10_code="J18.9",
    )

    rec = hospital.admit_patient(
        patient=patient,
        insurance=insurance,
        ailment=illness,
        vitals=_make_sample_vitals(abnormal=True),
        treatment=_make_sample_treatment(),
        triage_acuity=2,
        admission_source="Emergency Department",
    )
    initial_bed = hospital.get_bed(rec.bed_id)
    assert initial_bed.status == "Occupied"
    assert initial_bed.isolation_capable is True

    # Duplicate active admission for same MRN must be rejected
    with pytest.raises(InvalidAdmissionDataError):
        hospital.admit_patient(
            patient=patient,
            insurance=insurance,
            ailment=illness,
            vitals=_make_sample_vitals(),
            treatment=_make_sample_treatment(),
            triage_acuity=3,
        )

    # Transfer patient from initial ward to ICU
    old_bed_id = rec.bed_id
    hospital.transfer_patient(
        admission_id=rec.admission_id,
        target_ward="ICU",
        reason="Escalating oxygen requirements",
    )
    assert hospital.get_bed(old_bed_id).status == "Cleaning/Turnover"
    assert rec.ward_code == "ICU"
    assert hospital.get_bed(rec.bed_id).status == "Occupied"

    # Cannot mark an occupied bed as Maintenance
    with pytest.raises(BedUnavailableError):
        hospital.set_bed_status(rec.bed_id, "Maintenance")

    # Discharge patient
    icu_bed_id = rec.bed_id
    hospital.discharge_patient(
        admission_id=rec.admission_id,
        disposition="Home (Self-Care)",
        discharge_summary="Recovered and stable.",
    )
    assert rec.status == "Discharged"
    assert hospital.get_bed(icu_bed_id).status == "Cleaning/Turnover"

    # EVS clears cleaning beds back to Available
    cleared = hospital.clear_all_cleaning_beds()
    assert old_bed_id in cleared
    assert icu_bed_id in cleared
    assert len(hospital.get_available_beds()) == 300


def test_record_not_found_error(tmp_path: Path) -> None:
    hospital = HospitalSystem(data_file=tmp_path / "hospital.json")
    with pytest.raises(RecordNotFoundError):
        hospital.get_admission("ADM-9999-9999")
    with pytest.raises(RecordNotFoundError):
        hospital.get_bed("FAKE-999")


# =============================================================================
# 4. File Persistence, Corrupt-File Recovery, Sample Data & Exports
# =============================================================================

def test_json_persistence_and_corrupt_file_recovery(tmp_path: Path) -> None:
    data_path = tmp_path / "hospital_data.json"
    hospital = HospitalSystem(data_file=data_path)
    counts = populate_sample_hospital_data(hospital, seed=42)
    assert counts["active_admissions"] == 212
    assert counts["historical_discharges"] == 28

    hospital.save_to_file()
    assert data_path.exists()

    # Load into a fresh HospitalSystem instance
    reloaded = HospitalSystem(data_file=data_path)
    ok, msg = reloaded.load_from_file()
    assert ok is True
    assert len(reloaded.beds) == 300
    assert len(reloaded.admissions) == 240

    # Corrupt the JSON file and verify graceful recovery + backup creation
    data_path.write_text("{corrupt json content!!!", encoding="utf-8")
    recovered = HospitalSystem(data_file=data_path)
    ok_corrupt, corrupt_msg = recovered.load_from_file()
    assert ok_corrupt is False
    assert "Corrupt data file detected" in corrupt_msg
    assert len(recovered.beds) == 300
    assert len(recovered.admissions) == 0
    backups = list(tmp_path.glob("hospital_data_corrupt_*.json"))
    assert len(backups) == 1


def test_csv_import_and_report_exports(tmp_path: Path) -> None:
    hospital = HospitalSystem(data_file=tmp_path / "hospital.json")
    sample_csv = Path(__file__).resolve().parent / "exports" / "sample_import.csv"
    imported, errors = hospital.import_admissions_from_csv(sample_csv)
    assert imported == 3
    assert errors == []

    census_csv = export_census_csv(hospital, tmp_path / "census.csv")
    billing_csv = export_insurance_billing_csv(hospital, tmp_path / "billing.csv")
    summary_txt = export_executive_summary_txt(hospital, tmp_path / "summary.txt")

    assert census_csv.exists() and census_csv.stat().st_size > 200
    assert billing_csv.exists() and billing_csv.stat().st_size > 200
    assert summary_txt.exists() and "300-BED CAPACITY OVERVIEW" in summary_txt.read_text(encoding="utf-8")


# =============================================================================
# 5. Submenu Hotkeys (F1 Save & Return, F3 Quit & Discard) & Snapshot Rollback
# =============================================================================

def test_hotkey_input_signals(monkeypatch: pytest.MonkeyPatch) -> None:
    for token in ("F1", "f1", "F-1"):
        monkeypatch.setattr("builtins.input", lambda _prompt="", t=token: t)
        with pytest.raises(SaveAndReturnSignal):
            read_hotkey_input("Prompt")

    for token in ("F3", "f3", "F-3"):
        monkeypatch.setattr("builtins.input", lambda _prompt="", t=token: t)
        with pytest.raises(QuitAndReturnSignal):
            read_hotkey_input("Prompt")


def test_admit_submenu_f1_save_and_f3_discard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hospital = HospitalSystem(data_file=tmp_path / "hospital.json")
    hospital.save_to_file()

    # 1. Press F3 mid-admission -> must discard draft and leave 300 beds available
    inputs_f3 = iter(["MRN-70001", "Cancel Test Patient", "F3"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs_f3))
    result_f3 = admit_new_patient(hospital)
    assert result_f3 is None
    assert len(hospital.admissions) == 0
    assert len(hospital.get_available_beds()) == 300

    # 2. Press F1 mid-admission (after name + DOB) -> must commit draft & save to disk
    inputs_f1 = iter(["MRN-70002", "Quick Save Patient", "1990-02-14", "F1"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs_f1))
    result_f1 = admit_new_patient(hospital)
    assert result_f1 is not None
    assert result_f1.patient.full_name == "Quick Save Patient"
    assert len(hospital.admissions) == 1
    assert len(hospital.get_available_beds()) == 299

    # Verify it persisted to disk
    reloaded = HospitalSystem(data_file=tmp_path / "hospital.json")
    ok, _ = reloaded.load_from_file()
    assert ok is True
    assert len(reloaded.admissions) == 1


def test_bed_turnover_submenu_f3_rollback_and_f1_save(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hospital = HospitalSystem(data_file=tmp_path / "hospital.json")
    hospital.set_bed_status("ED-001", "Cleaning/Turnover")
    hospital.save_to_file()

    # Stage clearing all cleaning beds, then press F3 -> must roll back ED-001 to Cleaning/Turnover
    inputs_discard = iter(["1", "F3"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs_discard))
    manage_bed_turnover(hospital)
    assert hospital.get_bed("ED-001").status == "Cleaning/Turnover"

    # Stage clearing all cleaning beds, then press F1 -> must save ED-001 as Available
    inputs_save = iter(["1", "F1"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs_save))
    manage_bed_turnover(hospital)
    assert hospital.get_bed("ED-001").status == "Available"

