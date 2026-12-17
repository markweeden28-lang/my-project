"""Deterministic, clinically realistic sample dataset generator for MedTrack 300.

Populates the 300-bed hospital facility with ~212 active inpatients across all 8 wards,
~30 historical discharged admissions, and realistic Environmental Services (EVS)
cleaning and maintenance bed states so all analytics, charts, and demos work immediately.
"""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta
from typing import Any

from hospital_system import HospitalSystem
from models import (
    ADMISSION_SOURCES,
    BLOOD_TYPES,
    CODE_STATUSES,
    DIET_ORDERS,
    DISCHARGE_DISPOSITIONS,
    INSURED_TYPES,
    SEX_OPTIONS,
    UNINSURED_TYPES,
    IllnessAilment,
    InjuryAilment,
    InsuranceInfo,
    OtherConditionAilment,
    Patient,
    TreatmentPlan,
    VitalSigns,
)


FIRST_NAMES: tuple[str, ...] = (
    "Liam", "Olivia", "Noah", "Emma", "Oliver", "Charlotte", "Elijah", "Amelia",
    "James", "Sophia", "William", "Isabella", "Benjamin", "Mia", "Lucas", "Evelyn",
    "Henry", "Harper", "Theodore", "Camila", "Mateo", "Sofia", "Daniel", "Aria",
    "Michael", "Elena", "Marcus", "Nadia", "Priya", "Devon", "Hannah", "Carlos",
    "Mei", "Aisha", "Samuel", "Grace", "Victor", "Tessa", "Omar", "Chloe",
    "David", "Rachel", "Anthony", "Maya", "Robert", "Zoe", "Kenneth", "Diane",
)

LAST_NAMES: tuple[str, ...] = (
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson",
    "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson",
    "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker",
    "Young", "Allen", "King", "Wright", "Patel", "Kim", "Nguyen", "Chen", "Okafor",
)

PHYSICIANS_BY_WARD: dict[str, tuple[str, ...]] = {
    "ED": ("Dr. Maya Lin, MD", "Dr. Carlos Rivera, MD", "Dr. Jordan Brooks, DO"),
    "ICU": ("Dr. Elena Vance, MD", "Dr. Samuel Okafor, MD", "Dr. Priya Nair, MD"),
    "MEDSURG": ("Dr. Hannah Bennett, MD", "Dr. David Morales, MD", "Dr. Rachel Kim, MD"),
    "CARDIO": ("Dr. Arthur Sterling, MD", "Dr. Nadia Haddad, MD"),
    "ORTHO": ("Dr. Marcus Grant, MD", "Dr. Tessa Kowalski, MD"),
    "PEDS": ("Dr. Chloe Patel, MD", "Dr. Oliver Shaw, MD"),
    "MATERNITY": ("Dr. Sofia Alvarez, MD", "Dr. Grace Holloway, MD"),
    "BEHAV": ("Dr. Victor Reyes, MD", "Dr. Diane Foster, MD"),
}

INSURANCE_PROVIDERS: dict[str, tuple[str, ...]] = {
    "Private / Commercial PPO": ("BlueCross BlueShield", "Aetna PPO", "UnitedHealthcare Choice", "Cigna Open Access"),
    "Private / Commercial HMO": ("Kaiser Permanente", "Aetna HMO", "Humana HMO"),
    "Medicare": ("CMS Medicare Part A/B", "UnitedHealthcare Medicare Advantage"),
    "Medicaid": ("State Medicaid Managed Care", "Molina Medicaid"),
    "TRICARE / VA": ("TRICARE Prime", "VA Community Care"),
    "Workers' Compensation": ("Travelers Workers' Comp", "Liberty Mutual WC"),
    "Auto / Liability": ("GEICO PIP Medical", "State Farm Auto Medical"),
    "Other Insured": ("Union Health Trust", "International Travel Medical"),
    "Uninsured / Self-Pay": ("Self-Pay",),
    "Charity Care / Financial Assistance": ("Hospital Charity Care Fund",),
    "Pending Medicaid Enrollment": ("Medicaid Presumptive Eligibility",),
}

ALLERGY_POOL: tuple[list[str], ...] = (
    ["NKDA (No Known Drug Allergies)"],
    ["NKDA (No Known Drug Allergies)"],
    ["NKDA (No Known Drug Allergies)"],
    ["Penicillin"],
    ["Sulfa Drugs"],
    ["Latex", "Iodine Contrast"],
    ["Aspirin", "NSAIDs"],
    ["Morphine"],
    ["Peanuts", "Shellfish"],
)

