"""Core 300-bed hospital admission, bed management, analytics, and persistence engine.

HospitalSystem enforces the 300-bed capacity across 8 specialized hospital wards,
coordinates smart bed assignment (including isolation-capable beds), tracks bed
turnover/maintenance, computes executive analytics, and persists state to JSON
with atomic saves and automatic corrupt-file recovery.
"""

from __future__ import annotations

import csv
import json
import os
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from models import (
    ADMISSION_STATUSES,
    BED_STATUSES,
    DISCHARGE_DISPOSITIONS,
    ILLNESS_TYPES,
    INJURY_TYPES,
    INSURED_TYPES,
    OTHER_CONDITION_TYPES,
    TOTAL_FACILITY_BEDS,
    UNINSURED_TYPES,
    WARD_CONFIG,
    AdmissionRecord,
    Ailment,
    Bed,
    BedUnavailableError,
    HospitalError,
    IllnessAilment,
    InjuryAilment,
    InsuranceInfo,
    InvalidAdmissionDataError,
    OtherConditionAilment,
    Patient,
    PersistenceError,
    RecordNotFoundError,
    TreatmentPlan,
    VitalSigns,
)


class HospitalSystem:
    """Manages a 300-bed hospital facility's beds, admissions, and records."""

    def __init__(
        self,
        facility_name: str = "Metro General Medical Center",
        data_file: Optional[Path] = None,
    ) -> None:
        self.facility_name: str = facility_name
        self.data_file: Path = (
            Path(data_file)
            if data_file is not None
            else Path(__file__).resolve().parent / "data" / "hospital_data.json"
        )
        self.beds: dict[str, Bed] = {}
        self.admissions: dict[str, AdmissionRecord] = {}
        self._next_admission_seq: int = 1
        self._next_mrn_seq: int = 10001
        self._initialize_300_beds()

    # =========================================================================
    # 300-Bed Facility Initialization
    # =========================================================================

    def _initialize_300_beds(self) -> None:
        """Create the complete 300-bed inventory distributed across all 8 wards."""
        self.beds.clear()
        for ward_code, cfg in WARD_CONFIG.items():
            bed_count = int(cfg["beds"])
            iso_count = int(cfg["isolation_beds"])
            prefix = str(cfg["prefix"])
            for index in range(1, bed_count + 1):
                bed_id = f"{prefix}-{index:03d}"
                is_iso = index <= iso_count
                self.beds[bed_id] = Bed(
                    bed_id=bed_id,
                    ward_code=ward_code,
                    isolation_capable=is_iso,
                    status="Available",
                    current_admission_id=None,
                )

        if len(self.beds) != TOTAL_FACILITY_BEDS:
            raise PersistenceError(
                f"Facility bed configuration mismatch: expected {TOTAL_FACILITY_BEDS}, "
                f"initialized {len(self.beds)}."
            )

    def generate_mrn(self) -> str:
        """Generate a unique Medical Record Number (MRN-10001, ...)."""
        existing_mrns = {rec.patient.patient_id for rec in self.admissions.values()}
        while True:
            candidate = f"MRN-{self._next_mrn_seq:05d}"
            self._next_mrn_seq += 1
            if candidate not in existing_mrns:
                return candidate

    def generate_admission_id(self) -> str:
        """Generate a unique Admission ID (ADM-YYYY-0001, ...)."""
        year = datetime.now().year
        while True:
            candidate = f"ADM-{year}-{self._next_admission_seq:04d}"
            self._next_admission_seq += 1
            if candidate not in self.admissions:
                return candidate

    # =========================================================================
    # Bed Lookup, Recommendation & EVS Turnover
    # =========================================================================

    def get_bed(self, bed_id: str) -> Bed:
        """Return a Bed object by ID or raise RecordNotFoundError."""
        key = bed_id.strip().upper()
        if key not in self.beds:
            raise RecordNotFoundError(f"Bed '{bed_id}' does not exist in this 300-bed facility.")
        return self.beds[key]

    def get_available_beds(
        self,
        ward_code: Optional[str] = None,
        require_isolation: bool = False,
    ) -> list[Bed]:
        """Return available beds filtered optionally by ward and isolation capability."""
        available: list[Bed] = []
        for bed in self.beds.values():
            if not bed.is_available:
                continue
            if ward_code and bed.ward_code != ward_code:
                continue
            if require_isolation and not bed.isolation_capable:
                continue
            available.append(bed)
        return sorted(available, key=lambda b: (b.ward_code, b.bed_id))

    def recommend_bed(
        self,
        ailment: Ailment,
        patient_age: int,
        triage_acuity: int,
        preferred_ward: Optional[str] = None,
    ) -> tuple[str, Bed]:
        """Recommend an appropriate ward and available bed based on clinical need.

        Returns a tuple of (recommended_ward_code, selected_bed). If the primary
        recommended ward is full, automatically searches clinically appropriate
        overflow wards before raising BedUnavailableError.
        """
        target_ward = (
            preferred_ward
            if preferred_ward and preferred_ward in WARD_CONFIG
            else ailment.recommend_ward(patient_age, triage_acuity)
        )
        needs_iso = ailment.requires_isolation

        # Build prioritized search order: preferred/recommended ward first, then fallback wards
        fallback_order = [target_ward, "MEDSURG", "ED", "ICU", "CARDIO", "ORTHO", "PEDS", "MATERNITY", "BEHAV"]
        ordered_wards: list[str] = []
        for w in fallback_order:
            if w not in ordered_wards and w in WARD_CONFIG:
                ordered_wards.append(w)

        # Pass 1: Strict match on isolation capability if required
        if needs_iso:
            for w in ordered_wards:
                candidates = self.get_available_beds(ward_code=w, require_isolation=True)
                if candidates:
                    return w, candidates[0]

        # Pass 2: Standard available bed (prefer non-isolation beds when isolation isn't needed)
        for w in ordered_wards:
            candidates = self.get_available_beds(ward_code=w, require_isolation=False)
            if candidates:
                if not needs_iso:
                    non_iso = [b for b in candidates if not b.isolation_capable]
                    if non_iso:
                        return w, non_iso[0]
                return w, candidates[0]

        raise BedUnavailableError(
            "All 300 facility beds are currently occupied, cleaning, or under maintenance."
        )

    def set_bed_status(self, bed_id: str, new_status: str) -> Bed:
        """Update an unoccupied bed's operational status (e.g. Cleaning -> Available)."""
        if new_status not in BED_STATUSES:
            raise InvalidAdmissionDataError(f"Invalid bed status: '{new_status}'.")
        bed = self.get_bed(bed_id)
        if bed.status == "Occupied" or bed.current_admission_id is not None:
            raise BedUnavailableError(
                f"Bed '{bed.bed_id}' is occupied by admission '{bed.current_admission_id}'. "
                "Discharge or transfer the patient before changing bed status."
            )
        if new_status == "Occupied":
            raise InvalidAdmissionDataError(
                "Beds can only be marked Occupied through admit_patient or transfer_patient."
            )
        bed.status = new_status
        return bed

    def clear_all_cleaning_beds(self, ward_code: Optional[str] = None) -> list[str]:
        """Mark all beds in 'Cleaning/Turnover' status as 'Available' (EVS batch turnover)."""
        cleared: list[str] = []
        for bed in self.beds.values():
            if ward_code and bed.ward_code != ward_code:
                continue
            if bed.status == "Cleaning/Turnover" and bed.current_admission_id is None:
                bed.status = "Available"
                cleared.append(bed.bed_id)
        return sorted(cleared)

    # =========================================================================
    # Core Admission Lifecycle: Admit, Lookup, Update, Transfer, Discharge
    # =========================================================================

    def admit_patient(
        self,
        patient: Patient,
        insurance: InsuranceInfo,
        ailment: Ailment,
        vitals: VitalSigns,
        treatment: TreatmentPlan,
        triage_acuity: int,
        admission_source: str = "Emergency Department",
        preferred_ward: Optional[str] = None,
        specific_bed_id: Optional[str] = None,
        admit_timestamp: Optional[str] = None,
    ) -> AdmissionRecord:
        """Admit a patient into an available bed and record their full clinical chart."""
        # Prevent duplicate active admission for the same MRN
        for existing in self.admissions.values():
            if existing.is_active and existing.patient.patient_id == patient.patient_id:
                raise InvalidAdmissionDataError(
                    f"Patient {patient.patient_id} ({patient.full_name}) is already "
                    f"actively admitted in bed {existing.bed_id} ({existing.admission_id})."
                )

        if specific_bed_id:
            bed = self.get_bed(specific_bed_id)
            if not bed.is_available:
                raise BedUnavailableError(
                    f"Requested bed '{bed.bed_id}' is currently '{bed.status}'."
                )
            assigned_ward = bed.ward_code
        else:
            assigned_ward, bed = self.recommend_bed(
                ailment=ailment,
                patient_age=patient.age,
                triage_acuity=triage_acuity,
                preferred_ward=preferred_ward,
            )

        admission_id = self.generate_admission_id()
        record = AdmissionRecord(
            admission_id=admission_id,
            patient=patient,
            insurance=insurance,
            ailment=ailment,
            vitals=vitals,
            treatment=treatment,
            triage_acuity=triage_acuity,
            admission_source=admission_source,
            ward_code=assigned_ward,
            bed_id=bed.bed_id,
            admit_timestamp=admit_timestamp,
            status="Admitted",
        )
        record.add_progress_note(
            author=treatment.attending_physician,
            note=(
                f"Admitted via {admission_source} to {assigned_ward} bed {bed.bed_id}. "
                f"Dx: {ailment.primary_diagnosis}. Plan: {treatment.treatment_needed}."
            ),
        )

        # Occupy bed and store admission
        bed.status = "Occupied"
        bed.current_admission_id = admission_id
        self.admissions[admission_id] = record
        return record

    def get_admission(self, admission_id: str) -> AdmissionRecord:
        """Retrieve an admission record by ID or raise RecordNotFoundError."""
        key = admission_id.strip().upper()
        if key not in self.admissions:
            raise RecordNotFoundError(f"Admission ID '{admission_id}' not found.")
        return self.admissions[key]

    def transfer_patient(
        self,
        admission_id: str,
        target_ward: str,
        target_bed_id: Optional[str] = None,
        reason: str = "Clinical level-of-care change",
        authorized_by: str = "Charge Nurse",
    ) -> AdmissionRecord:
        """Transfer an actively admitted patient to another ward/bed."""
        record = self.get_admission(admission_id)
        if not record.is_active:
            raise InvalidAdmissionDataError(
                f"Cannot transfer admission '{admission_id}' because status is '{record.status}'."
            )
        if target_ward not in WARD_CONFIG:
            raise InvalidAdmissionDataError(f"Unknown target ward '{target_ward}'.")

        if target_bed_id:
            new_bed = self.get_bed(target_bed_id)
            if new_bed.ward_code != target_ward:
                raise InvalidAdmissionDataError(
                    f"Bed '{new_bed.bed_id}' belongs to ward '{new_bed.ward_code}', "
                    f"not '{target_ward}'."
                )
            if not new_bed.is_available:
                raise BedUnavailableError(
                    f"Target bed '{new_bed.bed_id}' is currently '{new_bed.status}'."
                )
        else:
            candidates = self.get_available_beds(
                ward_code=target_ward,
                require_isolation=record.ailment.requires_isolation,
            )
            if not candidates:
                candidates = self.get_available_beds(ward_code=target_ward)
            if not candidates:
                raise BedUnavailableError(
                    f"No available beds in ward '{target_ward}' for transfer."
                )
            new_bed = candidates[0]

        old_bed = self.get_bed(record.bed_id)
        old_ward = record.ward_code

        # Release old bed to EVS cleaning and occupy new bed
        old_bed.status = "Cleaning/Turnover"
        old_bed.current_admission_id = None

        new_bed.status = "Occupied"
        new_bed.current_admission_id = record.admission_id

        record.ward_code = new_bed.ward_code
        record.bed_id = new_bed.bed_id
        record.add_progress_note(
            author=authorized_by,
            note=(
                f"Transferred from {old_ward} ({old_bed.bed_id}) to "
                f"{new_bed.ward_code} ({new_bed.bed_id}). Reason: {reason}."
            ),
        )
        return record

    def discharge_patient(
        self,
        admission_id: str,
        disposition: str = "Home (Self-Care)",
        discharge_summary: str = "",
        final_status: str = "Discharged",
        discharge_timestamp: Optional[str] = None,
    ) -> AdmissionRecord:
        """Discharge an active patient, calculate final stay, and queue bed for cleaning."""
        record = self.get_admission(admission_id)
        if not record.is_active:
            raise InvalidAdmissionDataError(
                f"Admission '{admission_id}' is already closed ({record.status})."
            )
        if final_status not in ADMISSION_STATUSES or final_status == "Admitted":
            raise InvalidAdmissionDataError(
                f"Invalid final discharge status: '{final_status}'."
            )
        if disposition not in DISCHARGE_DISPOSITIONS:
            raise InvalidAdmissionDataError(
                f"Invalid discharge disposition: '{disposition}'."
            )

        bed = self.get_bed(record.bed_id)
        bed.status = "Cleaning/Turnover"
        bed.current_admission_id = None

        record.status = final_status
        record.discharge_disposition = disposition
        record.discharge_summary = (
            discharge_summary.strip() or f"Patient discharged with disposition: {disposition}."
        )
        record.discharge_timestamp = (
            discharge_timestamp or datetime.now().isoformat(timespec="seconds")
        )
        record.add_progress_note(
            author=record.treatment.attending_physician,
            note=(
                f"Closed admission ({final_status}). Disposition: {disposition}. "
                f"Bed {bed.bed_id} queued for EVS cleaning."
            ),
        )
        return record

    # =========================================================================
    # Search, Filtering & Facility Analytics
    # =========================================================================

    def search_admissions(
        self,
        query: str = "",
        ward_code: Optional[str] = None,
        status: Optional[str] = None,
        has_insurance: Optional[bool] = None,
        insurance_type: Optional[str] = None,
        ailment_category: Optional[str] = None,
        ailment_subtype: Optional[str] = None,
        triage_acuity: Optional[int] = None,
        requires_isolation: Optional[bool] = None,
    ) -> list[AdmissionRecord]:
        """Filter admissions using any combination of demographic, clinical, or payer criteria."""
        q = query.strip().lower()
        results: list[AdmissionRecord] = []

        for rec in self.admissions.values():
            if ward_code and rec.ward_code != ward_code:
                continue
            if status and rec.status != status:
                continue
            if has_insurance is not None and rec.insurance.has_insurance != has_insurance:
                continue
            if insurance_type and rec.insurance.insurance_type != insurance_type:
                continue
            if ailment_category and rec.ailment.category != ailment_category:
                continue
            if ailment_subtype and rec.ailment.subtype != ailment_subtype:
                continue
            if triage_acuity is not None and rec.triage_acuity != triage_acuity:
                continue
            if (
                requires_isolation is not None
                and rec.ailment.requires_isolation != requires_isolation
            ):
                continue
            if q:
                haystack = " ".join(
                    [
                        rec.admission_id,
                        rec.patient.patient_id,
                        rec.patient.full_name,
                        rec.bed_id,
                        rec.ward_code,
                        rec.ailment.primary_diagnosis,
                        rec.ailment.chief_complaint,
                        rec.ailment.subtype,
                        rec.insurance.provider_name,
                        rec.insurance.insurance_type,
                        rec.treatment.treatment_needed,
                        rec.treatment.attending_physician,
                    ]
                ).lower()
                if q not in haystack:
                    continue
            results.append(rec)

        return sorted(
            results,
            key=lambda r: (0 if r.is_active else 1, r.triage_acuity, r.admit_timestamp),
        )

    def get_ward_summary(self) -> dict[str, dict[str, Any]]:
        """Return bed capacity and occupancy metrics for every ward."""
        summary: dict[str, dict[str, Any]] = {}
        for ward_code, cfg in WARD_CONFIG.items():
            ward_beds = [b for b in self.beds.values() if b.ward_code == ward_code]
            occupied = sum(1 for b in ward_beds if b.status == "Occupied")
            available = sum(1 for b in ward_beds if b.status == "Available")
            cleaning = sum(1 for b in ward_beds if b.status == "Cleaning/Turnover")
            maintenance = sum(1 for b in ward_beds if b.status == "Maintenance")
            iso_available = sum(
                1 for b in ward_beds if b.is_available and b.isolation_capable
            )
            total = len(ward_beds)
            occ_pct = round((occupied / total) * 100.0, 1) if total else 0.0
            summary[ward_code] = {
                "name": cfg["name"],
                "total": total,
                "occupied": occupied,
                "available": available,
                "cleaning": cleaning,
                "maintenance": maintenance,
                "iso_available": iso_available,
                "occupancy_pct": occ_pct,
                "daily_rate": cfg["daily_rate"],
            }
        return summary

    def compute_analytics(self) -> dict[str, Any]:
        """Compute comprehensive 300-bed operational, clinical, and financial metrics."""
        ward_summary = self.get_ward_summary()
        total_beds = len(self.beds)
        occupied_beds = sum(1 for b in self.beds.values() if b.status == "Occupied")
        available_beds = sum(1 for b in self.beds.values() if b.status == "Available")
        cleaning_beds = sum(1 for b in self.beds.values() if b.status == "Cleaning/Turnover")
        maintenance_beds = sum(1 for b in self.beds.values() if b.status == "Maintenance")
        iso_available = sum(
            1 for b in self.beds.values() if b.is_available and b.isolation_capable
        )

        active = [r for r in self.admissions.values() if r.is_active]
        discharged = [r for r in self.admissions.values() if not r.is_active]

        insured_count = sum(1 for r in active if r.insurance.has_insurance)
        uninsured_count = len(active) - insured_count

        insurance_type_counts = Counter(r.insurance.insurance_type for r in active)
        ailment_category_counts = Counter(r.ailment.category for r in active)
        injury_subtype_counts = Counter(
            r.ailment.subtype for r in active if r.ailment.category == "Injury"
        )
        illness_subtype_counts = Counter(
            r.ailment.subtype for r in active if r.ailment.category == "Illness"
        )
        triage_counts = Counter(r.triage_acuity for r in active)
        treatment_counts = Counter(r.treatment.treatment_needed for r in active)
        isolation_active = sum(1 for r in active if r.ailment.requires_isolation)
        abnormal_vitals_count = sum(1 for r in active if r.vitals.abnormal_flags())

        avg_los = (
            round(sum(r.length_of_stay_days for r in active) / len(active), 2)
            if active
            else 0.0
        )
        total_gross_charges = round(sum(r.estimated_gross_charges for r in active), 2)
        total_insurer_expected = round(
            sum(r.estimated_insurer_payment for r in active), 2
        )
        total_patient_oop = round(
            sum(r.estimated_patient_responsibility for r in active), 2
        )
        uninsured_gross_exposure = round(
            sum(
                r.estimated_gross_charges
                for r in active
                if not r.insurance.has_insurance
            ),
            2,
        )

        # Capacity alert level
        occupancy_pct = round((occupied_beds / total_beds) * 100.0, 1) if total_beds else 0.0
        if occupancy_pct >= 95.0:
            capacity_alert = "CRITICAL - DIVERSION PROTOCOL RECOMMENDED"
        elif occupancy_pct >= 85.0:
            capacity_alert = "HIGH CAPACITY WARNING (>85%)"
        else:
            capacity_alert = "NORMAL OPERATIONS"

        return {
            "facility_name": self.facility_name,
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "total_beds": total_beds,
            "occupied_beds": occupied_beds,
            "available_beds": available_beds,
            "cleaning_beds": cleaning_beds,
            "maintenance_beds": maintenance_beds,
            "iso_available_beds": iso_available,
            "occupancy_pct": occupancy_pct,
            "capacity_alert": capacity_alert,
            "active_admissions_count": len(active),
            "historical_discharges_count": len(discharged),
            "insured_active": insured_count,
            "uninsured_active": uninsured_count,
            "insured_pct": round((insured_count / len(active)) * 100.0, 1) if active else 0.0,
            "isolation_active_count": isolation_active,
            "abnormal_vitals_count": abnormal_vitals_count,
            "average_los_days": avg_los,
            "total_gross_charges": total_gross_charges,
            "total_insurer_expected": total_insurer_expected,
            "total_patient_oop": total_patient_oop,
            "uninsured_gross_exposure": uninsured_gross_exposure,
            "ward_summary": ward_summary,
            "insurance_type_counts": dict(insurance_type_counts.most_common()),
            "ailment_category_counts": dict(ailment_category_counts.most_common()),
            "injury_subtype_counts": dict(injury_subtype_counts.most_common()),
            "illness_subtype_counts": dict(illness_subtype_counts.most_common()),
            "triage_counts": {lvl: triage_counts.get(lvl, 0) for lvl in range(1, 6)},
            "treatment_counts": dict(treatment_counts.most_common()),
        }

    # =========================================================================
    # In-Memory Snapshot & Rollback (Supports Submenu F3 Discard & Return)
    # =========================================================================

    def create_snapshot(self) -> dict[str, Any]:
        """Capture an in-memory snapshot of all 300 beds and admissions."""
        return {
            "facility_name": self.facility_name,
            "next_admission_seq": self._next_admission_seq,
            "next_mrn_seq": self._next_mrn_seq,
            "beds": [bed.to_dict() for bed in self.beds.values()],
            "admissions": [rec.to_dict() for rec in self.admissions.values()],
        }

    def restore_snapshot(self, snapshot: dict[str, Any]) -> None:
        """Restore hospital state from an in-memory snapshot (discarding unsaved edits)."""
        self.facility_name = str(snapshot["facility_name"])
        self._next_admission_seq = int(snapshot["next_admission_seq"])
        self._next_mrn_seq = int(snapshot["next_mrn_seq"])
        self.beds = {b["bed_id"]: Bed.from_dict(b) for b in snapshot["beds"]}
        self.admissions = {
            r["admission_id"]: AdmissionRecord.from_dict(r)
            for r in snapshot["admissions"]
        }

    # =========================================================================
    # File Persistence (Atomic JSON Save + Corrupt-File Recovery + CSV Import)
    # =========================================================================

    def save_to_file(self, path: Optional[Path] = None) -> Path:
        """Persist all 300 beds and admission records to JSON using atomic replacement."""
        target = Path(path) if path is not None else self.data_file
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "schema_version": "1.0",
                "facility_name": self.facility_name,
                "saved_at": datetime.now().isoformat(timespec="seconds"),
                "next_admission_seq": self._next_admission_seq,
                "next_mrn_seq": self._next_mrn_seq,
                "beds": [bed.to_dict() for bed in self.beds.values()],
                "admissions": [rec.to_dict() for rec in self.admissions.values()],
            }
            temp_path = target.with_suffix(".json.tmp")
            with temp_path.open("w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
            os.replace(temp_path, target)
            return target
        except OSError as exc:
            raise PersistenceError(f"Failed to save hospital data to '{target}': {exc}") from exc

    def load_from_file(self, path: Optional[Path] = None) -> tuple[bool, str]:
        """Load hospital state from JSON, recovering gracefully if the file is corrupt.

        Returns (loaded_successfully, status_message).
        """
        target = Path(path) if path is not None else self.data_file
        if not target.exists():
            return False, f"No saved data file found at '{target}'."

        try:
            with target.open("r", encoding="utf-8") as fh:
                payload = json.load(fh)

            beds_data = payload.get("beds", [])
            admissions_data = payload.get("admissions", [])
            if len(beds_data) != TOTAL_FACILITY_BEDS:
                raise ValueError(
                    f"Expected {TOTAL_FACILITY_BEDS} beds in data file, found {len(beds_data)}."
                )

            loaded_beds = {b["bed_id"]: Bed.from_dict(b) for b in beds_data}
            loaded_admissions = {
                r["admission_id"]: AdmissionRecord.from_dict(r) for r in admissions_data
            }

            self.facility_name = str(payload.get("facility_name", self.facility_name))
            self._next_admission_seq = int(payload.get("next_admission_seq", len(loaded_admissions) + 1))
            self._next_mrn_seq = int(payload.get("next_mrn_seq", 10001 + len(loaded_admissions)))
            self.beds = loaded_beds
            self.admissions = loaded_admissions
            return True, f"Loaded {len(self.admissions)} admission records across {len(self.beds)} beds."

        except (json.JSONDecodeError, KeyError, ValueError, TypeError, InvalidAdmissionDataError) as exc:
            # Graceful recovery: archive corrupt file and reset to a clean 300-bed state
            backup_name = f"{target.stem}_corrupt_{datetime.now().strftime('%Y%m%d_%H%M%S')}{target.suffix}"
            backup_path = target.with_name(backup_name)
            try:
                shutil.copy2(target, backup_path)
            except OSError:
                pass
            self._initialize_300_beds()
            self.admissions.clear()
            return (
                False,
                f"Corrupt data file detected ({exc}). Backed up to '{backup_path.name}' "
                "and initialized a clean 300-bed facility.",
            )
        except OSError as exc:
            raise PersistenceError(f"Unable to read hospital data file '{target}': {exc}") from exc

    def import_admissions_from_csv(self, csv_path: Path) -> tuple[int, list[str]]:
        """Bulk-import patient admissions from a CSV file, returning (imported_count, errors)."""
        path = Path(csv_path)
        if not path.exists():
            raise PersistenceError(f"CSV file not found: '{path}'.")

        imported = 0
        errors: list[str] = []

        try:
            with path.open("r", encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        mrn = (row.get("patient_id") or "").strip() or self.generate_mrn()
                        patient = Patient(
                            patient_id=mrn,
                            full_name=row["full_name"],
                            date_of_birth=row["date_of_birth"],
                            sex=row.get("sex", "Other") or "Other",
                            blood_type=row.get("blood_type", "Unknown") or "Unknown",
                            phone=row.get("phone", ""),
                            emergency_contact_name=row.get("emergency_contact_name", ""),
                            emergency_contact_phone=row.get("emergency_contact_phone", ""),
                            allergies=[
                                a.strip()
                                for a in (row.get("allergies") or "").split(";")
                                if a.strip()
                            ]
                            or None,
                        )
                        has_ins = str(row.get("has_insurance", "false")).strip().lower() in (
                            "true",
                            "yes",
                            "1",
                            "y",
                        )
                        ins_type = (row.get("insurance_type") or "").strip()
                        if not ins_type:
                            ins_type = INSURED_TYPES[0] if has_ins else UNINSURED_TYPES[0]
                        insurance = InsuranceInfo(
                            has_insurance=has_ins,
                            insurance_type=ins_type,
                            provider_name=row.get("provider_name", "Self-Pay") or "Self-Pay",
                            policy_number=row.get("policy_number", "N/A") or "N/A",
                            copay_amount=float(row.get("copay_amount") or 0.0),
                            deductible_remaining=float(row.get("deductible_remaining") or 0.0),
                            pre_auth_status=row.get("pre_auth_status", "N/A") or "N/A",
                        )

                        category = (row.get("ailment_category") or "Illness").strip()
                        subtype = (row.get("ailment_subtype") or "").strip()
                        complaint = row.get("chief_complaint") or "Admitted for evaluation"
                        diagnosis = row.get("primary_diagnosis") or "Pending workup"
                        icd10 = row.get("icd10_code") or "R69"

                        if category == "Injury":
                            ailment: Ailment = InjuryAilment(
                                injury_type=subtype if subtype in INJURY_TYPES else "Other Injury",
                                body_site=row.get("body_site", "Unspecified") or "Unspecified",
                                mechanism=row.get("mechanism", "Unspecified") or "Unspecified",
                                severity=row.get("severity", "Moderate") or "Moderate",
                                chief_complaint=complaint,
                                primary_diagnosis=diagnosis,
                                icd10_code=icd10,
                            )
                        elif category == "Maternity / Surgical / Behavioral":
                            ailment = OtherConditionAilment(
                                condition_type=(
                                    subtype
                                    if subtype in OTHER_CONDITION_TYPES
                                    else "Observation / Diagnostic Workup"
                                ),
                                requires_monitoring=True,
                                chief_complaint=complaint,
                                primary_diagnosis=diagnosis,
                                icd10_code=icd10,
                            )
                        else:
                            is_contagious = str(row.get("is_contagious", "false")).strip().lower() in (
                                "true",
                                "yes",
                                "1",
                            )
                            ailment = IllnessAilment(
                                illness_type=subtype if subtype in ILLNESS_TYPES else "Other Illness",
                                onset_type=row.get("onset_type", "Acute") or "Acute",
                                is_contagious=is_contagious,
                                isolation_precaution=row.get("isolation_precaution", "None") or "None",
                                chief_complaint=complaint,
                                primary_diagnosis=diagnosis,
                                icd10_code=icd10,
                            )

                        vitals = VitalSigns(
                            systolic_bp=int(row.get("systolic_bp") or 120),
                            diastolic_bp=int(row.get("diastolic_bp") or 80),
                            heart_rate=int(row.get("heart_rate") or 78),
                            temperature_f=float(row.get("temperature_f") or 98.6),
                            respiratory_rate=int(row.get("respiratory_rate") or 16),
                            spo2_percent=int(row.get("spo2_percent") or 98),
                        )
                        treatment = TreatmentPlan(
                            treatment_needed=row.get("treatment_needed")
                            or "Diagnostic Workup & Observation",
                            treatment_details=row.get("treatment_details") or "",
                            attending_physician=row.get("attending_physician")
                            or "Dr. On-Call Hospitalist, MD",
                            estimated_los_days=int(row.get("estimated_los_days") or 2),
                            medications_ordered=[
                                m.strip()
                                for m in (row.get("medications") or "").split(";")
                                if m.strip()
                            ],
                            diagnostic_tests=[
                                t.strip()
                                for t in (row.get("diagnostic_tests") or "").split(";")
                                if t.strip()
                            ],
                            diet_order=row.get("diet_order") or "Regular",
                            code_status=row.get("code_status") or "Full Code",
                        )

                        preferred_ward = (row.get("ward_code") or "").strip().upper() or None
                        self.admit_patient(
                            patient=patient,
                            insurance=insurance,
                            ailment=ailment,
                            vitals=vitals,
                            treatment=treatment,
                            triage_acuity=int(row.get("triage_acuity") or 3),
                            admission_source=row.get("admission_source")
                            or "Emergency Department",
                            preferred_ward=preferred_ward,
                        )
                        imported += 1
                    except (KeyError, ValueError, HospitalError) as exc:
                        errors.append(f"Row {row_num}: {exc}")
        except OSError as exc:
            raise PersistenceError(f"Failed to read CSV file '{path}': {exc}") from exc

        return imported, errors
