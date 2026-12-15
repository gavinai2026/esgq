"""Regenerate the binary sample files. Text samples are written by hand.

Run from the repository root:

    python scripts/build_sample_files.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from docx import Document
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from tests.support import build_plaintext_pdf  # noqa: E402

QUESTIONNAIRES = ROOT / "samples" / "questionnaires"
EVIDENCE = ROOT / "samples" / "evidence" / "northline"

ECOVADIS_ROWS = [
    ["id", "section", "question", "answer_type", "unit", "framework", "topic"],
    [
        "EV1",
        "Climate",
        "What share of purchased electricity came from renewable sources in 2024?",
        "percent",
        "%",
        "EcoVadis-style",
        "climate",
    ],
    [
        "EV2",
        "Environment",
        "Which sites are certified to ISO 14001?",
        "text",
        "",
        "EcoVadis-style",
        "environment",
    ],
    [
        "EV3",
        "Procurement",
        "What percentage of procurement spend was with suppliers that had signed the supplier code of conduct?",
        "percent",
        "%",
        "EcoVadis-style",
        "procurement",
    ],
    [
        "EV4",
        "Labor",
        "Does the company prohibit child labor?",
        "yes_no",
        "",
        "EcoVadis-style",
        "labor",
    ],
    [
        "EV5",
        "Labor",
        "Has a living wage assessment been completed?",
        "yes_no",
        "",
        "EcoVadis-style",
        "labor",
    ],
    [
        "EV6",
        "Environment",
        "What percentage of operational waste was recycled or composted in 2024?",
        "percent",
        "%",
        "EcoVadis-style",
        "environment",
    ],
    [
        "EV7",
        "Ethics",
        "Can employees report ethics concerns through an independent channel?",
        "yes_no",
        "",
        "EcoVadis-style",
        "ethics",
    ],
]

ESRS_SECTIONS = [
    (
        "Climate",
        [
            (
                "E1.6 What were gross Scope 1 greenhouse gas emissions in 2024?",
                [("Type", "number"), ("Unit", "tCO2e")],
            ),
            (
                "E1.7 What were gross Scope 2 greenhouse gas emissions in 2024 using the market-based method?",
                [("Type", "number"), ("Unit", "tCO2e")],
            ),
            (
                "E1.4 State the emissions reduction target and its baseline.",
                [("Type", "text")],
            ),
            (
                "E1.1 Was a climate transition plan adopted?",
                [("Type", "yes_no")],
            ),
        ],
    ),
    (
        "Workforce",
        [
            (
                "S1.6 How many people did the company employ at year end 2024?",
                [("Type", "number")],
            ),
        ],
    ),
    (
        "Conduct",
        [
            (
                "G1.1 Does the company prohibit child labor and forced labor?",
                [("Type", "yes_no")],
            ),
        ],
    ),
    (
        "Ecosystems",
        [
            (
                "E4.1 Has a biodiversity impact assessment been completed?",
                [("Type", "yes_no")],
            ),
        ],
    ),
]

PDF_PAGES = [
    [
        "FICTIONAL EXAMPLE. Northline Packaging Co. is not a real company.",
        "The figures in this file were invented so people can try esgq.",
        "",
        "Greenhouse gas inventory 2024",
        "",
        "This greenhouse gas inventory covers calendar year 2024.",
        "Gross Scope 1 greenhouse gas emissions in 2024 were 4,280 tCO2e.",
        "Gross Scope 2 greenhouse gas emissions in 2024 were 6,150 tCO2e",
        "using the market-based method.",
        "Gross Scope 2 greenhouse gas emissions in 2024 were 7,040 tCO2e",
        "using the location-based method.",
    ],
    [
        "Reported Scope 3 emissions for 2024 cover purchased goods and",
        "services, upstream transportation, and business travel, totaling",
        "41,900 tCO2e. Other Scope 3 categories have not been calculated.",
        "",
        "Northline's target is a 42% absolute reduction in Scope 1 and",
        "Scope 2 emissions by 2030, from a 2022 baseline of 18,600 tCO2e.",
        "The target has been submitted to the Science Based Targets",
        "initiative and is not yet validated.",
        "",
        "A climate transition plan was adopted by the board in June 2024.",
    ],
]


def main() -> None:
    _write_xlsx()
    _write_docx()
    _write_pdf()
    print("Wrote sample xlsx, docx, and pdf files.")


def _write_xlsx() -> None:
    workbook = Workbook()
    sheet = workbook.active
    if sheet is None:
        sheet = workbook.create_sheet("Questions")
    sheet.title = "Questions"
    for row in ECOVADIS_ROWS:
        sheet.append(row)
    path = QUESTIONNAIRES / "ecovadis-style.xlsx"
    workbook.save(path)


def _write_docx() -> None:
    document = Document()
    document.add_heading("ESRS-style request", level=0)
    document.add_paragraph(
        "FICTIONAL EXAMPLE. Northline Packaging Co. is not a real company. "
        "This questionnaire was written for the esgq sample pack."
    )
    document.add_paragraph("Framework: ESRS-style")
    for section, questions in ESRS_SECTIONS:
        document.add_heading(section, level=1)
        for text, fields in questions:
            document.add_heading(text, level=2)
            for name, value in fields:
                document.add_paragraph(f"{name}: {value}")
    path = QUESTIONNAIRES / "esrs-style.docx"
    document.save(path)


def _write_pdf() -> None:
    path = EVIDENCE / "ghg-inventory-2024.pdf"
    path.write_bytes(build_plaintext_pdf(PDF_PAGES))


if __name__ == "__main__":
    main()