CHRONIC_POOL: tuple[list[str], ...] = (
    [],
    ["Hypertension"],
    ["Type 2 Diabetes", "Hypertension"],
    ["Asthma"],
    ["COPD", "Hypertension"],
    ["Atrial Fibrillation", "Hyperlipidemia"],
    ["Chronic Kidney Disease Stage 3"],
    ["Osteoarthritis"],
)

# Realistic clinical scenario templates keyed by target ward
CLINICAL_TEMPLATES: dict[str, list[dict[str, Any]]] = {
    "ICU": [
        {
            "category": "Illness",
            "illness_type": "Infectious / Viral / Bacterial",
            "onset_type": "Acute",
            "is_contagious": True,
            "isolation_precaution": "Airborne",
            "complaint": "Severe shortness of breath, high fever, and hypotension",
            "diagnosis": "Septic Shock Secondary to Bacterial Pneumonia",
            "icd10": "R65.21",
            "acuity": 1,
            "treatment": "ICU Monitoring & Ventilation",
            "details": "Mechanical ventilation, vasopressor infusion, broad-spectrum IV antibiotics",
            "meds": ["Norepinephrine IV", "Vancomycin IV", "Piperacillin-Tazobactam IV"],
            "tests": ["Blood Cultures x2", "ABG", "Chest X-Ray", "Serum Lactate"],
            "diet": "NPO (Nothing by Mouth)",
            "los": 7,
            "vitals": (84, 52, 124, 102.6, 28, 88),
        },
        {
            "category": "Injury",
            "injury_type": "Motor Vehicle Accident (MVA)",
            "body_site": "Thorax, Pelvis, and Left Femur",
            "mechanism": "High-speed highway collision",
            "severity": "Critical / Polytrauma",
            "complaint": "Multi-system blunt trauma following motor vehicle collision",
            "diagnosis": "Polytrauma with Pulmonary Contusion and Pelvic Fracture",
            "icd10": "T07.XXXA",
            "acuity": 1,
            "treatment": "Surgical Intervention",
            "details": "Trauma ICU resuscitation, chest tube management, staged orthopedic fixation",
            "meds": ["Fentanyl IV", "Tranexamic Acid", "Cefazolin IV"],
            "tests": ["Pan-Scan Trauma CT", "Type & Crossmatch", "CBC", "Coagulation Panel"],
            "diet": "NPO (Nothing by Mouth)",
            "los": 9,
            "vitals": (88, 56, 118, 97.4, 24, 91),
        },
        {
            "category": "Illness",
            "illness_type": "Neurological / Stroke",
            "onset_type": "Acute",
            "is_contagious": False,
            "isolation_precaution": "None",
            "complaint": "Sudden right-sided weakness and slurred speech",
            "diagnosis": "Acute Ischemic Stroke (Left MCA Territory)",
            "icd10": "I63.9",
            "acuity": 1,
            "treatment": "ICU Monitoring & Ventilation",
            "details": "Post-thrombectomy neuro-ICU monitoring, permissive hypertension protocol",
            "meds": ["Alteplase (Completed)", "Aspirin 325mg", "Atorvastatin 80mg"],
            "tests": ["CT Angiography Head/Neck", "Brain MRI", "Neuro Checks q1h"],
            "diet": "NPO (Nothing by Mouth)",
            "los": 6,
            "vitals": (168, 94, 86, 98.4, 18, 96),
        },
    ],
    "CARDIO": [
        {
            "category": "Illness",
            "illness_type": "Cardiovascular / Cardiac",
            "onset_type": "Acute",
            "is_contagious": False,
            "isolation_precaution": "None",
            "complaint": "Crushing substernal chest pain radiating to left arm",
            "diagnosis": "Non-ST Elevation Myocardial Infarction (NSTEMI)",
            "icd10": "I21.4",
            "acuity": 2,
            "treatment": "Cardiac Catheterization / Telemetry",
            "details": "Continuous telemetry, heparin drip, coronary angiography with PCI stent",
            "meds": ["Heparin IV", "Aspirin 81mg", "Clopidogrel 75mg", "Metoprolol"],
            "tests": ["Serial Troponin I", "12-Lead ECG", "Echocardiogram", "Lipid Panel"],
            "diet": "Cardiac / Low Sodium",
            "los": 4,
            "vitals": (148, 90, 96, 98.5, 20, 95),
        },
        {
            "category": "Illness",
            "illness_type": "Cardiovascular / Cardiac",
            "onset_type": "Chronic Exacerbation",
            "is_contagious": False,
            "isolation_precaution": "None",
            "complaint": "Worsening ankle edema and orthopnea over 5 days",
            "diagnosis": "Acute Decompensated Congestive Heart Failure",
            "icd10": "I50.23",
            "acuity": 2,
            "treatment": "IV Medications & Antibiotics",
            "details": "IV loop diuresis, strict I&O monitoring, daily weights, telemetry",
            "meds": ["Furosemide 40mg IV BID", "Lisinopril 10mg", "Carvedilol 6.25mg"],
            "tests": ["BNP", "BMP", "Chest X-Ray", "Transthoracic Echo"],
            "diet": "Cardiac / Low Sodium",
            "los": 5,
            "vitals": (136, 82, 102, 98.2, 22, 93),
        },
    ],
    "ORTHO": [
        {
            "category": "Injury",
            "injury_type": "Fracture / Orthopedic",
            "body_site": "Right Hip / Femoral Neck",
            "mechanism": "Mechanical fall on icy steps",
            "severity": "Severe",
            "complaint": "Severe right hip pain and inability to bear weight after fall",
            "diagnosis": "Displaced Right Femoral Neck Fracture",
            "icd10": "S72.001A",
            "acuity": 2,
            "treatment": "Surgical Intervention",
            "details": "Right hip hemiarthroplasty, DVT prophylaxis, post-op physical therapy",
            "meds": ["Enoxaparin 40mg SubQ", "Cefazolin IV", "Oxycodone PRN"],
            "tests": ["Hip & Pelvis X-Ray", "CBC", "BMP", "Pre-Op ECG"],
            "diet": "Regular",
            "los": 4,
            "vitals": (138, 84, 92, 98.6, 18, 97),
        },
        {
            "category": "Injury",
            "injury_type": "Fracture / Orthopedic",
            "body_site": "Left Tibia and Fibula",
            "mechanism": "Workplace scaffolding fall",
            "severity": "Moderate",
            "complaint": "Deformity and swelling of left lower leg",
            "diagnosis": "Closed Fracture of Shaft of Left Tibia",
            "icd10": "S82.202A",
            "acuity": 3,
            "treatment": "Orthopedic Reduction / Immobilization",
            "details": "Intramedullary nailing, compartment checks, elevation and ice",
            "meds": ["Acetaminophen 1000mg", "Ketorolac IV", "Cefazolin IV"],
            "tests": ["Left Tib/Fib X-Ray", "CT Lower Extremity", "CBC"],
            "diet": "Regular",
            "los": 3,
            "vitals": (128, 78, 88, 98.4, 16, 98),
        },
        {
            "category": "Injury",
            "injury_type": "Sports / Soft Tissue Injury",
            "body_site": "Right Knee (ACL & Meniscus)",
            "mechanism": "High-impact pivoting injury during basketball",
            "severity": "Moderate",
            "complaint": "Acute knee instability, hemarthrosis, and locked joint",
            "diagnosis": "Complete Tear of Right Anterior Cruciate Ligament",
            "icd10": "S83.511A",
            "acuity": 4,
            "treatment": "Physical Rehabilitation",
            "details": "Arthroscopic reconstruction and structured orthopedic rehabilitation",
            "meds": ["Ibuprofen 600mg", "Acetaminophen 650mg"],
            "tests": ["Right Knee MRI", "Knee X-Ray"],
            "diet": "Regular",
            "los": 2,
            "vitals": (118, 74, 72, 98.5, 14, 99),
        },
    ],
    "MEDSURG": [
        {
            "category": "Illness",
            "illness_type": "Respiratory / Pulmonary",
            "onset_type": "Acute",
            "is_contagious": True,
            "isolation_precaution": "Droplet",
            "complaint": "Productive cough, fever, and pleuritic chest pain",
            "diagnosis": "Community-Acquired Bacterial Pneumonia",
            "icd10": "J18.9",
            "acuity": 3,
            "treatment": "IV Medications & Antibiotics",
            "details": "Supplemental oxygen via nasal cannula, IV ceftriaxone + azithromycin",
            "meds": ["Ceftriaxone 1g IV", "Azithromycin 500mg IV", "Albuterol Nebulizer"],
            "tests": ["Chest X-Ray", "CBC", "Sputum Culture", "Respiratory Viral Panel"],
            "diet": "Regular",
            "los": 4,
            "vitals": (122, 76, 104, 101.5, 22, 91),
        },
        {
            "category": "Illness",
            "illness_type": "Gastrointestinal",
            "onset_type": "Acute",
            "is_contagious": False,
            "isolation_precaution": "None",
            "complaint": "Right lower quadrant abdominal pain, nausea, and fever",
            "diagnosis": "Acute Appendicitis without Perforation",
            "icd10": "K35.80",
            "acuity": 2,
            "treatment": "Surgical Intervention",
            "details": "Laparoscopic appendectomy, IV hydration, perioperative antibiotics",
            "meds": ["Cefoxitin IV", "Ondansetron 4mg IV", "Lactated Ringers IV"],
            "tests": ["CT Abdomen/Pelvis with Contrast", "CBC", "CMP", "Urinalysis"],
            "diet": "NPO (Nothing by Mouth)",
            "los": 2,
            "vitals": (124, 78, 98, 100.8, 18, 98),
        },
        {
            "category": "Illness",
            "illness_type": "Endocrine / Metabolic",
            "onset_type": "Acute",
            "is_contagious": False,
            "isolation_precaution": "None",
            "complaint": "Polyuria, vomiting, abdominal pain, and fruity breath",
            "diagnosis": "Diabetic Ketoacidosis (DKA)",
            "icd10": "E10.10",
            "acuity": 2,
            "treatment": "IV Medications & Antibiotics",
            "details": "IV regular insulin protocol, potassium repletion, q1h point-of-care glucose",
            "meds": ["Regular Insulin IV", "Normal Saline 0.9%", "Potassium Chloride IV"],
            "tests": ["BMP q2h", "Venous Blood Gas", "Serum Beta-Hydroxybutyrate", "HbA1c"],
            "diet": "Diabetic / Carb Controlled",
            "los": 3,
            "vitals": (112, 68, 114, 98.9, 26, 97),
        },
        {
            "category": "Injury",
            "injury_type": "Burn (Thermal / Chemical)",
            "body_site": "Right Forearm and Hand",
            "mechanism": "Boiling oil splash during cooking",
            "severity": "Moderate",
            "complaint": "Painful blistering partial-thickness thermal burn (8% TBSA)",
            "diagnosis": "Second-Degree Thermal Burn of Right Upper Limb",
            "icd10": "T22.211A",
            "acuity": 3,
            "treatment": "Wound Care & Suturing",
            "details": "Sterile debridement, silver sulfadiazine dressings, tetanus booster",
            "meds": ["Silver Sulfadiazine Topical", "Hydromorphone PRN", "Tdap Vaccine"],
            "tests": ["CBC", "BMP"],
            "diet": "Regular",
            "los": 3,
            "vitals": (132, 80, 96, 99.1, 18, 98),
        },
        {
            "category": "Illness",
            "illness_type": "Renal / Urologic",
            "onset_type": "Acute",
            "is_contagious": False,
            "isolation_precaution": "None",
            "complaint": "Severe flank pain, fever, and decreased urine output",
            "diagnosis": "Acute Pyelonephritis with Acute Kidney Injury",
            "icd10": "N10",
            "acuity": 3,
            "treatment": "IV Medications & Antibiotics",
            "details": "IV antibiotics, renal-dosed fluids, renal ultrasound",
            "meds": ["Ceftriaxone IV", "Normal Saline IV", "Acetaminophen"],
            "tests": ["Renal Ultrasound", "Urine Culture", "BMP", "CBC"],
            "diet": "Renal Diet",
            "los": 4,
            "vitals": (130, 82, 102, 101.8, 20, 97),
        },
        {
            "category": "Maternity / Surgical / Behavioral",
            "condition_type": "Scheduled Elective Surgery",
            "requires_monitoring": True,
            "complaint": "Scheduled laparoscopic cholecystectomy for recurrent gallstones",
            "diagnosis": "Symptomatic Cholelithiasis",
            "icd10": "K80.20",
            "acuity": 4,
            "treatment": "Surgical Intervention",
            "details": "Post-operative surgical floor monitoring and pain management",
            "meds": ["Ondansetron IV", "Acetaminophen IV"],
            "tests": ["CBC", "Liver Function Panel"],
            "diet": "Clear Liquids",
            "los": 2,
            "vitals": (120, 76, 78, 98.4, 16, 99),
        },
    ],
    "ED": [
        {
            "category": "Injury",
            "injury_type": "Laceration / Penetrating Wound",
            "body_site": "Left Forearm",
            "mechanism": "Shattered glass laceration at home",
            "severity": "Moderate",
            "complaint": "Deep 9cm laceration with active bleeding",
            "diagnosis": "Complex Laceration of Left Forearm without Vascular Injury",
            "icd10": "S51.812A",
            "acuity": 3,
            "treatment": "Wound Care & Suturing",
            "details": "Irrigation, layered closure with 4-0 nylon sutures, neurovascular checks",
            "meds": ["Lidocaine 1% Local", "Cephalexin 500mg", "Tetanus Booster"],
            "tests": ["Forearm X-Ray (Foreign Body Check)", "CBC"],
            "diet": "Regular",
            "los": 1,
            "vitals": (126, 78, 94, 98.3, 18, 99),
        },
        {
            "category": "Injury",
            "injury_type": "Fall / Head Injury",
            "body_site": "Head / Frontal Region",
            "mechanism": "Fall from bicycle without helmet",
            "severity": "Moderate",
            "complaint": "Brief loss of consciousness, headache, and dizziness",
            "diagnosis": "Concussion with Brief Loss of Consciousness",
            "icd10": "S06.0X1A",
            "acuity": 2,
            "treatment": "Diagnostic Workup & Observation",
            "details": "24-hour ED observation, serial neurological exams, concussion discharge education",
            "meds": ["Acetaminophen 650mg", "Ondansetron 4mg"],
            "tests": ["Non-Contrast Head CT", "CBC", "BMP"],
            "diet": "Regular",
            "los": 1,
            "vitals": (128, 76, 82, 98.4, 16, 99),
        },
        {
            "category": "Maternity / Surgical / Behavioral",
            "condition_type": "Observation / Diagnostic Workup",
            "requires_monitoring": True,
            "complaint": "Intermittent palpitations and lightheadedness",
            "diagnosis": "Syncope and Collapse — Telemetry Observation",
            "icd10": "R55",
            "acuity": 3,
            "treatment": "Diagnostic Workup & Observation",
            "details": "Orthostatic vitals, cardiac telemetry observation, rule out arrhythmia",
            "meds": ["Normal Saline 1L IV"],
            "tests": ["12-Lead ECG", "Orthostatic BP", "Troponin", "BMP"],
            "diet": "Regular",
            "los": 1,
            "vitals": (108, 66, 90, 98.2, 16, 98),
        },
    ],
    "PEDS": [
        {
            "category": "Illness",
            "illness_type": "Respiratory / Pulmonary",
            "onset_type": "Acute",
            "is_contagious": True,
            "isolation_precaution": "Contact",
            "complaint": "Wheezing, nasal flaring, and poor oral intake",
            "diagnosis": "Acute Bronchiolitis due to RSV",
            "icd10": "J21.0",
            "acuity": 2,
            "treatment": "Respiratory / Oxygen Therapy",
            "details": "Heated high-flow nasal cannula, suctioning, IV maintenance hydration",
            "meds": ["D5 0.45% NS IV", "Acetaminophen Pediatric"],
            "tests": ["RSV Rapid Antigen", "Pulse Oximetry Continuous"],
            "diet": "Clear Liquids",
            "los": 3,
            "vitals": (98, 62, 134, 101.2, 32, 90),
        },
        {
            "category": "Illness",
            "illness_type": "Respiratory / Pulmonary",
            "onset_type": "Chronic Exacerbation",
            "is_contagious": False,
            "isolation_precaution": "None",
            "complaint": "Severe asthma flare unresponsive to home rescue inhaler",
            "diagnosis": "Status Asthmaticus — Acute Exacerbation",
            "icd10": "J45.901",
            "acuity": 2,
            "treatment": "Respiratory / Oxygen Therapy",
            "details": "Continuous albuterol nebulization, systemic corticosteroids, magnesium sulfate",
            "meds": ["Albuterol Nebulizer", "Methylprednisolone IV", "Ipratropium"],
            "tests": ["Peak Expiratory Flow", "Chest X-Ray"],
            "diet": "Regular",
            "los": 2,
            "vitals": (104, 66, 126, 98.7, 28, 91),
        },
        {
            "category": "Injury",
            "injury_type": "Fracture / Orthopedic",
            "body_site": "Right Distal Radius",
            "mechanism": "Fall from playground monkey bars",
            "severity": "Moderate",
            "complaint": "Swollen, angulated right wrist after playground fall",
            "diagnosis": "Closed Displaced Fracture of Right Distal Radius",
            "icd10": "S52.501A",
            "acuity": 3,
            "treatment": "Orthopedic Reduction / Immobilization",
            "details": "Closed reduction under procedural sedation and fiberglass cast application",
            "meds": ["Ketamine Sedation", "Ibuprofen Pediatric"],
            "tests": ["Right Wrist X-Ray Pre/Post Reduction"],
            "diet": "Regular",
            "los": 1,
            "vitals": (102, 64, 108, 98.5, 20, 99),
        },
    ],
    "MATERNITY": [
        {
            "category": "Maternity / Surgical / Behavioral",
            "condition_type": "Labor & Delivery",
            "requires_monitoring": True,
            "complaint": "Active labor contractions every 3 minutes at 39w2d gestation",
            "diagnosis": "Full-Term Uncomplicated Spontaneous Vaginal Delivery",
            "icd10": "O80",
            "acuity": 3,
            "treatment": "Obstetric / Delivery Care",
            "details": "Continuous fetal heart rate monitoring, epidural analgesia, postpartum care",
            "meds": ["Epidural Bupivacaine", "Oxytocin Postpartum", "Lactated Ringers"],
            "tests": ["Group B Strep Check", "CBC", "Type & Screen", "Continuous FHR"],
            "diet": "Clear Liquids",
            "los": 2,
            "vitals": (122, 76, 92, 98.6, 18, 99),
        },
        {
            "category": "Maternity / Surgical / Behavioral",
            "condition_type": "High-Risk Pregnancy",
            "requires_monitoring": True,
            "complaint": "Severe headache, visual spots, and elevated blood pressure at 35 weeks",
            "diagnosis": "Preeclampsia with Severe Features",
            "icd10": "O14.13",
            "acuity": 2,
            "treatment": "Obstetric / Delivery Care",
            "details": "Magnesium sulfate seizure prophylaxis, IV antihypertensives, fetal monitoring",
            "meds": ["Magnesium Sulfate IV", "Labetalol IV", "Betamethasone IM"],
            "tests": ["Urine Protein/Creatinine", "CBC", "CMP", "Fetal Non-Stress Test"],
            "diet": "Regular",
            "los": 4,
            "vitals": (166, 104, 88, 98.5, 18, 98),
        },
    ],
    "BEHAV": [
        {
            "category": "Maternity / Surgical / Behavioral",
            "condition_type": "Behavioral / Psychiatric Crisis",
            "requires_monitoring": True,
            "complaint": "Acute severe depressive episode with safety concerns",
            "diagnosis": "Major Depressive Disorder, Recurrent Severe",
            "icd10": "F33.2",
            "acuity": 2,
            "treatment": "Psychiatric Stabilization",
            "details": "1:1 safety observation, psychiatric medication titration, daily group therapy",
            "meds": ["Sertraline 50mg", "Hydroxyzine PRN"],
            "tests": ["Urine Drug Screen", "TSH", "CBC", "CMP"],
            "diet": "Regular",
            "los": 5,
            "vitals": (118, 74, 84, 98.4, 16, 99),
        },
    ],
}

