"""File export and Matplotlib visual analytics reporting for MedTrack 300.

Generates:
1. Active & Historical Census CSV (`hospital_census.csv`)
2. Insurance & Financial Billing Breakdown CSV (`insurance_billing_report.csv`)
3. Formatted Executive Facility Summary Report (`facility_summary_report.txt`)
4. Matplotlib 300-Bed Ward Occupancy Bar Chart (`ward_occupancy_chart.png`)
5. Matplotlib 2x2 Clinical & Payer Analytics Dashboard (`clinical_insurance_dashboard.png`)
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from hospital_system import HospitalSystem
from models import PersistenceError, TRIAGE_LEVELS


def export_census_csv(hospital: HospitalSystem, output_path: Path) -> Path:
    """Export all admission records (clinical, insurance, bed, and treatment) to CSV."""
    path = Path(output_path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = [
            "admission_id",
            "status",
            "ward_code",
            "bed_id",
            "triage_acuity",
            "admission_source",
            "admit_timestamp",
            "discharge_timestamp",
            "los_days",
            "patient_id",
            "full_name",
            "date_of_birth",
            "age",
            "sex",
            "blood_type",
            "allergies",
            "has_insurance",
            "insurance_type",
            "provider_name",
            "policy_number",
            "pre_auth_status",
            "ailment_category",
            "ailment_subtype",
            "requires_isolation",
            "chief_complaint",
            "primary_diagnosis",
            "icd10_code",
            "blood_pressure",
            "heart_rate",
            "temperature_f",
            "spo2_percent",
            "abnormal_vitals",
            "treatment_needed",
            "treatment_details",
            "medications",
            "diagnostic_tests",
            "diet_order",
            "code_status",
            "attending_physician",
            "discharge_disposition",
        ]
        with path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            for rec in hospital.search_admissions():
                writer.writerow(
                    {
                        "admission_id": rec.admission_id,
                        "status": rec.status,
                        "ward_code": rec.ward_code,
                        "bed_id": rec.bed_id,
                        "triage_acuity": rec.triage_acuity,
                        "admission_source": rec.admission_source,
                        "admit_timestamp": rec.admit_timestamp,
                        "discharge_timestamp": rec.discharge_timestamp or "",
                        "los_days": rec.length_of_stay_days,
                        "patient_id": rec.patient.patient_id,
                        "full_name": rec.patient.full_name,
                        "date_of_birth": rec.patient.date_of_birth,
                        "age": rec.patient.age,
                        "sex": rec.patient.sex,
                        "blood_type": rec.patient.blood_type,
                        "allergies": "; ".join(rec.patient.allergies),
                        "has_insurance": "Yes" if rec.insurance.has_insurance else "No",
                        "insurance_type": rec.insurance.insurance_type,
                        "provider_name": rec.insurance.provider_name,
                        "policy_number": rec.insurance.policy_number,
                        "pre_auth_status": rec.insurance.pre_auth_status,
                        "ailment_category": rec.ailment.category,
                        "ailment_subtype": rec.ailment.subtype,
                        "requires_isolation": "Yes" if rec.ailment.requires_isolation else "No",
                        "chief_complaint": rec.ailment.chief_complaint,
                        "primary_diagnosis": rec.ailment.primary_diagnosis,
                        "icd10_code": rec.ailment.icd10_code,
                        "blood_pressure": rec.vitals.blood_pressure,
                        "heart_rate": rec.vitals.heart_rate,
                        "temperature_f": rec.vitals.temperature_f,
                        "spo2_percent": rec.vitals.spo2_percent,
                        "abnormal_vitals": "; ".join(rec.vitals.abnormal_flags()),
                        "treatment_needed": rec.treatment.treatment_needed,
                        "treatment_details": rec.treatment.treatment_details,
                        "medications": "; ".join(rec.treatment.medications_ordered),
                        "diagnostic_tests": "; ".join(rec.treatment.diagnostic_tests),
                        "diet_order": rec.treatment.diet_order,
                        "code_status": rec.treatment.code_status,
                        "attending_physician": rec.treatment.attending_physician,
                        "discharge_disposition": rec.discharge_disposition or "",
                    }
                )
        return path
    except OSError as exc:
        raise PersistenceError(f"Failed to export census CSV to '{path}': {exc}") from exc


def export_insurance_billing_csv(hospital: HospitalSystem, output_path: Path) -> Path:
    """Export insurance verification, payer mix, and estimated billing figures to CSV."""
    path = Path(output_path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = [
            "admission_id",
            "patient_id",
            "full_name",
            "status",
            "ward_code",
            "los_days",
            "daily_ward_rate",
            "has_insurance",
            "insurance_type",
            "provider_name",
            "policy_number",
            "group_number",
            "pre_auth_status",
            "copay_amount",
            "deductible_remaining",
            "estimated_gross_charges",
            "estimated_insurer_payment",
            "estimated_patient_responsibility",
        ]
        with path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            for rec in hospital.search_admissions():
                writer.writerow(
                    {
                        "admission_id": rec.admission_id,
                        "patient_id": rec.patient.patient_id,
                        "full_name": rec.patient.full_name,
                        "status": rec.status,
                        "ward_code": rec.ward_code,
                        "los_days": rec.length_of_stay_days,
                        "daily_ward_rate": f"{rec.daily_rate:.2f}",
                        "has_insurance": "Insured" if rec.insurance.has_insurance else "Uninsured",
                        "insurance_type": rec.insurance.insurance_type,
                        "provider_name": rec.insurance.provider_name,
                        "policy_number": rec.insurance.policy_number,
                        "group_number": rec.insurance.group_number,
                        "pre_auth_status": rec.insurance.pre_auth_status,
                        "copay_amount": f"{rec.insurance.copay_amount:.2f}",
                        "deductible_remaining": f"{rec.insurance.deductible_remaining:.2f}",
                        "estimated_gross_charges": f"{rec.estimated_gross_charges:.2f}",
                        "estimated_insurer_payment": f"{rec.estimated_insurer_payment:.2f}",
                        "estimated_patient_responsibility": f"{rec.estimated_patient_responsibility:.2f}",
                    }
                )
        return path
    except OSError as exc:
        raise PersistenceError(
            f"Failed to export insurance billing CSV to '{path}': {exc}"
        ) from exc


def export_executive_summary_txt(
    hospital: HospitalSystem, output_path: Path, analytics: dict[str, Any] | None = None
) -> Path:
    """Write a formatted plain-text clinical & executive 300-bed summary report."""
    path = Path(output_path)
    stats = analytics if analytics is not None else hospital.compute_analytics()
    lines: list[str] = [
        "=" * 78,
        f"  MEDTRACK 300 - HOSPITAL ADMISSION & 300-BED FACILITY EXECUTIVE REPORT",
        f"  Facility: {stats['facility_name']}",
        f"  Generated: {stats['generated_at']}",
        "=" * 78,
        "",
        "1. 300-BED CAPACITY OVERVIEW",
        "-" * 78,
        f"  Total Licensed Beds:     {stats['total_beds']}",
        f"  Occupied Beds:           {stats['occupied_beds']} ({stats['occupancy_pct']:.1f}%)",
        f"  Available Beds:          {stats['available_beds']} ({stats['iso_available_beds']} Isolation-Capable)",
        f"  EVS Cleaning/Turnover:   {stats['cleaning_beds']}",
        f"  Under Maintenance:       {stats['maintenance_beds']}",
        f"  Capacity Status:         {stats['capacity_alert']}",
        f"  Active Inpatients:       {stats['active_admissions_count']}",
        f"  Historical Discharges:   {stats['historical_discharges_count']}",
        f"  Active Isolation Cases:  {stats['isolation_active_count']}",
        f"  Abnormal Vitals Alerts:  {stats['abnormal_vitals_count']}",
        f"  Avg Active Stay (LOS):   {stats['average_los_days']:.2f} days",
        "",
        "2. WARD-BY-WARD BED UTILIZATION",
        "-" * 78,
        f"  {'Ward':<10} {'Department Name':<34} {'Occ/Tot':>8} {'Avail':>6} {'Clean':>6} {'Occ%':>6}",
    ]

    for ward_code, w in stats["ward_summary"].items():
        lines.append(
            f"  {ward_code:<10} {w['name']:<34} {w['occupied']:>3}/{w['total']:<4} "
            f"{w['available']:>6} {w['cleaning']:>6} {w['occupancy_pct']:>5.1f}%"
        )

    lines.extend(
        [
            "",
            "3. INSURANCE COVERAGE & FINANCIAL EXPOSURE (ACTIVE INPATIENTS)",
            "-" * 78,
            f"  Insured Patients:        {stats['insured_active']} ({stats['insured_pct']:.1f}%)",
            f"  Uninsured / Self-Pay:    {stats['uninsured_active']}",
            f"  Est. Gross Charges:      ${stats['total_gross_charges']:,.2f}",
            f"  Est. Insurer Coverage:   ${stats['total_insurer_expected']:,.2f}",
            f"  Est. Patient Out-of-Pkt: ${stats['total_patient_oop']:,.2f}",
            f"  Uninsured Gross Exposure:${stats['uninsured_gross_exposure']:,.2f}",
            "",
            "  Payer Mix Breakdown:",
        ]
    )
    for ins_type, count in stats["insurance_type_counts"].items():
        lines.append(f"    - {ins_type:<40} {count:>4} patients")

    lines.extend(
        [
            "",
            "4. CLINICAL CASE MIX (INJURY VS. ILLNESS VS. OTHER)",
            "-" * 78,
        ]
    )
    for cat, count in stats["ailment_category_counts"].items():
        lines.append(f"  {cat:<42} {count:>4} patients")

    if stats["injury_subtype_counts"]:
        lines.append("\n  Injury Subtypes:")
        for subtype, count in stats["injury_subtype_counts"].items():
            lines.append(f"    - {subtype:<40} {count:>4}")

    if stats["illness_subtype_counts"]:
        lines.append("\n  Illness Subtypes:")
        for subtype, count in stats["illness_subtype_counts"].items():
            lines.append(f"    - {subtype:<40} {count:>4}")

    lines.extend(
        [
            "",
            "5. TRIAGE ACUITY (ESI 1-5) & TOP TREATMENTS NEEDED",
            "-" * 78,
        ]
    )
    for lvl in range(1, 6):
        lines.append(f"  {TRIAGE_LEVELS[lvl]:<42} {stats['triage_counts'].get(lvl, 0):>4}")

    lines.append("\n  Treatments Ordered:")
    for treat, count in stats["treatment_counts"].items():
        lines.append(f"    - {treat:<40} {count:>4}")

    lines.append("\n" + "=" * 78)

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path
    except OSError as exc:
        raise PersistenceError(
            f"Failed to export executive summary report to '{path}': {exc}"
        ) from exc


def generate_analytics_charts(
    hospital: HospitalSystem, output_dir: Path, analytics: dict[str, Any] | None = None
) -> list[Path]:
    """Generate Matplotlib PNG charts visualizing 300-bed occupancy and clinical/payer mix.

    Uses the non-interactive 'Agg' backend so chart generation works safely in
    headless terminals, CI environments, and desktop systems without blocking.
    """
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise PersistenceError(
            "Matplotlib is required to generate charts. Install it via: "
            "pip install -r requirements.txt"
        ) from exc

    stats = analytics if analytics is not None else hospital.compute_analytics()
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    created_files: list[Path] = []

    # -------------------------------------------------------------------------
    # Chart 1: 300-Bed Ward Occupancy Stacked Bar Chart
    # -------------------------------------------------------------------------
    wards = list(stats["ward_summary"].keys())
    occupied = [stats["ward_summary"][w]["occupied"] for w in wards]
    cleaning = [stats["ward_summary"][w]["cleaning"] for w in wards]
    maintenance = [stats["ward_summary"][w]["maintenance"] for w in wards]
    available = [stats["ward_summary"][w]["available"] for w in wards]

    fig, ax = plt.subplots(figsize=(11, 6))
    y_pos = list(range(len(wards)))

    b1 = ax.barh(y_pos, occupied, color="#2563EB", label="Occupied")
    left_clean = occupied
    ax.barh(y_pos, cleaning, left=left_clean, color="#F59E0B", label="Cleaning/Turnover")
    left_maint = [o + c for o, c in zip(occupied, cleaning)]
    ax.barh(y_pos, maintenance, left=left_maint, color="#6B7280", label="Maintenance")
    left_avail = [m + mt for m, mt in zip(left_maint, maintenance)]
    ax.barh(y_pos, available, left=left_avail, color="#10B981", label="Available")

    ax.set_yticks(y_pos)
    ax.set_yticklabels([f"{w} ({stats['ward_summary'][w]['total']} beds)" for w in wards])
    ax.invert_yaxis()
    ax.set_xlabel("Number of Beds")
    ax.set_title(
        f"{stats['facility_name']} - 300-Bed Facility Occupancy "
        f"({stats['occupied_beds']}/{stats['total_beds']} Occupied | {stats['occupancy_pct']:.1f}%)",
        fontsize=12,
        fontweight="bold",
    )
    max_beds = max(stats["ward_summary"][w]["total"] for w in wards)
    ax.set_xlim(0, max_beds + 18)
    ax.legend(loc="lower right")
    ax.grid(axis="x", linestyle="--", alpha=0.4)

    for idx, bar in enumerate(b1):
        pct = stats["ward_summary"][wards[idx]]["occupancy_pct"]
        total_w = stats["ward_summary"][wards[idx]]["total"]
        ax.text(
            total_w + 1.2,
            bar.get_y() + bar.get_height() / 2,
            f"{pct:.0f}% full",
            va="center",
            fontsize=9,
            fontweight="bold",
        )

    fig.tight_layout()
    chart1_path = out_dir / "ward_occupancy_chart.png"
    fig.savefig(chart1_path, dpi=150)
    plt.close(fig)
    created_files.append(chart1_path)

    # -------------------------------------------------------------------------
    # Chart 2: 2x2 Clinical & Insurance Executive Dashboard
    # -------------------------------------------------------------------------
    fig2, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig2.suptitle(
        f"{stats['facility_name']} - Clinical & Insurance Analytics Dashboard",
        fontsize=14,
        fontweight="bold",
    )

    # Panel A: Ailment Categories (Injury vs. Illness vs. Other)
    ax_a = axes[0, 0]
    cat_items = list(stats["ailment_category_counts"].items())
    if cat_items:
        labels_a = [k for k, _ in cat_items]
        vals_a = [v for _, v in cat_items]
        ax_a.pie(
            vals_a,
            labels=labels_a,
            autopct="%1.1f%%",
            startangle=140,
            colors=["#3B82F6", "#EF4444", "#8B5CF6"][: len(vals_a)],
        )
    ax_a.set_title("Active Inpatients by Ailment Category")

    # Panel B: Insurance Coverage & Top Payer Types
    ax_b = axes[0, 1]
    ins_items = list(stats["insurance_type_counts"].items())[:7]
    if ins_items:
        labels_b = [k for k, _ in ins_items]
        vals_b = [v for _, v in ins_items]
        colors_b = [
            "#EF4444" if ("Uninsured" in k or "Charity" in k or "Pending" in k) else "#0EA5E9"
            for k, _ in ins_items
        ]
        ax_b.barh(labels_b, vals_b, color=colors_b)
        ax_b.invert_yaxis()
        ax_b.set_xlabel("Active Patients")
    ax_b.set_title(
        f"Insurance Payer Mix ({stats['insured_active']} Insured vs. {stats['uninsured_active']} Uninsured)"
    )

    # Panel C: Triage Acuity Distribution (ESI 1-5)
    ax_c = axes[1, 0]
    esi_labels = [f"ESI-{i}" for i in range(1, 6)]
    esi_vals = [stats["triage_counts"].get(i, 0) for i in range(1, 6)]
    esi_colors = ["#DC2626", "#F97316", "#EAB308", "#22C55E", "#38BDF8"]
    ax_c.bar(esi_labels, esi_vals, color=esi_colors)
    ax_c.set_ylabel("Active Patients")
    ax_c.set_title("Triage Acuity Level Distribution (ESI 1-5)")
    ax_c.grid(axis="y", linestyle="--", alpha=0.4)

    # Panel D: Top Treatments Needed
    ax_d = axes[1, 1]
    treat_items = list(stats["treatment_counts"].items())[:7]
    if treat_items:
        labels_d = [k for k, _ in treat_items]
        vals_d = [v for _, v in treat_items]
        ax_d.barh(labels_d, vals_d, color="#6366F1")
        ax_d.invert_yaxis()
        ax_d.set_xlabel("Active Patients")
    ax_d.set_title("Top Treatments Needed")

    fig2.tight_layout(rect=[0, 0, 1, 0.96])
    chart2_path = out_dir / "clinical_insurance_dashboard.png"
    fig2.savefig(chart2_path, dpi=150)
    plt.close(fig2)
    created_files.append(chart2_path)

    return created_files
