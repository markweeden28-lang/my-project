"""Domain models, clinical enumerations, and custom exceptions for MedTrack 300.

This module implements the core Object-Oriented Programming (OOP) architecture
for a 300-bed hospital admission and bed management system, including:
- Custom exception hierarchy for robust error handling
- Encapsulated patient, insurance, vital signs, treatment, bed, and admission models
- Polymorphic Ailment hierarchy (Abstract Base Class -> InjuryAilment,
  IllnessAilment, OtherConditionAilment)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Any, Optional


# =============================================================================
# Facility & Clinical Constants (300-Bed Hospital Configuration)
# =============================================================================

TOTAL_FACILITY_BEDS: int = 300

WARD_CONFIG: dict[str, dict[str, Any]] = {
    "ED": {
        "name": "Emergency Department / Observation",
        "prefix": "ED",
        "beds": 30,
        "isolation_beds": 6,
        "daily_rate": 2400.00,
    },
    "ICU": {
        "name": "Intensive Care Unit (ICU)",
        "prefix": "ICU",
        "beds": 30,
        "isolation_beds": 12,
        "daily_rate": 4850.00,
    },
    "MEDSURG": {
        "name": "Medical-Surgical",
        "prefix": "MS",
        "beds": 110,
        "isolation_beds": 16,
        "daily_rate": 1650.00,
    },
    "CARDIO": {
        "name": "Cardiology / Telemetry",
        "prefix": "CA",
        "beds": 35,
        "isolation_beds": 4,
        "daily_rate": 2900.00,
    },
    "ORTHO": {
        "name": "Orthopedics & Trauma",
        "prefix": "OR",
        "beds": 35,
        "isolation_beds": 4,
        "daily_rate": 2250.00,
    },
    "PEDS": {
        "name": "Pediatrics",
        "prefix": "PD",
        "beds": 30,
        "isolation_beds": 8,
        "daily_rate": 1950.00,
    },
    "MATERNITY": {
        "name": "Maternity / OB-GYN",
        "prefix": "OB",
        "beds": 20,
        "isolation_beds": 2,
        "daily_rate": 2100.00,
    },
    "BEHAV": {
        "name": "Behavioral Health",
        "prefix": "BH",
        "beds": 10,
        "isolation_beds": 2,
        "daily_rate": 1750.00,
    },
}

BED_STATUSES: tuple[str, ...] = (
    "Available",
    "Occupied",
    "Cleaning/Turnover",
    "Maintenance",
)

BLOOD_TYPES: tuple[str, ...] = (
    "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "Unknown"
)

SEX_OPTIONS: tuple[str, ...] = ("Female", "Male", "Non-Binary", "Other")

INSURED_TYPES: tuple[str, ...] = (
    "Private / Commercial PPO",
    "Private / Commercial HMO",
    "Medicare",
    "Medicaid",
    "TRICARE / VA",
    "Workers' Compensation",
    "Auto / Liability",
    "Other Insured",
)

UNINSURED_TYPES: tuple[str, ...] = (
    "Uninsured / Self-Pay",
    "Charity Care / Financial Assistance",
    "Pending Medicaid Enrollment",
)

PRE_AUTH_STATUSES: tuple[str, ...] = (
    "Approved",
    "Pending",
    "Not Required",
    "Denied",
    "N/A",
)

INSURANCE_COVERAGE_RATES: dict[str, float] = {
    "Private / Commercial PPO": 0.80,
    "Private / Commercial HMO": 0.85,
    "Medicare": 0.80,
    "Medicaid": 0.95,
    "TRICARE / VA": 0.90,
    "Workers' Compensation": 1.00,
    "Auto / Liability": 0.85,
    "Other Insured": 0.75,
    "Uninsured / Self-Pay": 0.00,
    "Charity Care / Financial Assistance": 0.70,
    "Pending Medicaid Enrollment": 0.50,
}

INJURY_TYPES: tuple[str, ...] = (
    "Fracture / Orthopedic",
    "Laceration / Penetrating Wound",
    "Blunt Trauma / Concussion",
    "Burn (Thermal / Chemical)",
    "Motor Vehicle Accident (MVA)",
    "Fall / Head Injury",
    "Crush / Internal Injury",
    "Sports / Soft Tissue Injury",
    "Other Injury",
)

INJURY_SEVERITIES: tuple[str, ...] = (
    "Minor",
    "Moderate",
    "Severe",
    "Critical / Polytrauma",
)

ILLNESS_TYPES: tuple[str, ...] = (
    "Infectious / Viral / Bacterial",
    "Cardiovascular / Cardiac",
    "Respiratory / Pulmonary",
    "Neurological / Stroke",
    "Gastrointestinal",
    "Endocrine / Metabolic",
    "Oncology / Hematologic",
    "Renal / Urologic",
    "Autoimmune / Inflammatory",
    "Other Illness",
)

ILLNESS_ONSET_TYPES: tuple[str, ...] = (
    "Acute",
    "Subacute",
    "Chronic Exacerbation",
)

ISOLATION_PRECAUTIONS: tuple[str, ...] = (
    "None",
    "Contact",
    "Droplet",
    "Airborne",
)

OTHER_CONDITION_TYPES: tuple[str, ...] = (
    "Labor & Delivery",
    "High-Risk Pregnancy",
    "Scheduled Elective Surgery",
    "Behavioral / Psychiatric Crisis",
    "Observation / Diagnostic Workup",
)

TRIAGE_LEVELS: dict[int, str] = {
    1: "ESI-1 Resuscitation (Immediate)",
    2: "ESI-2 Emergent (High Risk)",
    3: "ESI-3 Urgent (Multiple Resources)",
    4: "ESI-4 Less Urgent (One Resource)",
    5: "ESI-5 Non-Urgent",
}

TREATMENT_CATEGORIES: tuple[str, ...] = (
    "Surgical Intervention",
    "IV Medications & Antibiotics",
    "ICU Monitoring & Ventilation",
    "Cardiac Catheterization / Telemetry",
    "Orthopedic Reduction / Immobilization",
    "Wound Care & Suturing",
    "Respiratory / Oxygen Therapy",
    "Obstetric / Delivery Care",
    "Psychiatric Stabilization",
    "Diagnostic Workup & Observation",
    "Physical Rehabilitation",
)

DIET_ORDERS: tuple[str, ...] = (
    "Regular",
    "NPO (Nothing by Mouth)",
    "Cardiac / Low Sodium",
    "Diabetic / Carb Controlled",
    "Clear Liquids",
    "Soft / Mechanical",
    "Renal Diet",
)

CODE_STATUSES: tuple[str, ...] = (
    "Full Code",
    "DNR (Do Not Resuscitate)",
    "DNR/DNI",
    "Comfort Care Only",
)

ADMISSION_SOURCES: tuple[str, ...] = (
    "Emergency Department",
    "Direct Physician Referral",
    "Transfer from Outside Facility",
    "Scheduled Elective",
    "Walk-In / Urgent Care",
)

ADMISSION_STATUSES: tuple[str, ...] = (
    "Admitted",
    "Discharged",
    "AMA (Against Medical Advice)",
    "Transferred Out",
    "Deceased",
)

DISCHARGE_DISPOSITIONS: tuple[str, ...] = (
    "Home (Self-Care)",
    "Home with Home Health Services",
    "Skilled Nursing Facility (SNF)",
    "Inpatient Rehabilitation Center",
    "Transferred to Higher Level of Care",
    "Left Against Medical Advice (AMA)",
    "Hospice / Palliative Care",
    "Deceased",
)


# =============================================================================
# Custom Exception Hierarchy
# =============================================================================

class HospitalError(Exception):
    """Base exception for all MedTrack 300 hospital system errors."""


class InvalidAdmissionDataError(HospitalError):
    """Raised when clinical, patient, or insurance data fails validation."""


class BedUnavailableError(HospitalError):
    """Raised when no suitable bed is available in the requested ward or facility."""


class RecordNotFoundError(HospitalError):
    """Raised when a patient, admission, or bed identifier cannot be found."""


class PersistenceError(HospitalError):
    """Raised when saving or loading hospital data files fails."""


# =============================================================================
# Core Domain Classes
# =============================================================================

class Patient:
    """Represents a hospital patient with demographic and clinical history data."""

    def __init__(
        self,
        patient_id: str,
        full_name: str,
        date_of_birth: str,
        sex: str = "Other",
        blood_type: str = "Unknown",
        phone: str = "",
        address: str = "",
        emergency_contact_name: str = "",
        emergency_contact_relation: str = "",
        emergency_contact_phone: str = "",
        allergies: Optional[list[str]] = None,
        chronic_conditions: Optional[list[str]] = None,
    ) -> None:
        if not patient_id or not patient_id.strip():
            raise InvalidAdmissionDataError("Patient ID (MRN) cannot be empty.")
        if not full_name or not full_name.strip():
            raise InvalidAdmissionDataError("Patient full name cannot be empty.")

        # Validate date_of_birth format (YYYY-MM-DD)
        try:
            dob = datetime.strptime(date_of_birth.strip(), "%Y-%m-%d").date()
        except ValueError as exc:
            raise InvalidAdmissionDataError(
                f"Invalid date of birth '{date_of_birth}'. Expected YYYY-MM-DD."
            ) from exc
        if dob > date.today():
            raise InvalidAdmissionDataError("Date of birth cannot be in the future.")

        self.patient_id: str = patient_id.strip().upper()
        self.full_name: str = full_name.strip()
        self.date_of_birth: str = dob.isoformat()
        self.sex: str = sex if sex in SEX_OPTIONS else "Other"
        self.blood_type: str = blood_type if blood_type in BLOOD_TYPES else "Unknown"
        self.phone: str = phone.strip()
        self.address: str = address.strip()
        self.emergency_contact_name: str = emergency_contact_name.strip()
        self.emergency_contact_relation: str = emergency_contact_relation.strip()
        self.emergency_contact_phone: str = emergency_contact_phone.strip()
        self.allergies: list[str] = (
            [a.strip() for a in allergies if a.strip()]
            if allergies
            else ["NKDA (No Known Drug Allergies)"]
        )
        self.chronic_conditions: list[str] = (
            [c.strip() for c in chronic_conditions if c.strip()]
            if chronic_conditions
            else []
        )

    @property
    def age(self) -> int:
        """Calculate patient's current age in whole years."""
        dob = date.fromisoformat(self.date_of_birth)
        today = date.today()
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

    def to_dict(self) -> dict[str, Any]:
        """Serialize patient data to a JSON-compatible dictionary."""
        return {
            "patient_id": self.patient_id,
            "full_name": self.full_name,
            "date_of_birth": self.date_of_birth,
            "sex": self.sex,
            "blood_type": self.blood_type,
            "phone": self.phone,
            "address": self.address,
            "emergency_contact_name": self.emergency_contact_name,
            "emergency_contact_relation": self.emergency_contact_relation,
            "emergency_contact_phone": self.emergency_contact_phone,
            "allergies": list(self.allergies),
            "chronic_conditions": list(self.chronic_conditions),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Patient:
        """Reconstruct a Patient object from a dictionary."""
        return cls(
            patient_id=data["patient_id"],
            full_name=data["full_name"],
            date_of_birth=data["date_of_birth"],
            sex=data.get("sex", "Other"),
            blood_type=data.get("blood_type", "Unknown"),
            phone=data.get("phone", ""),
            address=data.get("address", ""),
            emergency_contact_name=data.get("emergency_contact_name", ""),
            emergency_contact_relation=data.get("emergency_contact_relation", ""),
            emergency_contact_phone=data.get("emergency_contact_phone", ""),
            allergies=data.get("allergies"),
            chronic_conditions=data.get("chronic_conditions"),
        )

    def __str__(self) -> str:
        return f"{self.full_name} ({self.patient_id}, Age {self.age}, {self.sex})"


class InsuranceInfo:
    """Encapsulates patient insurance status, payer type, policy details, and cost sharing."""

    def __init__(
        self,
        has_insurance: bool,
        insurance_type: str,
        provider_name: str = "Self-Pay",
        policy_number: str = "N/A",
        group_number: str = "N/A",
        copay_amount: float = 0.0,
        deductible_remaining: float = 0.0,
        pre_auth_status: str = "N/A",
    ) -> None:
        if copay_amount < 0 or deductible_remaining < 0:
            raise InvalidAdmissionDataError(
                "Copay and deductible amounts cannot be negative."
            )

        valid_types = INSURED_TYPES if has_insurance else UNINSURED_TYPES
        if insurance_type not in valid_types:
            raise InvalidAdmissionDataError(
                f"Insurance type '{insurance_type}' is not valid for "
                f"{'insured' if has_insurance else 'uninsured'} status."
            )

        self.has_insurance: bool = bool(has_insurance)
        self.insurance_type: str = insurance_type
        self.provider_name: str = (
            provider_name.strip() if provider_name and provider_name.strip() else "Self-Pay"
        )
        self.policy_number: str = (
            policy_number.strip() if has_insurance and policy_number.strip() else "N/A"
        )
        self.group_number: str = (
            group_number.strip() if has_insurance and group_number.strip() else "N/A"
        )
        self.copay_amount: float = round(float(copay_amount), 2)
        self.deductible_remaining: float = round(float(deductible_remaining), 2)
        self.pre_auth_status: str = (
            pre_auth_status if pre_auth_status in PRE_AUTH_STATUSES else "N/A"
        )

    @property
    def estimated_coverage_rate(self) -> float:
        """Return estimated payer coverage ratio (0.0 to 1.0) after deductible."""
        return INSURANCE_COVERAGE_RATES.get(self.insurance_type, 0.0)

    def estimate_patient_responsibility(self, gross_charges: float) -> float:
        """Estimate patient out-of-pocket cost given gross hospital charges."""
        if gross_charges <= 0:
            return 0.0
        if not self.has_insurance:
            discount = self.estimated_coverage_rate
            return round(gross_charges * (1.0 - discount), 2)

        deductible_applied = min(gross_charges, self.deductible_remaining)
        remaining_after_deductible = max(0.0, gross_charges - deductible_applied)
        coinsurance = remaining_after_deductible * (1.0 - self.estimated_coverage_rate)
        total_oop = deductible_applied + self.copay_amount + coinsurance
        return round(min(gross_charges, total_oop), 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "has_insurance": self.has_insurance,
            "insurance_type": self.insurance_type,
            "provider_name": self.provider_name,
            "policy_number": self.policy_number,
            "group_number": self.group_number,
            "copay_amount": self.copay_amount,
            "deductible_remaining": self.deductible_remaining,
            "pre_auth_status": self.pre_auth_status,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> InsuranceInfo:
        return cls(
            has_insurance=bool(data["has_insurance"]),
            insurance_type=data["insurance_type"],
            provider_name=data.get("provider_name", "Self-Pay"),
            policy_number=data.get("policy_number", "N/A"),
            group_number=data.get("group_number", "N/A"),
            copay_amount=float(data.get("copay_amount", 0.0)),
            deductible_remaining=float(data.get("deductible_remaining", 0.0)),
            pre_auth_status=data.get("pre_auth_status", "N/A"),
        )

    def __str__(self) -> str:
        status = "Insured" if self.has_insurance else "Uninsured"
        return f"{status} | {self.insurance_type} ({self.provider_name})"


class VitalSigns:
    """Stores admission vital signs and flags clinically abnormal values."""

    def __init__(
        self,
        systolic_bp: int,
        diastolic_bp: int,
        heart_rate: int,
        temperature_f: float,
        respiratory_rate: int,
        spo2_percent: int,
    ) -> None:
        if not (40 <= systolic_bp <= 300) or not (20 <= diastolic_bp <= 200):
            raise InvalidAdmissionDataError(
                f"Blood pressure {systolic_bp}/{diastolic_bp} is outside physiological bounds."
            )
        if not (20 <= heart_rate <= 260):
            raise InvalidAdmissionDataError(
                f"Heart rate {heart_rate} bpm is outside physiological bounds."
            )
        if not (85.0 <= temperature_f <= 112.0):
            raise InvalidAdmissionDataError(
                f"Temperature {temperature_f} F is outside physiological bounds."
            )
        if not (4 <= respiratory_rate <= 70):
            raise InvalidAdmissionDataError(
                f"Respiratory rate {respiratory_rate} is outside physiological bounds."
            )
        if not (40 <= spo2_percent <= 100):
            raise InvalidAdmissionDataError(
                f"SpO2 {spo2_percent}% must be between 40 and 100."
            )

        self.systolic_bp: int = int(systolic_bp)
        self.diastolic_bp: int = int(diastolic_bp)
        self.heart_rate: int = int(heart_rate)
        self.temperature_f: float = round(float(temperature_f), 1)
        self.respiratory_rate: int = int(respiratory_rate)
        self.spo2_percent: int = int(spo2_percent)

    @property
    def blood_pressure(self) -> str:
        return f"{self.systolic_bp}/{self.diastolic_bp} mmHg"

    def abnormal_flags(self) -> list[str]:
        """Return clinical alert strings for out-of-range vital signs."""
        flags: list[str] = []
        if self.systolic_bp < 90:
            flags.append("Hypotension (SBP < 90)")
        elif self.systolic_bp >= 180 or self.diastolic_bp >= 120:
            flags.append("Hypertensive Crisis")
        if self.heart_rate < 50:
            flags.append("Bradycardia (HR < 50)")
        elif self.heart_rate > 110:
            flags.append("Tachycardia (HR > 110)")
        if self.temperature_f >= 100.4:
            flags.append(f"Fever ({self.temperature_f} F)")
        elif self.temperature_f < 95.0:
            flags.append(f"Hypothermia ({self.temperature_f} F)")
        if self.respiratory_rate < 10 or self.respiratory_rate > 24:
            flags.append(f"Abnormal RR ({self.respiratory_rate}/min)")
        if self.spo2_percent < 92:
            flags.append(f"Hypoxia (SpO2 {self.spo2_percent}%)")
        return flags

    def to_dict(self) -> dict[str, Any]:
        return {
            "systolic_bp": self.systolic_bp,
            "diastolic_bp": self.diastolic_bp,
            "heart_rate": self.heart_rate,
            "temperature_f": self.temperature_f,
            "respiratory_rate": self.respiratory_rate,
            "spo2_percent": self.spo2_percent,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VitalSigns:
        return cls(
            systolic_bp=int(data["systolic_bp"]),
            diastolic_bp=int(data["diastolic_bp"]),
            heart_rate=int(data["heart_rate"]),
            temperature_f=float(data["temperature_f"]),
            respiratory_rate=int(data["respiratory_rate"]),
            spo2_percent=int(data["spo2_percent"]),
        )

    def __str__(self) -> str:
        return (
            f"BP {self.systolic_bp}/{self.diastolic_bp} | HR {self.heart_rate} | "
            f"Temp {self.temperature_f}F | RR {self.respiratory_rate} | SpO2 {self.spo2_percent}%"
        )


# =============================================================================
# Polymorphic Ailment Hierarchy (OOP Abstraction & Inheritance)
# =============================================================================

class Ailment(ABC):
    """Abstract base class representing a patient's presenting ailment."""

    def __init__(
        self,
        chief_complaint: str,
        primary_diagnosis: str,
        icd10_code: str = "R69",
    ) -> None:
        if not chief_complaint or not chief_complaint.strip():
            raise InvalidAdmissionDataError("Chief complaint cannot be empty.")
        if not primary_diagnosis or not primary_diagnosis.strip():
            raise InvalidAdmissionDataError("Primary diagnosis cannot be empty.")

        self.chief_complaint: str = chief_complaint.strip()
        self.primary_diagnosis: str = primary_diagnosis.strip()
        self.icd10_code: str = icd10_code.strip().upper() if icd10_code.strip() else "R69"

    @property
    @abstractmethod
    def category(self) -> str:
        """Top-level ailment classification (Injury, Illness, or Other)."""

    @property
    @abstractmethod
    def subtype(self) -> str:
        """Specific injury, illness, or clinical condition subtype."""

    @property
    def requires_isolation(self) -> bool:
        """Whether this ailment requires an isolation-capable hospital bed."""
        return False

    @abstractmethod
    def clinical_summary(self) -> str:
        """Return a concise, human-readable clinical summary of the ailment."""

    @abstractmethod
    def recommend_ward(self, patient_age: int, triage_acuity: int) -> str:
        """Recommend the most clinically appropriate ward code for this ailment."""

    @abstractmethod
    def to_dict(self) -> dict[str, Any]:
        """Serialize the ailment object to a JSON-compatible dictionary."""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Ailment:
        """Factory method reconstructing the appropriate Ailment subclass."""
        category = data.get("category", "")
        if category == "Injury":
            return InjuryAilment.from_dict(data)
        if category == "Illness":
            return IllnessAilment.from_dict(data)
        if category == "Maternity / Surgical / Behavioral":
            return OtherConditionAilment.from_dict(data)
        raise InvalidAdmissionDataError(f"Unknown ailment category: '{category}'.")


class InjuryAilment(Ailment):
    """Represents a traumatic or physical injury (fractures, burns, wounds, MVA, etc.)."""

    def __init__(
        self,
        injury_type: str,
        body_site: str,
        mechanism: str,
        severity: str,
        chief_complaint: str,
        primary_diagnosis: str,
        icd10_code: str = "T14.90",
    ) -> None:
        super().__init__(chief_complaint, primary_diagnosis, icd10_code)
        if injury_type not in INJURY_TYPES:
            raise InvalidAdmissionDataError(f"Unsupported injury type: '{injury_type}'.")
        if severity not in INJURY_SEVERITIES:
            raise InvalidAdmissionDataError(f"Unsupported injury severity: '{severity}'.")

        self.injury_type: str = injury_type
        self.body_site: str = body_site.strip() or "Unspecified"
        self.mechanism: str = mechanism.strip() or "Unspecified"
        self.severity: str = severity

    @property
    def category(self) -> str:
        return "Injury"

    @property
    def subtype(self) -> str:
        return self.injury_type

    def clinical_summary(self) -> str:
        return (
            f"Injury ({self.injury_type}) - {self.severity} | Site: {self.body_site} | "
            f"Mechanism: {self.mechanism} | Dx: {self.primary_diagnosis} [{self.icd10_code}]"
        )

    def recommend_ward(self, patient_age: int, triage_acuity: int) -> str:
        if triage_acuity == 1 or self.severity == "Critical / Polytrauma":
            return "ICU"
        if patient_age < 18 and self.severity != "Critical / Polytrauma":
            return "PEDS"
        if self.injury_type in (
            "Fracture / Orthopedic",
            "Motor Vehicle Accident (MVA)",
            "Crush / Internal Injury",
            "Sports / Soft Tissue Injury",
        ):
            return "ORTHO"
        if triage_acuity == 2:
            return "ED"
        return "MEDSURG"

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "injury_type": self.injury_type,
            "body_site": self.body_site,
            "mechanism": self.mechanism,
            "severity": self.severity,
            "chief_complaint": self.chief_complaint,
            "primary_diagnosis": self.primary_diagnosis,
            "icd10_code": self.icd10_code,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> InjuryAilment:
        return cls(
            injury_type=data["injury_type"],
            body_site=data.get("body_site", "Unspecified"),
            mechanism=data.get("mechanism", "Unspecified"),
            severity=data.get("severity", "Moderate"),
            chief_complaint=data["chief_complaint"],
            primary_diagnosis=data["primary_diagnosis"],
            icd10_code=data.get("icd10_code", "T14.90"),
        )


class IllnessAilment(Ailment):
    """Represents a medical illness (infectious, cardiac, respiratory, neuro, etc.)."""

    def __init__(
        self,
        illness_type: str,
        onset_type: str,
        is_contagious: bool,
        isolation_precaution: str,
        chief_complaint: str,
        primary_diagnosis: str,
        icd10_code: str = "R69",
    ) -> None:
        super().__init__(chief_complaint, primary_diagnosis, icd10_code)
        if illness_type not in ILLNESS_TYPES:
            raise InvalidAdmissionDataError(f"Unsupported illness type: '{illness_type}'.")
        if onset_type not in ILLNESS_ONSET_TYPES:
            raise InvalidAdmissionDataError(f"Unsupported onset type: '{onset_type}'.")
        if isolation_precaution not in ISOLATION_PRECAUTIONS:
            raise InvalidAdmissionDataError(
                f"Unsupported isolation precaution: '{isolation_precaution}'."
            )

        self.illness_type: str = illness_type
        self.onset_type: str = onset_type
        self.is_contagious: bool = bool(is_contagious)
        self.isolation_precaution: str = (
            isolation_precaution if is_contagious or isolation_precaution != "None" else "None"
        )

    @property
    def category(self) -> str:
        return "Illness"

    @property
    def subtype(self) -> str:
        return self.illness_type

    @property
    def requires_isolation(self) -> bool:
        return self.is_contagious or self.isolation_precaution != "None"

    def clinical_summary(self) -> str:
        iso_text = (
            f"Isolation: {self.isolation_precaution}"
            if self.requires_isolation
            else "Standard Precautions"
        )
        return (
            f"Illness ({self.illness_type}) - {self.onset_type} | {iso_text} | "
            f"Dx: {self.primary_diagnosis} [{self.icd10_code}]"
        )

    def recommend_ward(self, patient_age: int, triage_acuity: int) -> str:
        if triage_acuity == 1:
            return "ICU"
        if patient_age < 18:
            return "PEDS"
        if self.illness_type == "Cardiovascular / Cardiac":
            return "CARDIO"
        if triage_acuity == 2 and self.illness_type in (
            "Neurological / Stroke",
            "Respiratory / Pulmonary",
        ):
            return "ICU"
        return "MEDSURG"

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "illness_type": self.illness_type,
            "onset_type": self.onset_type,
            "is_contagious": self.is_contagious,
            "isolation_precaution": self.isolation_precaution,
            "chief_complaint": self.chief_complaint,
            "primary_diagnosis": self.primary_diagnosis,
            "icd10_code": self.icd10_code,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IllnessAilment:
        return cls(
            illness_type=data["illness_type"],
            onset_type=data.get("onset_type", "Acute"),
            is_contagious=bool(data.get("is_contagious", False)),
            isolation_precaution=data.get("isolation_precaution", "None"),
            chief_complaint=data["chief_complaint"],
            primary_diagnosis=data["primary_diagnosis"],
            icd10_code=data.get("icd10_code", "R69"),
        )


class OtherConditionAilment(Ailment):
    """Represents maternity, scheduled elective surgery, behavioral, or observation admits."""

    def __init__(
        self,
        condition_type: str,
        requires_monitoring: bool,
        chief_complaint: str,
        primary_diagnosis: str,
        icd10_code: str = "Z04.9",
    ) -> None:
        super().__init__(chief_complaint, primary_diagnosis, icd10_code)
        if condition_type not in OTHER_CONDITION_TYPES:
            raise InvalidAdmissionDataError(
                f"Unsupported condition type: '{condition_type}'."
            )
        self.condition_type: str = condition_type
        self.requires_monitoring: bool = bool(requires_monitoring)

    @property
    def category(self) -> str:
        return "Maternity / Surgical / Behavioral"

    @property
    def subtype(self) -> str:
        return self.condition_type

    def clinical_summary(self) -> str:
        mon_text = "Continuous Monitoring" if self.requires_monitoring else "Routine Checks"
        return (
            f"{self.condition_type} ({mon_text}) | "
            f"Dx: {self.primary_diagnosis} [{self.icd10_code}]"
        )

    def recommend_ward(self, patient_age: int, triage_acuity: int) -> str:
        if self.condition_type in ("Labor & Delivery", "High-Risk Pregnancy"):
            return "MATERNITY"
        if self.condition_type == "Behavioral / Psychiatric Crisis":
            return "BEHAV"
        if triage_acuity == 1:
            return "ICU"
        if patient_age < 18:
            return "PEDS"
        if self.condition_type == "Observation / Diagnostic Workup":
            return "ED"
        return "MEDSURG"

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "condition_type": self.condition_type,
            "requires_monitoring": self.requires_monitoring,
            "chief_complaint": self.chief_complaint,
            "primary_diagnosis": self.primary_diagnosis,
            "icd10_code": self.icd10_code,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OtherConditionAilment:
        return cls(
            condition_type=data["condition_type"],
            requires_monitoring=bool(data.get("requires_monitoring", True)),
            chief_complaint=data["chief_complaint"],
            primary_diagnosis=data["primary_diagnosis"],
            icd10_code=data.get("icd10_code", "Z04.9"),
        )


class TreatmentPlan:
    """Captures the required medical treatment, orders, physician, and expected stay."""

    def __init__(
        self,
        treatment_needed: str,
        treatment_details: str,
        attending_physician: str,
        estimated_los_days: int = 2,
        medications_ordered: Optional[list[str]] = None,
        diagnostic_tests: Optional[list[str]] = None,
        diet_order: str = "Regular",
        code_status: str = "Full Code",
    ) -> None:
        if treatment_needed not in TREATMENT_CATEGORIES:
            raise InvalidAdmissionDataError(
                f"Unsupported treatment category: '{treatment_needed}'."
            )
        if not attending_physician or not attending_physician.strip():
            raise InvalidAdmissionDataError("Attending physician cannot be empty.")
        if estimated_los_days < 1 or estimated_los_days > 365:
            raise InvalidAdmissionDataError(
                "Estimated length of stay must be between 1 and 365 days."
            )

        self.treatment_needed: str = treatment_needed
        self.treatment_details: str = treatment_details.strip() or treatment_needed
        self.attending_physician: str = attending_physician.strip()
        self.estimated_los_days: int = int(estimated_los_days)
        self.medications_ordered: list[str] = (
            [m.strip() for m in medications_ordered if m.strip()]
            if medications_ordered
            else []
        )
        self.diagnostic_tests: list[str] = (
            [t.strip() for t in diagnostic_tests if t.strip()]
            if diagnostic_tests
            else []
        )
        self.diet_order: str = diet_order if diet_order in DIET_ORDERS else "Regular"
        self.code_status: str = code_status if code_status in CODE_STATUSES else "Full Code"

    def to_dict(self) -> dict[str, Any]:
        return {
            "treatment_needed": self.treatment_needed,
            "treatment_details": self.treatment_details,
            "attending_physician": self.attending_physician,
            "estimated_los_days": self.estimated_los_days,
            "medications_ordered": list(self.medications_ordered),
            "diagnostic_tests": list(self.diagnostic_tests),
            "diet_order": self.diet_order,
            "code_status": self.code_status,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TreatmentPlan:
        return cls(
            treatment_needed=data["treatment_needed"],
            treatment_details=data.get("treatment_details", ""),
            attending_physician=data["attending_physician"],
            estimated_los_days=int(data.get("estimated_los_days", 2)),
            medications_ordered=data.get("medications_ordered"),
            diagnostic_tests=data.get("diagnostic_tests"),
            diet_order=data.get("diet_order", "Regular"),
            code_status=data.get("code_status", "Full Code"),
        )


class Bed:
    """Represents a single physical bed within the 300-bed hospital facility."""

    def __init__(
        self,
        bed_id: str,
        ward_code: str,
        isolation_capable: bool = False,
        status: str = "Available",
        current_admission_id: Optional[str] = None,
    ) -> None:
        if ward_code not in WARD_CONFIG:
            raise InvalidAdmissionDataError(f"Unknown ward code: '{ward_code}'.")
        if status not in BED_STATUSES:
            raise InvalidAdmissionDataError(f"Invalid bed status: '{status}'.")

        self.bed_id: str = bed_id
        self.ward_code: str = ward_code
        self.isolation_capable: bool = bool(isolation_capable)
        self.status: str = status
        self.current_admission_id: Optional[str] = current_admission_id

    @property
    def is_available(self) -> bool:
        return self.status == "Available" and self.current_admission_id is None

    def to_dict(self) -> dict[str, Any]:
        return {
            "bed_id": self.bed_id,
            "ward_code": self.ward_code,
            "isolation_capable": self.isolation_capable,
            "status": self.status,
            "current_admission_id": self.current_admission_id,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Bed:
        return cls(
            bed_id=data["bed_id"],
            ward_code=data["ward_code"],
            isolation_capable=bool(data.get("isolation_capable", False)),
            status=data.get("status", "Available"),
            current_admission_id=data.get("current_admission_id"),
        )

    def __str__(self) -> str:
        iso = " [ISO]" if self.isolation_capable else ""
        return f"{self.bed_id} ({self.ward_code}{iso}) - {self.status}"


class AdmissionRecord:
    """Complete hospital admission chart linking patient, insurance, clinical data, and bed."""

    def __init__(
        self,
        admission_id: str,
        patient: Patient,
        insurance: InsuranceInfo,
        ailment: Ailment,
        vitals: VitalSigns,
        treatment: TreatmentPlan,
        triage_acuity: int,
        admission_source: str,
        ward_code: str,
        bed_id: str,
        admit_timestamp: Optional[str] = None,
        discharge_timestamp: Optional[str] = None,
        status: str = "Admitted",
        discharge_disposition: Optional[str] = None,
        discharge_summary: str = "",
        progress_notes: Optional[list[dict[str, str]]] = None,
    ) -> None:
        if triage_acuity not in TRIAGE_LEVELS:
            raise InvalidAdmissionDataError(
                f"Triage acuity must be 1-5, received '{triage_acuity}'."
            )
        if ward_code not in WARD_CONFIG:
            raise InvalidAdmissionDataError(f"Unknown ward code: '{ward_code}'.")
        if status not in ADMISSION_STATUSES:
            raise InvalidAdmissionDataError(f"Invalid admission status: '{status}'.")

        self.admission_id: str = admission_id
        self.patient: Patient = patient
        self.insurance: InsuranceInfo = insurance
        self.ailment: Ailment = ailment
        self.vitals: VitalSigns = vitals
        self.treatment: TreatmentPlan = treatment
        self.triage_acuity: int = int(triage_acuity)
        self.admission_source: str = (
            admission_source
            if admission_source in ADMISSION_SOURCES
            else "Emergency Department"
        )
        self.ward_code: str = ward_code
        self.bed_id: str = bed_id
        self.admit_timestamp: str = (
            admit_timestamp or datetime.now().isoformat(timespec="seconds")
        )
        self.discharge_timestamp: Optional[str] = discharge_timestamp
        self.status: str = status
        self.discharge_disposition: Optional[str] = discharge_disposition
        self.discharge_summary: str = discharge_summary
        self.progress_notes: list[dict[str, str]] = (
            list(progress_notes) if progress_notes else []
        )

    @property
    def is_active(self) -> bool:
        return self.status == "Admitted"

    @property
    def daily_rate(self) -> float:
        return float(WARD_CONFIG[self.ward_code]["daily_rate"])

    @property
    def length_of_stay_days(self) -> int:
        """Compute billable length of stay in whole days (minimum 1 day)."""
        admit_dt = datetime.fromisoformat(self.admit_timestamp)
        end_dt = (
            datetime.fromisoformat(self.discharge_timestamp)
            if self.discharge_timestamp
            else datetime.now()
        )
        delta_days = (end_dt - admit_dt).total_seconds() / 86400.0
        return max(1, int(delta_days) + (1 if delta_days % 1 > 0.25 else 0))

    @property
    def estimated_gross_charges(self) -> float:
        """Calculate estimated total hospital charges based on ward rate, LOS, and acuity."""
        acuity_surcharge = {1: 1850.0, 2: 950.0, 3: 450.0, 4: 200.0, 5: 100.0}[
            self.triage_acuity
        ]
        procedure_fee = (
            3500.0
            if self.treatment.treatment_needed
            in ("Surgical Intervention", "Cardiac Catheterization / Telemetry")
            else 750.0
        )
        isolation_fee = 300.0 * self.length_of_stay_days if self.ailment.requires_isolation else 0.0
        total = (
            self.daily_rate * self.length_of_stay_days
            + acuity_surcharge
            + procedure_fee
            + isolation_fee
        )
        return round(total, 2)

    @property
    def estimated_patient_responsibility(self) -> float:
        """Calculate estimated out-of-pocket amount owed by the patient."""
        return self.insurance.estimate_patient_responsibility(
            self.estimated_gross_charges
        )

    @property
    def estimated_insurer_payment(self) -> float:
        """Calculate estimated amount covered by insurance or charity care."""
        return round(
            max(0.0, self.estimated_gross_charges - self.estimated_patient_responsibility),
            2,
        )

    def add_progress_note(self, author: str, note: str) -> None:
        """Append a timestamped clinical or administrative progress note."""
        if not note or not note.strip():
            raise InvalidAdmissionDataError("Progress note text cannot be empty.")
        self.progress_notes.append(
            {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "author": author.strip() or "Hospital Staff",
                "note": note.strip(),
            }
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "admission_id": self.admission_id,
            "patient": self.patient.to_dict(),
            "insurance": self.insurance.to_dict(),
            "ailment": self.ailment.to_dict(),
            "vitals": self.vitals.to_dict(),
            "treatment": self.treatment.to_dict(),
            "triage_acuity": self.triage_acuity,
            "admission_source": self.admission_source,
            "ward_code": self.ward_code,
            "bed_id": self.bed_id,
            "admit_timestamp": self.admit_timestamp,
            "discharge_timestamp": self.discharge_timestamp,
            "status": self.status,
            "discharge_disposition": self.discharge_disposition,
            "discharge_summary": self.discharge_summary,
            "progress_notes": list(self.progress_notes),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AdmissionRecord:
        return cls(
            admission_id=data["admission_id"],
            patient=Patient.from_dict(data["patient"]),
            insurance=InsuranceInfo.from_dict(data["insurance"]),
            ailment=Ailment.from_dict(data["ailment"]),
            vitals=VitalSigns.from_dict(data["vitals"]),
            treatment=TreatmentPlan.from_dict(data["treatment"]),
            triage_acuity=int(data["triage_acuity"]),
            admission_source=data.get("admission_source", "Emergency Department"),
            ward_code=data["ward_code"],
            bed_id=data["bed_id"],
            admit_timestamp=data.get("admit_timestamp"),
            discharge_timestamp=data.get("discharge_timestamp"),
            status=data.get("status", "Admitted"),
            discharge_disposition=data.get("discharge_disposition"),
            discharge_summary=data.get("discharge_summary", ""),
            progress_notes=data.get("progress_notes"),
        )

    def __str__(self) -> str:
        return (
            f"[{self.admission_id}] {self.patient.full_name} | "
            f"Bed {self.bed_id} ({self.ward_code}) | ESI-{self.triage_acuity} | "
            f"{self.ailment.category}: {self.ailment.subtype} | {self.status}"
        )