# Target active census per ward (totals 212 active out of 300 beds = 70.7% occupancy)
TARGET_ACTIVE_BY_WARD: dict[str, int] = {
    "ED": 21,
    "ICU": 23,
    "MEDSURG": 78,
    "CARDIO": 25,
    "ORTHO": 24,
    "PEDS": 20,
    "MATERNITY": 14,
    "BEHAV": 7,
}


def _random_dob(rng: random.Random, ward_code: str) -> str:
    """Generate an age-appropriate date of birth for the given ward."""
    today = date.today()
    if ward_code == "PEDS":
        age = rng.randint(1, 16)
    elif ward_code == "MATERNITY":
        age = rng.randint(20, 41)
    elif ward_code == "CARDIO":
        age = rng.randint(48, 86)
    else:
        age = rng.randint(19, 84)
    days_offset = rng.randint(0, 364)
    dob = today - timedelta(days=age * 365 + days_offset)
    return dob.isoformat()


def _random_insurance(rng: random.Random, patient_age: int, ward_code: str) -> InsuranceInfo:
    """Generate realistic payer mix (~84% insured across payer types, ~16% uninsured)."""
    roll = rng.random()
    if roll < 0.16:
        ins_type = rng.choices(
            UNINSURED_TYPES, weights=[0.55, 0.25, 0.20], k=1
        )[0]
        provider = rng.choice(INSURANCE_PROVIDERS[ins_type])
        return InsuranceInfo(
            has_insurance=False,
            insurance_type=ins_type,
            provider_name=provider,
            policy_number="N/A",
            group_number="N/A",
            copay_amount=0.0,
            deductible_remaining=0.0,
            pre_auth_status="N/A",
        )

    # Insured patient
    if patient_age >= 65:
        ins_type = rng.choices(
            ["Medicare", "Private / Commercial PPO", "TRICARE / VA"],
            weights=[0.78, 0.14, 0.08],
            k=1,
        )[0]
    elif ward_code == "ORTHO" and rng.random() < 0.22:
        ins_type = rng.choice(["Workers' Compensation", "Auto / Liability"])
    else:
        ins_type = rng.choices(
            list(INSURED_TYPES),
            weights=[0.36, 0.22, 0.08, 0.18, 0.06, 0.04, 0.04, 0.02],
            k=1,
        )[0]

    provider = rng.choice(INSURANCE_PROVIDERS[ins_type])
    policy_num = f"POL-{rng.randint(100000, 999999)}"
    group_num = f"GRP-{rng.randint(1000, 9999)}"
    copay = 0.0 if ins_type in ("Medicaid", "Workers' Compensation") else rng.choice([100.0, 250.0, 350.0, 500.0])
    deductible = 0.0 if ins_type in ("Medicaid", "Workers' Compensation") else rng.choice([0.0, 500.0, 1200.0, 2500.0])
    pre_auth = rng.choices(["Approved", "Pending", "Not Required"], weights=[0.65, 0.15, 0.20], k=1)[0]

    return InsuranceInfo(
        has_insurance=True,
        insurance_type=ins_type,
        provider_name=provider,
        policy_number=policy_num,
        group_number=group_num,
        copay_amount=copay,
        deductible_remaining=deductible,
        pre_auth_status=pre_auth,
    )


