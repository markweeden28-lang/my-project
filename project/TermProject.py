"""MedTrack 300 — Hospital Admission & 300-Bed Facility Management System.

Main application entry point for the Python Term Project. Demonstrates:
1. Python data manipulation (comprehensions, aggregations, filtering, sorting)
2. Control structures (menu loops, match/case dispatch, conditional workflows)
3. Object-Oriented Programming (polymorphic Ailment hierarchy, domain models)
4. Error handling & graceful recovery (custom exceptions, input validation,
   in-memory rollback on F3 cancel, and corrupt-file backups)
5. File handling (atomic JSON persistence, CSV import/export, text reports)
6. Third-party libraries (Rich terminal UI, Matplotlib analytics charts, Pytest)

Global Keyboard Navigation (All Menus & Submenus):
    F1 (or type F1 / F-1 + Enter) -> Save changes & Return to Main Menu (Save & Exit on Main Menu)
    F3 (or type F3 / F-3 + Enter) -> Quit / Discard unsaved changes & Return to Main Menu

Run with:
    py TermProject.py
"""

from __future__ import annotations

import os
import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional, Sequence

try:
    from rich import box
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
except ImportError:
    print(
        "Missing required library 'rich'. Please install dependencies first:\n"
        "    pip install -r requirements.txt"
    )
    sys.exit(1)

if os.name == "nt":
    import msvcrt  # Windows raw keystroke support for physical F1 / F3 keys