def _build_ailment_and_vitals(
    rng: random.Random, tpl: dict[str, Any]
) -> tuple[Any, VitalSigns]:
    """Instantiate the polymorphic Ailment subclass and jittered VitalSigns."""
    cat = tpl["category"]
    if cat == "Injury":
        ailment = InjuryAilment(
            injury_type=tpl["injury_type"],
            body_site=tpl["body_site"],
            mechanism=tpl["mechanism"],
            severity=tpl["severity"],
            chief_complaint=tpl["complaint"],
            primary_diagnosis=tpl["diagnosis"],
            icd10_code=tpl["icd10"],
        )
    elif cat == "Illness":
        ailment = IllnessAilment(
            illness_type=tpl["illness_type"],
            onset_type=tpl["onset_type"],
            is_contagious=tpl["is_contagious"],
            isolation_precaution=tpl["isolation_precaution"],
            chief_complaint=tpl["complaint"],
            primary_diagnosis=tpl["diagnosis"],
            icd10_code=tpl["icd10"],
        )
    else:
        ailment = OtherConditionAilment(
            condition_type=tpl["condition_type"],
            requires_monitoring=tpl["requires_monitoring"],
            chief_complaint=tpl["complaint"],
            primary_diagnosis=tpl["diagnosis"],
            icd10_code=tpl["icd10"],
        )

    sbp, dbp, hr, temp, rr, spo2 = tpl["vitals"]
    vitals = VitalSigns(
        systolic_bp=max(65, min(220, sbp + rng.randint(-8, 8))),
        diastolic_bp=max(40, min(130, dbp + rng.randint(-6, 6))),
        heart_rate=max(45, min(160, hr + rng.randint(-8, 8))),
        temperature_f=round(max(95.5, min(104.0, temp + rng.uniform(-0.4, 0.5))), 1),
        respiratory_rate=max(10, min(40, rr + rng.randint(-2, 2))),
        spo2_percent=max(82, min(100, spo2 + rng.randint(-2, 1))),
    )
    return ailment, vitals


def populate_sample_hospital_data(hospital: HospitalSystem, seed: int = 300) -> dict[str, int]:
    """Populate a fresh HospitalSystem with a realistic 300-bed hospital census.

    Returns counts of active_admissions, historical_discharges, cleaning_beds,
    and maintenance_beds created.
    """
    rng = random.Random(seed)
    hospital._initialize_300_beds()
    hospital.admissions.clear()
    hospital._next_admission_seq = 1
    hospital._next_mrn_seq = 10001

    now = datetime.now()
    active_created = 0
    discharged_created = 0

    # 1. Create active inpatients across all 8 wards
    for ward_code, target_count in TARGET_ACTIVE_BY_WARD.items():
        templates = CLINICAL_TEMPLATES[ward_code]
        for _ in range(target_count):
            tpl = rng.choice(templates)
            first = rng.choice(FIRST_NAMES)
            last = rng.choice(LAST_NAMES)
            sex = "Female" if ward_code == "MATERNITY" else rng.choice(SEX_OPTIONS[:2])
            dob = _random_dob(rng, ward_code)
            mrn = hospital.generate_mrn()

            patient = Patient(
                patient_id=mrn,
                full_name=f"{first} {last}",
                date_of_birth=dob,
                sex=sex,
                blood_type=rng.choice(BLOOD_TYPES[:-1]),
                phone=f"555-{rng.randint(200, 999)}-{rng.randint(1000, 9999)}",
                address=f"{rng.randint(100, 9800)} Oakwood Ave, Metro City",
                emergency_contact_name=f"{rng.choice(FIRST_NAMES)} {last}",
                emergency_contact_relation=rng.choice(["Spouse", "Parent", "Sibling", "Adult Child"]),
                emergency_contact_phone=f"555-{rng.randint(200, 999)}-{rng.randint(1000, 9999)}",
                allergies=list(rng.choice(ALLERGY_POOL)),
                chronic_conditions=list(rng.choice(CHRONIC_POOL)),
            )

            insurance = _random_insurance(rng, patient.age, ward_code)
            ailment, vitals = _build_ailment_and_vitals(rng, tpl)
            treatment = TreatmentPlan(
                treatment_needed=tpl["treatment"],
                treatment_details=tpl["details"],
                attending_physician=rng.choice(PHYSICIANS_BY_WARD[ward_code]),
                estimated_los_days=tpl["los"],
                medications_ordered=list(tpl["meds"]),
                diagnostic_tests=list(tpl["tests"]),
                diet_order=tpl["diet"] if tpl["diet"] in DIET_ORDERS else "Regular",
                code_status=rng.choices(CODE_STATUSES, weights=[0.88, 0.07, 0.03, 0.02], k=1)[0],
            )

            admit_dt = now - timedelta(
                days=rng.randint(0, max(1, tpl["los"])),
                hours=rng.randint(1, 22),
            )
            source = (
                "Scheduled Elective"
                if tpl.get("condition_type") == "Scheduled Elective Surgery"
                else rng.choice(ADMISSION_SOURCES)
            )

            hospital.admit_patient(
                patient=patient,
                insurance=insurance,
                ailment=ailment,
                vitals=vitals,
                treatment=treatment,
                triage_acuity=tpl["acuity"],
                admission_source=source,
                preferred_ward=ward_code,
                admit_timestamp=admit_dt.isoformat(timespec="seconds"),
            )
            active_created += 1

    # 2. Create 28 historical discharged patients (and clear their beds back to Available)
    discharge_wards = ["MEDSURG", "ED", "ORTHO", "CARDIO", "PEDS", "MATERNITY"]
    for _ in range(28):
        ward_code = rng.choice(discharge_wards)
        tpl = rng.choice(CLINICAL_TEMPLATES[ward_code])
        first = rng.choice(FIRST_NAMES)
        last = rng.choice(LAST_NAMES)
        sex = "Female" if ward_code == "MATERNITY" else rng.choice(SEX_OPTIONS[:2])
        dob = _random_dob(rng, ward_code)
        patient = Patient(
            patient_id=hospital.generate_mrn(),
            full_name=f"{first} {last}",
            date_of_birth=dob,
            sex=sex,
            blood_type=rng.choice(BLOOD_TYPES[:-1]),
            phone=f"555-{rng.randint(200, 999)}-{rng.randint(1000, 9999)}",
            allergies=list(rng.choice(ALLERGY_POOL)),
        )
        insurance = _random_insurance(rng, patient.age, ward_code)
        ailment, vitals = _build_ailment_and_vitals(rng, tpl)
        treatment = TreatmentPlan(
            treatment_needed=tpl["treatment"],
            treatment_details=tpl["details"],
            attending_physician=rng.choice(PHYSICIANS_BY_WARD[ward_code]),
            estimated_los_days=tpl["los"],
            medications_ordered=list(tpl["meds"]),
            diagnostic_tests=list(tpl["tests"]),
            diet_order=tpl["diet"],
        )

        admit_dt = now - timedelta(days=rng.randint(6, 18), hours=rng.randint(1, 12))
        discharge_dt = admit_dt + timedelta(days=max(1, tpl["los"] + rng.randint(-1, 2)))
        if discharge_dt >= now:
            discharge_dt = now - timedelta(hours=rng.randint(2, 12))

        rec = hospital.admit_patient(
            patient=patient,
            insurance=insurance,
            ailment=ailment,
            vitals=vitals,
            treatment=treatment,
            triage_acuity=tpl["acuity"],
            admission_source=rng.choice(ADMISSION_SOURCES),
            preferred_ward=ward_code,
            admit_timestamp=admit_dt.isoformat(timespec="seconds"),
        )
        disposition = rng.choices(
            DISCHARGE_DISPOSITIONS[:6],
            weights=[0.52, 0.18, 0.12, 0.10, 0.04, 0.04],
            k=1,
        )[0]
        final_status = "AMA (Against Medical Advice)" if "AMA" in disposition else "Discharged"
        hospital.discharge_patient(
            admission_id=rec.admission_id,
            disposition=disposition,
            discharge_summary=f"Completed {tpl['treatment']}. Stable at discharge.",
            final_status=final_status,
            discharge_timestamp=discharge_dt.isoformat(timespec="seconds"),
        )
        discharged_created += 1

    # Clear discharged beds back to Available, then set a realistic subset to Cleaning / Maintenance
    hospital.clear_all_cleaning_beds()

    cleaning_count = 0
    maintenance_count = 0
    available_beds = hospital.get_available_beds()
    rng.shuffle(available_beds)

    for bed in available_beds[:12]:
        hospital.set_bed_status(bed.bed_id, "Cleaning/Turnover")
        cleaning_count += 1
    for bed in available_beds[12:16]:
        hospital.set_bed_status(bed.bed_id, "Maintenance")
        maintenance_count += 1

    return {
        "active_admissions": active_created,
        "historical_discharges": discharged_created,
        "cleaning_beds": cleaning_count,
        "maintenance_beds": maintenance_count,
    }