from hospital_system import HospitalSystem
from models import (
    ADMISSION_SOURCES,
    BLOOD_TYPES,
    CODE_STATUSES,
    DIET_ORDERS,
    DISCHARGE_DISPOSITIONS,
    ILLNESS_ONSET_TYPES,
    ILLNESS_TYPES,
    INJURY_SEVERITIES,
    INJURY_TYPES,
    INSURED_TYPES,
    ISOLATION_PRECAUTIONS,
    OTHER_CONDITION_TYPES,
    SEX_OPTIONS,
    TREATMENT_CATEGORIES,
    TRIAGE_LEVELS,
    UNINSURED_TYPES,
    WARD_CONFIG,
    AdmissionRecord,
    Ailment,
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
from reports import (
    export_census_csv,
    export_executive_summary_txt,
    export_insurance_billing_csv,
    generate_analytics_charts,
)
from sample_data import populate_sample_hospital_data

console = Console()
EXPORTS_DIR = Path(__file__).resolve().parent / "exports"


# =============================================================================
# Menu Navigation Hotkey Signals (F1 = Save & Return, F3 = Quit & Return)
# =============================================================================

class SaveAndReturnSignal(Exception):
    """Raised when the user presses F1 (or enters F1/F-1) to save and return."""


class QuitAndReturnSignal(Exception):
    """Raised when the user presses F3 (or enters F3/F-3) to quit/discard and return."""


# =============================================================================
# Top-Level Validation, Hotkey Input & Formatting Functions (Same Level as main)
# =============================================================================

def validate_date_input(raw_date: str) -> str:
    """Validate and normalize a YYYY-MM-DD date string that is not in the future."""
    cleaned = raw_date.strip()
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d").date()
    except ValueError as exc:
        raise InvalidAdmissionDataError(
            f"Invalid date '{raw_date}'. Please use YYYY-MM-DD format (e.g., 1988-04-15)."
        ) from exc
    if parsed > date.today():
        raise InvalidAdmissionDataError("Date cannot be in the future.")
    return parsed.isoformat()


def validate_positive_float(
    raw_value: str, field_name: str, allow_zero: bool = True
) -> float:
    """Parse and validate a non-negative (or strictly positive) floating-point number."""
    try:
        value = float(raw_value.strip().replace("$", "").replace(",", ""))
    except ValueError as exc:
        raise InvalidAdmissionDataError(
            f"{field_name} must be a valid number (received '{raw_value}')."
        ) from exc
    if allow_zero and value < 0:
        raise InvalidAdmissionDataError(f"{field_name} cannot be negative.")
    if not allow_zero and value <= 0:
        raise InvalidAdmissionDataError(f"{field_name} must be greater than zero.")
    return round(value, 2)


def validate_positive_int(
    raw_value: str,
    field_name: str,
    min_value: int = 1,
    max_value: int = 1000,
) -> int:
    """Parse and validate an integer constrained to [min_value, max_value]."""
    try:
        value = int(raw_value.strip())
    except ValueError as exc:
        raise InvalidAdmissionDataError(
            f"{field_name} must be a whole number (received '{raw_value}')."
        ) from exc
    if not (min_value <= value <= max_value):
        raise InvalidAdmissionDataError(
            f"{field_name} must be between {min_value} and {max_value}."
        )
    return value


def read_hotkey_input(prompt_text: str, default: Optional[str] = None) -> str:
    """Read user input with instant support for F1 (Save & Return) and F3 (Quit & Return).

    Supports both:
    - Physical F1 / F3 keys on interactive Windows terminals (via msvcrt.getwch)
    - Typing 'F1' / 'F-1' or 'F3' / 'F-3' followed by Enter on any terminal or piped stdin
    """
    default_suffix = f" ({default})" if default is not None and default != "" else ""
    display_prompt = f"{prompt_text}{default_suffix}: "

    if os.name == "nt" and sys.stdin.isatty():
        sys.stdout.write(display_prompt)
        sys.stdout.flush()
        buf: list[str] = []

        while True:
            ch = msvcrt.getwch()

            # Extended Windows scan codes (F1 = ';', F3 = '=')
            if ch in ("\x00", "\xe0"):
                scan = msvcrt.getwch()
                if scan == ";":
                    sys.stdout.write(" [F1: Save & Return]\n")
                    sys.stdout.flush()
                    raise SaveAndReturnSignal()
                if scan == "=":
                    sys.stdout.write(" [F3: Quit & Return]\n")
                    sys.stdout.flush()
                    raise QuitAndReturnSignal()
                continue

            # ANSI / VT escape sequences (e.g., Windows Terminal F1=\x1bOP, F3=\x1bOR)
            if ch == "\x1b":
                seq = ""
                time.sleep(0.01)
                while msvcrt.kbhit():
                    seq += msvcrt.getwch()
                if seq in ("OP", "[11~"):
                    sys.stdout.write(" [F1: Save & Return]\n")
                    sys.stdout.flush()
                    raise SaveAndReturnSignal()
                if seq in ("OR", "[13~"):
                    sys.stdout.write(" [F3: Quit & Return]\n")
                    sys.stdout.flush()
                    raise QuitAndReturnSignal()
                continue

            # Enter submits line
            if ch in ("\r", "\n"):
                sys.stdout.write("\n")
                sys.stdout.flush()
                break

            # Ctrl+C / Ctrl+Z / Ctrl+D
            if ch == "\x03":
                sys.stdout.write("\n")
                sys.stdout.flush()
                raise KeyboardInterrupt()
            if ch in ("\x04", "\x1a"):
                sys.stdout.write("\n")
                sys.stdout.flush()
                raise EOFError()

            # Backspace
            if ch in ("\x08", "\x7f"):
                if buf:
                    buf.pop()
                    sys.stdout.write("\b \b")
                    sys.stdout.flush()
                continue

            # Normal printable character
            if ch.isprintable():
                buf.append(ch)
                sys.stdout.write(ch)
                sys.stdout.flush()

        raw = "".join(buf).strip()
    else:
        # Non-TTY fallback (pytest, automated scripts, or non-Windows shells)
        raw = input(display_prompt).strip()

    normalized = raw.upper()
    if normalized in ("F1", "F-1"):
        raise SaveAndReturnSignal()
    if normalized in ("F3", "F-3"):
        raise QuitAndReturnSignal()

    if raw == "" and default is not None:
        return default
    return raw


def _print_hotkey_bar(is_main_menu: bool = False) -> None:
    """Display the persistent F1 / F3 navigation bar on every menu and submenu."""
    if is_main_menu:
        text = (
            "[bold green][F1][/bold green] Save & Exit   |   "
            "[bold red][F3][/bold red] Quit Without Saving   "
            "[dim](Press F1/F3 key or type F1/F3 + Enter)[/dim]"
        )
    else:
        text = (
            "[bold green][F1][/bold green] Save & Return to Main Menu   |   "
            "[bold red][F3][/bold red] Quit & Return (Discard)   "
            "[dim](Press F1/F3 key or type F1/F3 + Enter)[/dim]"
        )
    console.print(Panel(text, box=box.MINIMAL_DOUBLE_HEAD, border_style="dim cyan"))


def _prompt_confirm(label: str, default: bool = True) -> bool:
    """Ask a Yes/No question while honoring instant F1 and F3 hotkeys."""
    default_hint = "y" if default else "n"
    while True:
        ans = read_hotkey_input(f"{label} [y/n]", default=default_hint).strip().lower()
        if ans in ("y", "yes"):
            return True
        if ans in ("n", "no"):
            return False
        console.print("[red]Please enter 'y' or 'n' (or press F1 to Save & Return, F3 to Quit & Return).[/red]")


def _await_submenu_exit(
    hospital: HospitalSystem,
    action_label: str = "Press [F1] Save & Return  |  [F3] Quit & Return",
    allow_repeat: bool = False,
) -> bool:
    """Wait at the bottom of a submenu for F1 (Save & Return) or F3 (Quit & Return).

    Returns True only if allow_repeat=True and the user chose to repeat ('R').
    Otherwise handles saving (on F1) or returning directly (on F3) and returns False.
    """
    extra = "  |  [R] Run Again" if allow_repeat else ""
    while True:
        try:
            resp = read_hotkey_input(f"{action_label}{extra}", default="F1").strip().upper()
            if allow_repeat and resp == "R":
                return True
            console.print("[dim]Use F1 to Save & Return or F3 to Quit & Return.[/dim]")
        except SaveAndReturnSignal:
            hospital.save_to_file()
            console.print("[green]Saved hospital records. Returning to Main Menu.[/green]")
            return False
        except QuitAndReturnSignal:
            console.print("[yellow]Returning to Main Menu without saving.[/yellow]")
            return False


def _prompt_choice(
    title: str, options: Sequence[str], default_index: int = 1
) -> str:
    """Display a numbered menu of choices and return the selected option string."""
    console.print(f"\n[bold cyan]{title}[/bold cyan]")
    for idx, option in enumerate(options, start=1):
        console.print(f"  [bold]{idx}.[/bold] {option}")
    while True:
        raw = read_hotkey_input("Select option number", default=str(default_index))
        try:
            chosen = validate_positive_int(raw, "Selection", 1, len(options))
            return options[chosen - 1]
        except InvalidAdmissionDataError as exc:
            console.print(f"[red]{exc}[/red]")


def _prompt_validated_int(
    label: str, min_value: int, max_value: int, default: Optional[int] = None
) -> int:
    """Prompt repeatedly until the user supplies a valid integer within bounds."""
    while True:
        raw = read_hotkey_input(label, default=str(default) if default is not None else None)
        try:
            return validate_positive_int(raw, label, min_value, max_value)
        except InvalidAdmissionDataError as exc:
            console.print(f"[red]{exc}[/red]")


def _prompt_validated_float(
    label: str,
    allow_zero: bool = True,
    min_value: Optional[float] = None,
    max_value: Optional[float] = None,
    default: Optional[float] = None,
) -> float:
    """Prompt repeatedly until the user supplies a valid floating-point number."""
    while True:
        raw = read_hotkey_input(label, default=str(default) if default is not None else None)
        try:
            val = validate_positive_float(raw, label, allow_zero=allow_zero)
            if min_value is not None and val < min_value:
                raise InvalidAdmissionDataError(f"{label} must be at least {min_value}.")
            if max_value is not None and val > max_value:
                raise InvalidAdmissionDataError(f"{label} must be at most {max_value}.")
            return val
        except InvalidAdmissionDataError as exc:
            console.print(f"[red]{exc}[/red]")


def _format_triage_badge(acuity: int) -> str:
    """Return a Rich-styled severity badge for ESI triage acuity levels 1-5."""
    styles = {
        1: "[bold white on red] ESI-1 [/bold white on red]",
        2: "[bold black on dark_orange] ESI-2 [/bold black on dark_orange]",
        3: "[bold black on yellow] ESI-3 [/bold black on yellow]",
        4: "[bold white on green] ESI-4 [/bold white on green]",
        5: "[bold white on blue] ESI-5 [/bold white on blue]",
    }
    return styles.get(acuity, f"ESI-{acuity}")


def _occupancy_bar(pct: float, width: int = 14) -> str:
    """Render a color-coded Unicode progress bar representing bed occupancy."""
    filled = int(round((pct / 100.0) * width))
    filled = max(0, min(width, filled))
    bar = "█" * filled + "░" * (width - filled)
    color = "red" if pct >= 90.0 else ("yellow" if pct >= 75.0 else "green")
    return f"[{color}]{bar}[/{color}] {pct:5.1f}%"


def _print_admissions_table(records: list[AdmissionRecord], title: str) -> None:
    """Render a compact, readable Rich table of hospital admission records."""
    if not records:
        console.print("[yellow]No matching admission records found.[/yellow]")
        return

    table = Table(title=title, box=box.ROUNDED, show_lines=False)
    table.add_column("Adm ID", style="bold cyan", no_wrap=True)
    table.add_column("Bed / Ward", no_wrap=True)
    table.add_column("Acuity", no_wrap=True)
    table.add_column("Patient (Age/Sex)")
    table.add_column("Insurance")
    table.add_column("Ailment (Type)")
    table.add_column("Treatment Needed")
    table.add_column("Status", no_wrap=True)

    for rec in records[:40]:
        ins_label = (
            f"[green]Insured[/green] ({rec.insurance.insurance_type[:18]})"
            if rec.insurance.has_insurance
            else f"[red]Uninsured[/red] ({rec.insurance.insurance_type[:16]})"
        )
        iso_tag = " [bold magenta][ISO][/bold magenta]" if rec.ailment.requires_isolation else ""
        status_style = "green" if rec.is_active else "dim"
        table.add_row(
            rec.admission_id,
            f"{rec.bed_id} ({rec.ward_code})",
            _format_triage_badge(rec.triage_acuity),
            f"{rec.patient.full_name} ({rec.patient.age}{rec.patient.sex[0]})",
            ins_label,
            f"{rec.ailment.category}: {rec.ailment.subtype[:22]}{iso_tag}",
            rec.treatment.treatment_needed[:24],
            f"[{status_style}]{rec.status}[/{status_style}]",
        )

    console.print(table)
    if len(records) > 40:
        console.print(
            f"[dim]Showing first 40 of {len(records)} matching records. "
            "Use filters or Export CSV to view all records.[/dim]"
        )


def _print_patient_chart(rec: AdmissionRecord) -> None:
    """Display the full clinical, insurance, bed, treatment, and billing chart."""
    vital_flags = rec.vitals.abnormal_flags()
    vitals_alert = (
        f"[bold red]ALERTS: {', '.join(vital_flags)}[/bold red]"
        if vital_flags
        else "[green]Within normal limits[/green]"
    )
    ins_status = (
        "[bold green]INSURED[/bold green]"
        if rec.insurance.has_insurance
        else "[bold red]UNINSURED / SELF-PAY[/bold red]"
    )

    body = (
        f"[bold]Admission ID:[/bold] {rec.admission_id}   "
        f"[bold]Status:[/bold] {rec.status}   "
        f"[bold]Triage:[/bold] {_format_triage_badge(rec.triage_acuity)} {TRIAGE_LEVELS[rec.triage_acuity]}\n"
        f"[bold]Ward / Bed:[/bold] {rec.ward_code} ({WARD_CONFIG[rec.ward_code]['name']}) - Bed [cyan]{rec.bed_id}[/cyan]\n"
        f"[bold]Source:[/bold] {rec.admission_source}   "
        f"[bold]Admitted:[/bold] {rec.admit_timestamp}   "
        f"[bold]LOS:[/bold] {rec.length_of_stay_days} day(s) (Est. {rec.treatment.estimated_los_days}d)\n"
        + (
            f"[bold]Discharged:[/bold] {rec.discharge_timestamp}   "
            f"[bold]Disposition:[/bold] {rec.discharge_disposition}\n"
            if rec.discharge_timestamp
            else ""
        )
        + "\n[bold underline cyan]PATIENT DEMOGRAPHICS[/bold underline cyan]\n"
        f"  Name: {rec.patient.full_name} ({rec.patient.patient_id}) | "
        f"DOB: {rec.patient.date_of_birth} (Age {rec.patient.age}) | "
        f"Sex: {rec.patient.sex} | Blood: {rec.patient.blood_type}\n"
        f"  Phone: {rec.patient.phone or 'N/A'} | Address: {rec.patient.address or 'N/A'}\n"
        f"  Emergency Contact: {rec.patient.emergency_contact_name or 'N/A'} "
        f"({rec.patient.emergency_contact_relation or 'N/A'}) - {rec.patient.emergency_contact_phone or 'N/A'}\n"
        f"  Allergies: [yellow]{', '.join(rec.patient.allergies)}[/yellow] | "
        f"Chronic Conditions: {', '.join(rec.patient.chronic_conditions) or 'None reported'}\n"
        "\n[bold underline cyan]INSURANCE & BILLING[/bold underline cyan]\n"
        f"  Status: {ins_status} | Type: {rec.insurance.insurance_type}\n"
        f"  Provider: {rec.insurance.provider_name} | Policy #: {rec.insurance.policy_number} | "
        f"Group #: {rec.insurance.group_number}\n"
        f"  Pre-Auth: {rec.insurance.pre_auth_status} | Copay: ${rec.insurance.copay_amount:,.2f} | "
        f"Deductible Rem: ${rec.insurance.deductible_remaining:,.2f}\n"
        f"  Est. Gross Charges: [bold]${rec.estimated_gross_charges:,.2f}[/bold] | "
        f"Est. Payer Coverage: [green]${rec.estimated_insurer_payment:,.2f}[/green] | "
        f"Est. Patient OOP: [yellow]${rec.estimated_patient_responsibility:,.2f}[/yellow]\n"
        "\n[bold underline cyan]CLINICAL ASSESSMENT & AILMENT[/bold underline cyan]\n"
        f"  {rec.ailment.clinical_summary()}\n"
        f"  Chief Complaint: {rec.ailment.chief_complaint}\n"
        f"  Vitals: {rec.vitals}  ->  {vitals_alert}\n"
        "\n[bold underline cyan]TREATMENT PLAN & ORDERS[/bold underline cyan]\n"
        f"  Attending Physician: {rec.treatment.attending_physician} | "
        f"Code Status: {rec.treatment.code_status} | Diet: {rec.treatment.diet_order}\n"
        f"  Treatment Needed: [bold]{rec.treatment.treatment_needed}[/bold]\n"
        f"  Details: {rec.treatment.treatment_details}\n"
        f"  Medications: {', '.join(rec.treatment.medications_ordered) or 'None'}\n"
        f"  Diagnostic Tests: {', '.join(rec.treatment.diagnostic_tests) or 'None'}"
    )
    console.print(Panel(body, title=f"Patient Chart - {rec.admission_id}", border_style="cyan"))

    if rec.progress_notes:
        notes_table = Table(title="Clinical & Administrative Progress Notes", box=box.SIMPLE)
        notes_table.add_column("Timestamp", style="dim", no_wrap=True)
        notes_table.add_column("Author", style="cyan", no_wrap=True)
        notes_table.add_column("Note")
        for entry in rec.progress_notes[-10:]:
            notes_table.add_row(entry["timestamp"], entry["author"], entry["note"])
        console.print(notes_table)


# =============================================================================
# Top-Level Workflow Functions (Required Same Indentation Level as main)
# =============================================================================

def display_bed_board(hospital: HospitalSystem) -> None:
    """Display the live 300-bed occupancy dashboard broken down across all 8 wards."""
    _print_hotkey_bar()
    stats = hospital.compute_analytics()
    alert_color = (
        "bold red"
        if stats["occupancy_pct"] >= 95.0
        else ("bold yellow" if stats["occupancy_pct"] >= 85.0 else "bold green")
    )

    header = (
        f"[bold white]{stats['facility_name']}[/bold white] — 300-Bed Live Capacity Board\n"
        f"Occupied: [bold blue]{stats['occupied_beds']}[/bold blue]/{stats['total_beds']} "
        f"({stats['occupancy_pct']:.1f}%)   |   "
        f"Available: [bold green]{stats['available_beds']}[/bold green] "
        f"([magenta]{stats['iso_available_beds']} ISO[/magenta])   |   "
        f"Cleaning: [yellow]{stats['cleaning_beds']}[/yellow]   |   "
        f"Maint: [dim]{stats['maintenance_beds']}[/dim]\n"
        f"Status: [{alert_color}]{stats['capacity_alert']}[/{alert_color}]   |   "
        f"Active Isolation Cases: [magenta]{stats['isolation_active_count']}[/magenta]   |   "
        f"Abnormal Vitals Alerts: [red]{stats['abnormal_vitals_count']}[/red]"
    )
    console.print(Panel(header, border_style="blue"))

    table = Table(title="Ward-by-Ward Bed Capacity (Total = 300 Beds)", box=box.ROUNDED)
    table.add_column("Ward", style="bold cyan", no_wrap=True)
    table.add_column("Department")
    table.add_column("Occupied", justify="right", style="blue")
    table.add_column("Avail", justify="right", style="green")
    table.add_column("ISO Avail", justify="right", style="magenta")
    table.add_column("Cleaning", justify="right", style="yellow")
    table.add_column("Maint", justify="right", style="dim")
    table.add_column("Capacity", justify="right")
    table.add_column("Utilization")

    for ward_code, w in stats["ward_summary"].items():
        table.add_row(
            ward_code,
            str(w["name"]),
            str(w["occupied"]),
            str(w["available"]),
            str(w["iso_available"]),
            str(w["cleaning"]),
            str(w["maintenance"]),
            str(w["total"]),
            _occupancy_bar(float(w["occupancy_pct"])),
        )
    console.print(table)
    _await_submenu_exit(hospital)


def _commit_admission_draft(
    hospital: HospitalSystem, draft: dict[str, Any]
) -> Optional[AdmissionRecord]:
    """Build domain objects from an intake draft, admit the patient, and save to disk."""
    if not draft.get("full_name"):
        hospital.save_to_file()
        console.print(
            "[yellow]No patient name entered yet — facility state saved without creating an admission.[/yellow]"
        )
        return None

    patient = draft.get("patient") or Patient(
        patient_id=draft["mrn"],
        full_name=draft["full_name"],
        date_of_birth=draft.get("dob", "1985-06-15"),
        sex=draft.get("sex", SEX_OPTIONS[0]),
        blood_type=draft.get("blood_type", "Unknown"),
        phone=draft.get("phone", ""),
        address=draft.get("address", ""),
        emergency_contact_name=draft.get("ec_name", ""),
        emergency_contact_relation=draft.get("ec_rel", ""),
        emergency_contact_phone=draft.get("ec_phone", ""),
        allergies=draft.get("allergies"),
        chronic_conditions=draft.get("chronic"),
    )

    insurance = draft.get("insurance") or InsuranceInfo(
        has_insurance=False,
        insurance_type=UNINSURED_TYPES[0],
        provider_name="Self-Pay",
    )

    ailment = draft.get("ailment") or IllnessAilment(
        illness_type="Other Illness",
        onset_type="Acute",
        is_contagious=False,
        isolation_precaution="None",
        chief_complaint=draft.get("chief_complaint", "Admitted for clinical evaluation"),
        primary_diagnosis=draft.get("primary_dx", "Pending clinical workup"),
        icd10_code=draft.get("icd10", "R69"),
    )

    vitals = draft.get("vitals") or VitalSigns(120, 78, 80, 98.6, 16, 98)

    treatment = draft.get("treatment") or TreatmentPlan(
        treatment_needed="Diagnostic Workup & Observation",
        treatment_details=f"Inpatient workup for {ailment.primary_diagnosis}",
        attending_physician="Dr. Elena Vance, MD",
        estimated_los_days=2,
    )

    record = hospital.admit_patient(
        patient=patient,
        insurance=insurance,
        ailment=ailment,
        vitals=vitals,
        treatment=treatment,
        triage_acuity=int(draft.get("triage_acuity", 3)),
        admission_source=str(draft.get("admission_source", ADMISSION_SOURCES[0])),
        preferred_ward=draft.get("preferred_ward"),
        specific_bed_id=draft.get("specific_bed"),
    )
    hospital.save_to_file()
    console.print(
        f"\n[bold green]SAVED (F1):[/bold green] Admitted {record.patient.full_name} "
        f"({record.admission_id}) to [cyan]{record.bed_id}[/cyan] in {record.ward_code}."
    )
    _print_patient_chart(record)
    return record


def admit_new_patient(hospital: HospitalSystem) -> Optional[AdmissionRecord]:
    """Run the guided intake workflow to admit a patient into one of the 300 beds.

    Press F1 at any step (after entering Patient Name) to Save & Return immediately,
    or press F3 at any step to Quit & Discard the draft and return to the Main Menu.
    """
    _print_hotkey_bar()
    console.print(
        Panel(
            "[bold]New Hospital Admission Intake[/bold]\n"
            "Capture demographics, insurance verification, injury/illness classification, "
            "vitals, treatment plan, and automatic bed assignment.\n"
            "[dim]Press F1 anytime (once name is entered) to Save & Return, or F3 to Quit & Discard.[/dim]",
            border_style="green",
        )
    )

    if not hospital.get_available_beds():
        console.print(
            "[bold red]FACILITY FULL:[/bold red] No available beds out of 300. "
            "Clear EVS cleaning beds or discharge a patient first."
        )
        _await_submenu_exit(hospital)
        return None

    snapshot = hospital.create_snapshot()
    draft: dict[str, Any] = {"mrn": hospital.generate_mrn()}

    try:
        # 1. Patient Demographics
        console.print("\n[bold underline]Step 1 of 5: Patient Demographics[/bold underline]")
        draft["mrn"] = read_hotkey_input(
            "Medical Record Number (MRN)", default=draft["mrn"]
        ).strip().upper()

        full_name = ""
        while not full_name:
            full_name = read_hotkey_input("Patient Full Name").strip()
            if not full_name:
                console.print("[red]Full name is required (or press F3 to Quit & Return).[/red]")
        draft["full_name"] = full_name

        while True:
            raw_dob = read_hotkey_input("Date of Birth (YYYY-MM-DD)", default="1985-06-15")
            try:
                draft["dob"] = validate_date_input(raw_dob)
                break
            except InvalidAdmissionDataError as exc:
                console.print(f"[red]{exc}[/red]")

        draft["sex"] = _prompt_choice("Patient Sex", SEX_OPTIONS, default_index=1)
        draft["blood_type"] = _prompt_choice("Blood Type", BLOOD_TYPES, default_index=7)
        draft["phone"] = read_hotkey_input("Phone Number", default="555-014-8820")
        draft["address"] = read_hotkey_input("Home Address", default="412 Maple Street, Metro City")
        draft["ec_name"] = read_hotkey_input("Emergency Contact Name", default="Jordan Doe")
        draft["ec_rel"] = read_hotkey_input("Emergency Contact Relationship", default="Spouse")
        draft["ec_phone"] = read_hotkey_input("Emergency Contact Phone", default="555-019-4410")
        raw_allergies = read_hotkey_input(
            "Known Allergies (comma-separated, or blank for NKDA)", default=""
        )
        draft["allergies"] = [a.strip() for a in raw_allergies.split(",") if a.strip()] or None
        raw_chronic = read_hotkey_input(
            "Chronic Conditions (comma-separated, optional)", default=""
        )
        draft["chronic"] = [c.strip() for c in raw_chronic.split(",") if c.strip()] or None

        patient = Patient(
            patient_id=draft["mrn"],
            full_name=draft["full_name"],
            date_of_birth=draft["dob"],
            sex=draft["sex"],
            blood_type=draft["blood_type"],
            phone=draft["phone"],
            address=draft["address"],
            emergency_contact_name=draft["ec_name"],
            emergency_contact_relation=draft["ec_rel"],
            emergency_contact_phone=draft["ec_phone"],
            allergies=draft["allergies"],
            chronic_conditions=draft["chronic"],
        )
        draft["patient"] = patient

        # 2. Insurance & Financial Coverage
        console.print("\n[bold underline]Step 2 of 5: Insurance & Payer Verification[/bold underline]")
        has_insurance = _prompt_confirm("Does the patient have health insurance?", default=True)
        if has_insurance:
            ins_type = _prompt_choice("Insurance Type", INSURED_TYPES, default_index=1)
            provider = read_hotkey_input("Insurance Provider / Carrier", default="BlueCross BlueShield")
            policy_num = read_hotkey_input("Policy Number", default="POL-884210")
            group_num = read_hotkey_input("Group Number", default="GRP-4420")
            copay = _prompt_validated_float("Copay Amount ($)", allow_zero=True, default=250.0)
            deductible = _prompt_validated_float(
                "Remaining Annual Deductible ($)", allow_zero=True, default=1000.0
            )
            pre_auth = _prompt_choice(
                "Pre-Authorization Status",
                ["Approved", "Pending", "Not Required", "Denied"],
                default_index=1,
            )
        else:
            ins_type = _prompt_choice(
                "Uninsured / Financial Assistance Classification",
                UNINSURED_TYPES,
                default_index=1,
            )
            provider = "Self-Pay" if ins_type == "Uninsured / Self-Pay" else ins_type
            policy_num = "N/A"
            group_num = "N/A"
            copay = 0.0
            deductible = 0.0
            pre_auth = "N/A"

        draft["insurance"] = InsuranceInfo(
            has_insurance=has_insurance,
            insurance_type=ins_type,
            provider_name=provider,
            policy_number=policy_num,
            group_number=group_num,
            copay_amount=copay,
            deductible_remaining=deductible,
            pre_auth_status=pre_auth,
        )

        # 3. Clinical Ailment Classification (Injury vs. Illness vs. Other)
        console.print("\n[bold underline]Step 3 of 5: Ailment, Injury/Illness & Triage[/bold underline]")
        ailment_category = _prompt_choice(
            "Ailment Category",
            ["Injury", "Illness", "Maternity / Surgical / Behavioral"],
            default_index=1,
        )

        chief_complaint = ""
        while not chief_complaint:
            chief_complaint = read_hotkey_input("Chief Complaint (reason for visit)").strip()
        draft["chief_complaint"] = chief_complaint

        primary_dx = ""
        while not primary_dx:
            primary_dx = read_hotkey_input("Primary Diagnosis").strip()
        draft["primary_dx"] = primary_dx

        icd10 = read_hotkey_input("ICD-10 Code (optional)", default="R69").strip().upper()
        draft["icd10"] = icd10

        ailment: Ailment
        if ailment_category == "Injury":
            inj_type = _prompt_choice("Type of Injury", INJURY_TYPES, default_index=1)
            body_site = read_hotkey_input("Affected Body Site", default="Right Femur")
            mechanism = read_hotkey_input("Mechanism of Injury", default="Fall from standing height")
            severity = _prompt_choice("Injury Severity", INJURY_SEVERITIES, default_index=2)
            ailment = InjuryAilment(
                injury_type=inj_type,
                body_site=body_site,
                mechanism=mechanism,
                severity=severity,
                chief_complaint=chief_complaint,
                primary_diagnosis=primary_dx,
                icd10_code=icd10,
            )
        elif ailment_category == "Illness":
            ill_type = _prompt_choice("Type of Illness", ILLNESS_TYPES, default_index=1)
            onset = _prompt_choice("Onset Classification", ILLNESS_ONSET_TYPES, default_index=1)
            is_contagious = _prompt_confirm("Is the illness contagious / infectious?", default=False)
            iso_precaution = (
                _prompt_choice(
                    "Required Isolation Precaution",
                    ISOLATION_PRECAUTIONS[1:],
                    default_index=2,
                )
                if is_contagious
                else "None"
            )
            ailment = IllnessAilment(
                illness_type=ill_type,
                onset_type=onset,
                is_contagious=is_contagious,
                isolation_precaution=iso_precaution,
                chief_complaint=chief_complaint,
                primary_diagnosis=primary_dx,
                icd10_code=icd10,
            )
        else:
            cond_type = _prompt_choice(
                "Condition / Admission Type", OTHER_CONDITION_TYPES, default_index=1
            )
            req_mon = _prompt_confirm("Requires continuous clinical monitoring?", default=True)
            ailment = OtherConditionAilment(
                condition_type=cond_type,
                requires_monitoring=req_mon,
                chief_complaint=chief_complaint,
                primary_diagnosis=primary_dx,
                icd10_code=icd10,
            )
        draft["ailment"] = ailment

        triage_options = [f"{lvl} - {desc}" for lvl, desc in TRIAGE_LEVELS.items()]
        chosen_triage = _prompt_choice("Triage Acuity Level (ESI 1-5)", triage_options, default_index=3)
        draft["triage_acuity"] = int(chosen_triage.split(" - ")[0])
        draft["admission_source"] = _prompt_choice("Admission Source", ADMISSION_SOURCES, default_index=1)

        # 4. Admission Vital Signs
        console.print("\n[bold underline]Step 4 of 5: Admission Vital Signs[/bold underline]")
        sbp = _prompt_validated_int("Systolic BP (mmHg)", 40, 300, default=124)
        dbp = _prompt_validated_int("Diastolic BP (mmHg)", 20, 200, default=78)
        hr = _prompt_validated_int("Heart Rate (bpm)", 20, 260, default=84)
        temp_f = _prompt_validated_float(
            "Temperature (F)", allow_zero=False, min_value=85.0, max_value=112.0, default=98.6
        )
        rr = _prompt_validated_int("Respiratory Rate (breaths/min)", 4, 70, default=16)
        spo2 = _prompt_validated_int("Oxygen Saturation SpO2 (%)", 40, 100, default=98)
        vitals = VitalSigns(sbp, dbp, hr, temp_f, rr, spo2)
        draft["vitals"] = vitals

        flags = vitals.abnormal_flags()
        if flags:
            console.print(f"[bold red]Vital Signs Alert:[/bold red] {', '.join(flags)}")

        # 5. Treatment Plan & Smart Bed Assignment
        console.print("\n[bold underline]Step 5 of 5: Treatment Plan & Bed Assignment[/bold underline]")
        treatment_needed = _prompt_choice("Primary Treatment Needed", TREATMENT_CATEGORIES, default_index=2)
        treatment_details = read_hotkey_input(
            "Detailed Treatment Plan / Procedures",
            default=f"Standard inpatient protocol for {primary_dx}",
        )
        raw_meds = read_hotkey_input(
            "Medications Ordered (comma-separated)", default="Normal Saline IV, Acetaminophen"
        )
        meds = [m.strip() for m in raw_meds.split(",") if m.strip()]
        raw_tests = read_hotkey_input("Diagnostic Tests / Labs (comma-separated)", default="CBC, BMP")
        tests = [t.strip() for t in raw_tests.split(",") if t.strip()]
        diet_order = _prompt_choice("Diet Order", DIET_ORDERS, default_index=1)
        code_status = _prompt_choice("Code Status", CODE_STATUSES, default_index=1)
        physician = (
            read_hotkey_input("Attending Physician", default="Dr. Elena Vance, MD").strip()
            or "Dr. Elena Vance, MD"
        )
        est_los = _prompt_validated_int("Estimated Length of Stay (days)", 1, 365, default=3)

        draft["treatment"] = TreatmentPlan(
            treatment_needed=treatment_needed,
            treatment_details=treatment_details,
            attending_physician=physician,
            estimated_los_days=est_los,
            medications_ordered=meds,
            diagnostic_tests=tests,
            diet_order=diet_order,
            code_status=code_status,
        )

        # Clinical bed recommendation
        rec_ward, rec_bed = hospital.recommend_bed(
            ailment=ailment,
            patient_age=patient.age,
            triage_acuity=draft["triage_acuity"],
        )
        console.print(
            f"\n[bold green]Recommended Placement:[/bold green] Ward [cyan]{rec_ward}[/cyan] "
            f"({WARD_CONFIG[rec_ward]['name']}) -> Bed [bold cyan]{rec_bed.bed_id}[/bold cyan]"
            + (" [magenta](Isolation-Capable)[/magenta]" if rec_bed.isolation_capable else "")
        )
        use_recommended = _prompt_confirm("Accept recommended ward and bed?", default=True)

        if use_recommended:
            draft["preferred_ward"] = rec_ward
            draft["specific_bed"] = rec_bed.bed_id
        else:
            ward_codes = list(WARD_CONFIG.keys())
            ward_labels = [
                f"{wc} - {WARD_CONFIG[wc]['name']} ({len(hospital.get_available_beds(wc))} avail)"
                for wc in ward_codes
            ]
            chosen_label = _prompt_choice("Select Target Ward", ward_labels, default_index=1)
            draft["preferred_ward"] = chosen_label.split(" - ")[0]
            draft["specific_bed"] = None

        # Explicit final F1 (Save & Return) vs F3 (Quit & Discard) confirmation
        console.print(
            Panel(
                f"Ready to admit [bold]{patient.full_name}[/bold] ({patient.patient_id}) "
                f"into ward [cyan]{draft['preferred_ward']}[/cyan].\n"
                "[bold green]Press F1[/bold green] (or Enter) to Save Admission & Return   |   "
                "[bold red]Press F3[/bold red] to Quit & Discard",
                title="Confirm Patient Admission",
                border_style="green",
            )
        )
        while True:
            confirm_key = read_hotkey_input(
                "Action ([F1] Save & Return / [F3] Quit & Discard)", default="F1"
            ).strip().upper()
            if confirm_key in ("", "Y", "YES", "S", "SAVE"):
                raise SaveAndReturnSignal()
            console.print("[dim]Press F1 to Save & Return or F3 to Quit & Discard.[/dim]")

    except SaveAndReturnSignal:
        try:
            return _commit_admission_draft(hospital, draft)
        except HospitalError as exc:
            hospital.restore_snapshot(snapshot)
            console.print(f"[bold red]Could not save admission:[/bold red] {exc}")
            return None

    except QuitAndReturnSignal:
        hospital.restore_snapshot(snapshot)
        console.print("[yellow]QUIT (F3): Admission draft discarded. Returning to Main Menu.[/yellow]")
        return None

    except HospitalError as exc:
        hospital.restore_snapshot(snapshot)
        console.print(f"[bold red]Admission Failed:[/bold red] {exc}")
        return None


def view_or_update_patient_chart(hospital: HospitalSystem) -> None:
    """View a patient's full chart and stage updates; F1 saves & returns, F3 discards & returns."""
    _print_hotkey_bar()
    snapshot = hospital.create_snapshot()
    has_changes = False

    try:
        adm_id = read_hotkey_input(
            "Enter Admission ID (e.g., ADM-2026-0001) or search term"
        ).strip()
        if not adm_id:
            return

        try:
            record = hospital.get_admission(adm_id)
        except RecordNotFoundError:
            matches = hospital.search_admissions(query=adm_id)
            if not matches:
                console.print(f"[red]No admission found matching '{adm_id}'.[/red]")
                _await_submenu_exit(hospital)
                return
            if len(matches) == 1:
                record = matches[0]
            else:
                _print_admissions_table(matches[:15], f"Matches for '{adm_id}'")
                exact_id = read_hotkey_input("Enter exact Admission ID from the list above").strip()
                try:
                    record = hospital.get_admission(exact_id)
                except RecordNotFoundError as exc:
                    console.print(f"[red]{exc}[/red]")
                    return

        while True:
            _print_patient_chart(record)

            if not record.is_active:
                console.print("[dim]This admission is closed (read-only chart).[/dim]")
                _await_submenu_exit(hospital)
                return

            action = _prompt_choice(
                "Chart Actions (Press F1 to Save & Return, F3 to Quit & Discard)",
                [
                    "Add Clinical Progress Note",
                    "Add Medication or Diagnostic Test Order",
                    "Update Vital Signs",
                    "Update Insurance Pre-Authorization Status",
                    "[F1] Save Changes & Return to Main Menu",
                    "[F3] Quit & Discard Changes (Return to Main Menu)",
                ],
                default_index=5,
            )

            if action.startswith("[F1]"):
                raise SaveAndReturnSignal()
            if action.startswith("[F3]"):
                raise QuitAndReturnSignal()

            try:
                if action == "Add Clinical Progress Note":
                    author = read_hotkey_input(
                        "Author Name / Role", default=record.treatment.attending_physician
                    )
                    note = read_hotkey_input("Progress Note")
                    record.add_progress_note(author, note)
                    has_changes = True
                    console.print("[cyan]Progress note staged. Press F1 to Save & Return or continue editing.[/cyan]")
                elif action == "Add Medication or Diagnostic Test Order":
                    new_med = read_hotkey_input("New Medication (leave blank to skip)", default="").strip()
                    new_test = read_hotkey_input("New Diagnostic Test (leave blank to skip)", default="").strip()
                    if new_med:
                        record.treatment.medications_ordered.append(new_med)
                    if new_test:
                        record.treatment.diagnostic_tests.append(new_test)
                    if new_med or new_test:
                        record.add_progress_note(
                            record.treatment.attending_physician,
                            f"Updated orders — Med: {new_med or 'none'}, Test: {new_test or 'none'}.",
                        )
                        has_changes = True
                        console.print("[cyan]Clinical orders staged. Press F1 to Save & Return.[/cyan]")
                elif action == "Update Vital Signs":
                    sbp = _prompt_validated_int("Systolic BP", 40, 300, default=record.vitals.systolic_bp)
                    dbp = _prompt_validated_int("Diastolic BP", 20, 200, default=record.vitals.diastolic_bp)
                    hr = _prompt_validated_int("Heart Rate", 20, 260, default=record.vitals.heart_rate)
                    temp_f = _prompt_validated_float(
                        "Temperature (F)",
                        allow_zero=False,
                        min_value=85.0,
                        max_value=112.0,
                        default=record.vitals.temperature_f,
                    )
                    rr = _prompt_validated_int(
                        "Respiratory Rate", 4, 70, default=record.vitals.respiratory_rate
                    )
                    spo2 = _prompt_validated_int(
                        "SpO2 (%)", 40, 100, default=record.vitals.spo2_percent
                    )
                    record.vitals = VitalSigns(sbp, dbp, hr, temp_f, rr, spo2)
                    record.add_progress_note("Floor Nurse", f"Updated vitals: {record.vitals}")
                    has_changes = True
                    console.print("[cyan]Vital signs staged. Press F1 to Save & Return.[/cyan]")
                elif action == "Update Insurance Pre-Authorization Status":
                    new_status = _prompt_choice(
                        "New Pre-Authorization Status",
                        ["Approved", "Pending", "Not Required", "Denied", "N/A"],
                        default_index=1,
                    )
                    record.insurance.pre_auth_status = new_status
                    record.add_progress_note(
                        "Case Management / Billing",
                        f"Insurance pre-authorization status changed to: {new_status}.",
                    )
                    has_changes = True
                    console.print("[cyan]Pre-authorization staged. Press F1 to Save & Return.[/cyan]")
            except HospitalError as exc:
                console.print(f"[red]Update failed: {exc}[/red]")

    except SaveAndReturnSignal:
        hospital.save_to_file()
        msg = "Chart changes saved." if has_changes else "Facility records saved."
        console.print(f"[bold green]SAVED (F1):[/bold green] {msg} Returning to Main Menu.")

    except QuitAndReturnSignal:
        hospital.restore_snapshot(snapshot)
        msg = "Unsaved chart edits discarded." if has_changes else "No changes made."
        console.print(f"[yellow]QUIT (F3): {msg} Returning to Main Menu.[/yellow]")


def discharge_or_transfer_patient(hospital: HospitalSystem) -> None:
    """Discharge or transfer an active patient; F1 saves & returns, F3 cancels & returns."""
    _print_hotkey_bar()
    snapshot = hospital.create_snapshot()
    staged_message = ""

    try:
        action = _prompt_choice(
            "Patient Movement Action",
            [
                "Discharge Patient",
                "Transfer Patient to Another Ward",
                "[F3] Quit & Return to Main Menu",
            ],
            default_index=1,
        )
        if action.startswith("[F3]"):
            raise QuitAndReturnSignal()

        adm_id = read_hotkey_input("Enter active Admission ID (e.g., ADM-2026-0001)").strip().upper()
        record = hospital.get_admission(adm_id)
        if not record.is_active:
            console.print(f"[yellow]Admission {adm_id} is already '{record.status}'.[/yellow]")
            _await_submenu_exit(hospital)
            return

        console.print(
            f"Selected: [bold]{record.patient.full_name}[/bold] in Bed [cyan]{record.bed_id}[/cyan] "
            f"({record.ward_code}) | Dx: {record.ailment.primary_diagnosis}"
        )

        if action == "Discharge Patient":
            disposition = _prompt_choice(
                "Discharge Disposition", DISCHARGE_DISPOSITIONS, default_index=1
            )
            final_status = (
                "AMA (Against Medical Advice)"
                if "AMA" in disposition
                else ("Deceased" if disposition == "Deceased" else "Discharged")
            )
            summary = read_hotkey_input(
                "Discharge Summary / Follow-up Instructions",
                default="Condition stabilized. Follow up with PCP in 7 days.",
            )
            updated = hospital.discharge_patient(
                admission_id=record.admission_id,
                disposition=disposition,
                discharge_summary=summary,
                final_status=final_status,
            )
            staged_message = (
                f"[bold green]Discharge Ready to Save[/bold green]\n"
                f"Patient: {updated.patient.full_name} ({updated.admission_id})\n"
                f"Disposition: {updated.discharge_disposition} | LOS: {updated.length_of_stay_days} day(s)\n"
                f"Bed {updated.bed_id} -> [yellow]Cleaning/Turnover[/yellow] for EVS.\n"
                f"Est. Gross Charges: [bold]${updated.estimated_gross_charges:,.2f}[/bold] | "
                f"Est. Insurer: [green]${updated.estimated_insurer_payment:,.2f}[/green] | "
                f"Est. Patient OOP: [yellow]${updated.estimated_patient_responsibility:,.2f}[/yellow]"
            )
        else:
            ward_codes = list(WARD_CONFIG.keys())
            ward_labels = [
                f"{wc} - {WARD_CONFIG[wc]['name']} ({len(hospital.get_available_beds(wc))} avail)"
                for wc in ward_codes
            ]
            chosen = _prompt_choice("Select Destination Ward", ward_labels, default_index=3)
            target_ward = chosen.split(" - ")[0]
            reason = read_hotkey_input("Transfer Reason", default="Clinical step-down / level-of-care change")
            auth_by = read_hotkey_input("Authorized By", default="Charge Nurse")
            old_bed = record.bed_id
            updated = hospital.transfer_patient(
                admission_id=record.admission_id,
                target_ward=target_ward,
                reason=reason,
                authorized_by=auth_by,
            )
            staged_message = (
                f"[bold green]Transfer Ready to Save[/bold green]\n"
                f"Patient: {updated.patient.full_name} ({updated.admission_id})\n"
                f"Moved from [yellow]{old_bed}[/yellow] (now Cleaning) to "
                f"[cyan]{updated.bed_id}[/cyan] ({updated.ward_code})."
            )

        console.print(Panel(staged_message, border_style="green"))
        while True:
            confirm_key = read_hotkey_input(
                "Confirm ([F1] Save & Return / [F3] Quit & Discard)", default="F1"
            ).strip().upper()
            if confirm_key in ("", "Y", "YES", "S", "SAVE"):
                raise SaveAndReturnSignal()
            console.print("[dim]Press F1 to Save & Return or F3 to Quit & Discard.[/dim]")

    except SaveAndReturnSignal:
        hospital.save_to_file()
        console.print("[bold green]SAVED (F1):[/bold green] Patient movement saved. Returning to Main Menu.")

    except QuitAndReturnSignal:
        hospital.restore_snapshot(snapshot)
        console.print("[yellow]QUIT (F3): Movement canceled (no changes saved). Returning to Main Menu.[/yellow]")

    except HospitalError as exc:
        hospital.restore_snapshot(snapshot)
        console.print(f"[bold red]Action Failed:[/bold red] {exc}")


def manage_bed_turnover(hospital: HospitalSystem) -> None:
    """Manage EVS bed turnover and maintenance; F1 saves & returns, F3 discards & returns."""
    _print_hotkey_bar()
    snapshot = hospital.create_snapshot()
    has_changes = False

    try:
        while True:
            cleaning_beds = sorted(
                [b for b in hospital.beds.values() if b.status == "Cleaning/Turnover"],
                key=lambda b: b.bed_id,
            )
            maint_beds = sorted(
                [b for b in hospital.beds.values() if b.status == "Maintenance"],
                key=lambda b: b.bed_id,
            )
            console.print(
                Panel(
                    f"[yellow]Beds Awaiting EVS Cleaning ({len(cleaning_beds)}):[/yellow] "
                    + (", ".join(b.bed_id for b in cleaning_beds) or "None")
                    + f"\n[dim]Beds Under Maintenance ({len(maint_beds)}):[/dim] "
                    + (", ".join(b.bed_id for b in maint_beds) or "None"),
                    title="EVS Bed Turnover & Facility Maintenance",
                    border_style="yellow",
                )
            )

            action = _prompt_choice(
                "Bed Operations",
                [
                    "Mark ALL Cleaning/Turnover Beds as Available",
                    "Update Status of a Specific Bed (Available / Cleaning / Maintenance)",
                    "[F1] Save Changes & Return to Main Menu",
                    "[F3] Quit & Discard Changes (Return to Main Menu)",
                ],
                default_index=3,
            )

            if action.startswith("[F1]"):
                raise SaveAndReturnSignal()
            if action.startswith("[F3]"):
                raise QuitAndReturnSignal()

            try:
                if action.startswith("Mark ALL"):
                    cleared = hospital.clear_all_cleaning_beds()
                    if cleared:
                        has_changes = True
                    console.print(
                        f"[cyan]Staged: Cleared {len(cleared)} bed(s) to Available. Press F1 to Save & Return.[/cyan]"
                    )
                elif action.startswith("Update Status"):
                    bed_id = read_hotkey_input("Enter Bed ID (e.g., MS-004, ICU-012)").strip().upper()
                    new_status = _prompt_choice(
                        "New Bed Status",
                        ["Available", "Cleaning/Turnover", "Maintenance"],
                        default_index=1,
                    )
                    bed = hospital.set_bed_status(bed_id, new_status)
                    has_changes = True
                    console.print(
                        f"[cyan]Staged: Updated {bed.bed_id} to '{bed.status}'. Press F1 to Save & Return.[/cyan]"
                    )
            except HospitalError as exc:
                console.print(f"[red]Bed update failed: {exc}[/red]")

    except SaveAndReturnSignal:
        hospital.save_to_file()
        msg = "Bed status updates saved." if has_changes else "Facility records saved."
        console.print(f"[bold green]SAVED (F1):[/bold green] {msg} Returning to Main Menu.")

    except QuitAndReturnSignal:
        hospital.restore_snapshot(snapshot)
        msg = "Unsaved bed status changes discarded." if has_changes else "No changes made."
        console.print(f"[yellow]QUIT (F3): {msg} Returning to Main Menu.[/yellow]")


def search_and_filter_admissions(hospital: HospitalSystem) -> list[AdmissionRecord]:
    """Interactively search and filter active or historical admissions by clinical/payer fields."""
    _print_hotkey_bar()
    results: list[AdmissionRecord] = []

    try:
        while True:
            mode = _prompt_choice(
                "Search / Filter Criteria",
                [
                    "Keyword Search (Name, MRN, Admission ID, Diagnosis, Physician, Bed)",
                    "Filter by Ward",
                    "Filter by Insurance Coverage (Insured vs. Uninsured / Specific Type)",
                    "Filter by Ailment Category (Injury vs. Illness vs. Other)",
                    "Filter by Triage Acuity (ESI 1-5)",
                    "View Active Isolation Precaution Patients",
                    "View All Active Inpatients",
                    "View Historical Discharged Admissions",
                ],
                default_index=1,
            )

            title = "Filtered Hospital Admissions"

            if mode.startswith("Keyword"):
                query = read_hotkey_input("Enter search keyword")
                results = hospital.search_admissions(query=query)
                title = f"Search Results for '{query}' ({len(results)})"
            elif mode == "Filter by Ward":
                ward_code = _prompt_choice("Select Ward", list(WARD_CONFIG.keys()), default_index=1)
                active_only = _prompt_confirm("Active admissions only?", default=True)
                results = hospital.search_admissions(
                    ward_code=ward_code, status="Admitted" if active_only else None
                )
                title = f"Ward {ward_code} Admissions ({len(results)})"
            elif mode.startswith("Filter by Insurance"):
                cov = _prompt_choice(
                    "Insurance Filter",
                    [
                        "Insured Patients Only",
                        "Uninsured / Self-Pay Patients Only",
                        "Specific Insurance Type",
                    ],
                    default_index=2,
                )
                if cov == "Insured Patients Only":
                    results = hospital.search_admissions(status="Admitted", has_insurance=True)
                    title = f"Active Insured Patients ({len(results)})"
                elif cov.startswith("Uninsured"):
                    results = hospital.search_admissions(status="Admitted", has_insurance=False)
                    title = f"Active Uninsured / Self-Pay Patients ({len(results)})"
                else:
                    all_ins = list(INSURED_TYPES) + list(UNINSURED_TYPES)
                    chosen_ins = _prompt_choice("Select Insurance Type", all_ins, default_index=1)
                    results = hospital.search_admissions(status="Admitted", insurance_type=chosen_ins)
                    title = f"Active Patients with {chosen_ins} ({len(results)})"
            elif mode.startswith("Filter by Ailment"):
                cat = _prompt_choice(
                    "Select Ailment Category",
                    ["Injury", "Illness", "Maternity / Surgical / Behavioral"],
                    default_index=1,
                )
                results = hospital.search_admissions(status="Admitted", ailment_category=cat)
                title = f"Active {cat} Admissions ({len(results)})"
            elif mode.startswith("Filter by Triage"):
                lvl = _prompt_validated_int(
                    "Enter Triage Acuity (1=Resuscitation .. 5=Non-Urgent)", 1, 5, default=1
                )
                results = hospital.search_admissions(status="Admitted", triage_acuity=lvl)
                title = f"Active ESI-{lvl} Admissions ({len(results)})"
            elif mode.startswith("View Active Isolation"):
                results = hospital.search_admissions(status="Admitted", requires_isolation=True)
                title = f"Active Isolation Precaution Patients ({len(results)})"
            elif mode == "View All Active Inpatients":
                results = hospital.search_admissions(status="Admitted")
                title = f"All Active Inpatients ({len(results)})"
            else:
                results = [r for r in hospital.search_admissions() if not r.is_active]
                title = f"Historical Discharged Admissions ({len(results)})"

            _print_admissions_table(results, title)
            if not _await_submenu_exit(hospital, allow_repeat=True):
                return results

    except SaveAndReturnSignal:
        hospital.save_to_file()
        console.print("[bold green]SAVED (F1):[/bold green] Saved records. Returning to Main Menu.")
        return results

    except QuitAndReturnSignal:
        console.print("[yellow]QUIT (F3): Returning to Main Menu.[/yellow]")
        return results


def generate_facility_analytics(
    hospital: HospitalSystem, export_charts: bool = False
) -> dict[str, Any]:
    """Compute and display facility-wide clinical, insurance, and 300-bed analytics."""
    _print_hotkey_bar()
    stats = hospital.compute_analytics()

    console.print(
        Panel(
            f"[bold]Active Inpatients:[/bold] {stats['active_admissions_count']} / {stats['total_beds']} beds "
            f"({stats['occupancy_pct']:.1f}%)   |   "
            f"[bold]Historical Discharges:[/bold] {stats['historical_discharges_count']}   |   "
            f"[bold]Avg Active LOS:[/bold] {stats['average_los_days']:.2f} days\n"
            f"[bold]Insured Active:[/bold] [green]{stats['insured_active']}[/green] ({stats['insured_pct']:.1f}%)   |   "
            f"[bold]Uninsured Active:[/bold] [red]{stats['uninsured_active']}[/red]\n"
            f"[bold]Est. Gross Charges:[/bold] ${stats['total_gross_charges']:,.2f}   |   "
            f"[bold]Est. Insurer Coverage:[/bold] [green]${stats['total_insurer_expected']:,.2f}[/green]   |   "
            f"[bold]Est. Patient OOP:[/bold] [yellow]${stats['total_patient_oop']:,.2f}[/yellow]\n"
            f"[bold]Uninsured Gross Exposure:[/bold] [red]${stats['uninsured_gross_exposure']:,.2f}[/red]",
            title="Executive Clinical & Financial Analytics",
            border_style="magenta",
        )
    )

    payer_table = Table(title="Insurance Payer Mix (Active Inpatients)", box=box.SIMPLE)
    payer_table.add_column("Insurance / Payer Type", style="cyan")
    payer_table.add_column("Active Patients", justify="right")
    for payer, count in stats["insurance_type_counts"].items():
        payer_table.add_row(payer, str(count))
    console.print(payer_table)

    clin_table = Table(title="Clinical Breakdown: Injuries, Illnesses & Treatments", box=box.SIMPLE)
    clin_table.add_column("Category / Metric", style="bold")
    clin_table.add_column("Subtype / Treatment")
    clin_table.add_column("Count", justify="right")

    for cat, cnt in stats["ailment_category_counts"].items():
        clin_table.add_row("Ailment Category", cat, str(cnt))
    for sub, cnt in list(stats["injury_subtype_counts"].items())[:5]:
        clin_table.add_row("Top Injury Type", sub, str(cnt))
    for sub, cnt in list(stats["illness_subtype_counts"].items())[:5]:
        clin_table.add_row("Top Illness Type", sub, str(cnt))
    for trt, cnt in list(stats["treatment_counts"].items())[:6]:
        clin_table.add_row("Top Treatment", trt, str(cnt))
    console.print(clin_table)

    if export_charts:
        try:
            chart_paths = generate_analytics_charts(hospital, EXPORTS_DIR, analytics=stats)
            for cpath in chart_paths:
                console.print(f"[green]Chart saved:[/green] {cpath}")
        except PersistenceError as exc:
            console.print(f"[yellow]Chart export skipped:[/yellow] {exc}")

    _await_submenu_exit(hospital)
    return stats


def export_hospital_reports(
    hospital: HospitalSystem, output_dir: Optional[Path] = None
) -> dict[str, Path]:
    """Export census CSV, insurance billing CSV, executive TXT report, and PNG charts."""
    _print_hotkey_bar()
    out_dir = Path(output_dir) if output_dir is not None else EXPORTS_DIR
    exported: dict[str, Path] = {}

    try:
        exported["census_csv"] = export_census_csv(hospital, out_dir / "hospital_census.csv")
        exported["insurance_csv"] = export_insurance_billing_csv(
            hospital, out_dir / "insurance_billing_report.csv"
        )
        exported["summary_txt"] = export_executive_summary_txt(
            hospital, out_dir / "facility_summary_report.txt"
        )
        exported["json_backup"] = hospital.save_to_file(out_dir / "hospital_backup.json")
    except PersistenceError as exc:
        console.print(f"[bold red]Export Error:[/bold red] {exc}")
        _await_submenu_exit(hospital)
        return exported

    try:
        chart_files = generate_analytics_charts(hospital, out_dir)
        for idx, cpath in enumerate(chart_files, start=1):
            exported[f"chart_{idx}"] = cpath
    except PersistenceError as exc:
        console.print(f"[yellow]Charts skipped:[/yellow] {exc}")

    console.print(
        Panel(
            "\n".join(f"[green]✓[/green] {name}: {path}" for name, path in exported.items()),
            title="Exported Hospital Reports & Visual Analytics",
            border_style="green",
        )
    )
    _await_submenu_exit(hospital)
    return exported


def import_csv_admissions(hospital: HospitalSystem) -> None:
    """Bulk-import admissions from CSV; F1 saves imported records & returns, F3 discards."""
    _print_hotkey_bar()
    snapshot = hospital.create_snapshot()
    imported = 0

    try:
        default_csv = str(EXPORTS_DIR / "sample_import.csv")
        raw_path = read_hotkey_input(
            "Enter path to CSV file to import", default=default_csv
        ).strip()
        imported, errors = hospital.import_admissions_from_csv(Path(raw_path))
        console.print(f"[cyan]Staged {imported} admission(s) from CSV.[/cyan]")
        if errors:
            console.print(f"[yellow]{len(errors)} row(s) skipped due to validation errors:[/yellow]")
            for err in errors[:10]:
                console.print(f"  - {err}")

        while True:
            confirm_key = read_hotkey_input(
                "Confirm Import ([F1] Save & Return / [F3] Discard & Return)", default="F1"
            ).strip().upper()
            if confirm_key in ("", "Y", "YES", "S", "SAVE"):
                raise SaveAndReturnSignal()
            console.print("[dim]Press F1 to Save & Return or F3 to Discard & Return.[/dim]")

    except SaveAndReturnSignal:
        hospital.save_to_file()
        console.print(
            f"[bold green]SAVED (F1):[/bold green] Saved {imported} imported admission(s). Returning to Main Menu."
        )

    except QuitAndReturnSignal:
        hospital.restore_snapshot(snapshot)
        console.print("[yellow]QUIT (F3): CSV import discarded. Returning to Main Menu.[/yellow]")

    except PersistenceError as exc:
        hospital.restore_snapshot(snapshot)
        console.print(f"[red]{exc}[/red]")


# =============================================================================
# Application Entry Point
# =============================================================================

def main() -> None:
    """Launch the MedTrack 300 Hospital Admission & 300-Bed Management System."""
    hospital = HospitalSystem(facility_name="Metro General Medical Center")

    console.print(
        Panel(
            "[bold cyan]MedTrack 300[/bold cyan] — Hospital Admission & 300-Bed Facility Management System\n"
            "[dim]Tracks patient admissions, insurance coverage, injuries/illnesses, vitals, "
            "treatments, bed transfers, discharges, and executive analytics.\n"
            "Global Hotkeys on All Menus: [F1] Save & Return  |  [F3] Quit & Return (Discard)[/dim]",
            border_style="cyan",
        )
    )

    loaded, status_msg = hospital.load_from_file()
    if loaded:
        console.print(f"[green]{status_msg}[/green]")
    else:
        console.print(f"[yellow]{status_msg}[/yellow]")
        try:
            if _prompt_confirm(
                "Load realistic 300-bed sample hospital census (~212 active patients + 28 discharges)?",
                default=True,
            ):
                counts = populate_sample_hospital_data(hospital)
                hospital.save_to_file()
                console.print(
                    f"[green]Loaded demo census:[/green] {counts['active_admissions']} active inpatients, "
                    f"{counts['historical_discharges']} historical discharges, "
                    f"{counts['cleaning_beds']} cleaning beds, {counts['maintenance_beds']} maintenance beds."
                )
        except (SaveAndReturnSignal, QuitAndReturnSignal):
            pass

    menu_items = [
        ("1", "300-Bed Facility Dashboard (Live Ward Occupancy)"),
        ("2", "Admit New Patient (Demographics, Insurance, Injury/Illness, Treatment)"),
        ("3", "View / Update Patient Chart (Notes, Meds, Vitals, Pre-Auth)"),
        ("4", "Discharge or Transfer Patient"),
        ("5", "Search & Filter Admissions (Insurance, Ailment, Ward, Acuity, Isolation)"),
        ("6", "EVS Bed Turnover & Maintenance Management"),
        ("7", "Clinical & Financial Analytics (+ Generate Matplotlib Charts)"),
        ("8", "Export All Reports (CSV Census, Billing CSV, Executive TXT, Charts)"),
        ("9", "Bulk Import Admissions from CSV"),
        ("10", "Reset & Reload 300-Bed Demo Dataset"),
        ("0", "Save & Exit (or press F1)"),
    ]

    try:
        while True:
            menu_table = Table(
                title="Main Menu — Metro General Medical Center (300 Beds)",
                box=box.ROUNDED,
                show_header=False,
            )
            menu_table.add_column("Key", style="bold cyan", width=4, justify="right")
            menu_table.add_column("Action")
            for key, label in menu_items:
                menu_table.add_row(key, label)

            console.print()
            console.print(menu_table)
            _print_hotkey_bar(is_main_menu=True)

            try:
                choice = read_hotkey_input("Select an option (0-10, F1 Save & Exit, F3 Quit)", default="1").strip()
            except SaveAndReturnSignal:
                saved_path = hospital.save_to_file()
                console.print(
                    f"[bold green]SAVED (F1): All 300-bed records saved to {saved_path}. Goodbye![/bold green]"
                )
                break
            except QuitAndReturnSignal:
                console.print("[yellow]QUIT (F3): Exiting without saving further changes. Goodbye![/yellow]")
                break

            match choice:
                case "1":
                    display_bed_board(hospital)
                case "2":
                    admit_new_patient(hospital)
                case "3":
                    view_or_update_patient_chart(hospital)
                case "4":
                    discharge_or_transfer_patient(hospital)
                case "5":
                    search_and_filter_admissions(hospital)
                case "6":
                    manage_bed_turnover(hospital)
                case "7":
                    try:
                        want_charts = _prompt_confirm(
                            "Also generate Matplotlib PNG charts in exports/?", default=True
                        )
                        generate_facility_analytics(hospital, export_charts=want_charts)
                    except SaveAndReturnSignal:
                        hospital.save_to_file()
                        console.print("[green]SAVED (F1): Returning to Main Menu.[/green]")
                    except QuitAndReturnSignal:
                        console.print("[yellow]QUIT (F3): Returning to Main Menu.[/yellow]")
                case "8":
                    export_hospital_reports(hospital)
                case "9":
                    import_csv_admissions(hospital)
                case "10":
                    try:
                        if _prompt_confirm(
                            "Overwrite current hospital data with fresh 300-bed demo dataset?",
                            default=False,
                        ):
                            counts = populate_sample_hospital_data(hospital)
                            hospital.save_to_file()
                            console.print(
                                f"[green]Reloaded demo dataset ({counts['active_admissions']} active patients).[/green]"
                            )
                    except SaveAndReturnSignal:
                        hospital.save_to_file()
                        console.print("[green]SAVED (F1): Returning to Main Menu.[/green]")
                    except QuitAndReturnSignal:
                        console.print("[yellow]QUIT (F3): Canceled reset. Returning to Main Menu.[/yellow]")
                case "0":
                    saved_path = hospital.save_to_file()
                    console.print(
                        f"[bold green]All 300-bed records saved to {saved_path}. Goodbye![/bold green]"
                    )
                    break
                case _:
                    console.print("[red]Invalid option. Please choose 0 through 10, F1, or F3.[/red]")

    except (KeyboardInterrupt, EOFError):
        console.print("\n[yellow]Session interrupted. Saving current hospital records...[/yellow]")
        try:
            hospital.save_to_file()
            console.print("[green]Saved safely. Exiting MedTrack 300.[/green]")
        except PersistenceError as exc:
            console.print(f"[red]Could not save on exit: {exc}[/red]")


if __name__ == "__main__":
    main()
