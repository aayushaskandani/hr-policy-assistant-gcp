"""Generate realistic synthetic enterprise HR policy documents (PDF, DOCX, PPTX).

Usage:
    uv run python scripts/generate_sample_docs.py
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.shared import Pt
from pptx import Presentation
from pptx.util import Inches
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "policies"


def build_leave_pdf(path: Path) -> None:
    doc = SimpleDocTemplate(
        str(path),
        pagesize=LETTER,
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title="Acme Corp Leave and Time Off Policy",
        author="Acme Human Resources",
    )
    styles = getSampleStyleSheet()
    h1 = styles["Heading1"]
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], spaceBefore=14, spaceAfter=6)
    body = ParagraphStyle("Body", parent=styles["Normal"], leading=15, spaceAfter=8)

    story = [
        Paragraph("Acme Corp — Leave & Paid Time Off (PTO) Policy", h1),
        Paragraph("Category: Leave & Time Off | Version: 3.2 | Effective Date: 2026-01-01", body),
        Spacer(1, 10),
        Paragraph("1. Paid Time Off (PTO) Accrual", h2),
        Paragraph(
            "Full-time salaried and hourly employees accrue Paid Time Off (PTO) on a bi-weekly basis "
            "starting on their first day of employment. Part-time employees working at least 20 hours "
            "per week accrue PTO on a pro-rata basis.",
            body,
        ),
        Table(
            [
                ["Tenure", "Annual PTO Days", "Monthly Accrual"],
                ["0 – 2 years", "18 days", "1.50 days"],
                ["3 – 5 years", "22 days", "1.83 days"],
                ["6+ years", "26 days", "2.17 days"],
            ],
            colWidths=[2.0 * inch, 2.0 * inch, 2.0 * inch],
            style=TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            ),
        ),
        Spacer(1, 10),
        Paragraph("2. Carry-Over and Payout Rules", h2),
        Paragraph(
            "Employees may carry over up to 5 unused PTO days into the next calendar year. "
            "Unused PTO exceeding 5 days expires on December 31 unless local labor laws require "
            "greater carryover or payout. Requests for more than 5 consecutive PTO days must be "
            "submitted in Workday at least 14 calendar days in advance for manager approval.",
            body,
        ),
        Paragraph("3. Sick & Mental Health Leave", h2),
        Paragraph(
            "All regular employees receive 10 paid sick and mental health days each calendar year, "
            "front-loaded on January 1. Sick leave does not roll over between years and is not paid "
            "out upon separation. A physician's note is only required for absences exceeding 3 "
            "consecutive workdays.",
            body,
        ),
        PageBreak(),
        Paragraph("4. Parental Leave", h2),
        Paragraph(
            "Acme Corp provides paid parental leave to support bonding with a newborn, adopted, or "
            "foster child. Primary caregivers receive 16 weeks of leave at 100% base pay. Secondary "
            "caregivers receive 8 weeks of leave at 100% base pay. Parental leave must be taken "
            "within 12 months of the qualifying event and may be split into at most two blocks of "
            "at least 2 weeks each.",
            body,
        ),
        Paragraph("5. Bereavement & Public Holidays", h2),
        Paragraph(
            "Employees are granted up to 5 paid bereavement days for the loss of an immediate family "
            "member (spouse, partner, child, parent, sibling) and 2 paid days for extended family "
            "members. In addition, Acme Corp observes 11 company-paid public holidays annually plus "
            "2 flexible floating holidays of the employee's choice.",
            body,
        ),
        Paragraph("6. Eligibility for Contractors", h2),
        Paragraph(
            "Independent contractors, temporary agency staff, and interns are not eligible for Acme "
            "paid PTO, sick leave, or parental leave programs unless explicitly stated in their "
            "statement of work or required by applicable jurisdiction law.",
            body,
        ),
    ]
    doc.build(story)


def build_expense_pdf(path: Path) -> None:
    doc = SimpleDocTemplate(
        str(path),
        pagesize=LETTER,
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title="Acme Corp Travel and Expense Policy",
        author="Acme Finance & HR",
    )
    styles = getSampleStyleSheet()
    h1 = styles["Heading1"]
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], spaceBefore=14, spaceAfter=6)
    body = ParagraphStyle("Body", parent=styles["Normal"], leading=15, spaceAfter=8)

    story = [
        Paragraph("Acme Corp — Travel & Expense Reimbursement Policy", h1),
        Paragraph("Category: Expenses & Travel | Version: 2.4 | Effective Date: 2026-02-01", body),
        Spacer(1, 10),
        Paragraph("1. Meal Per Diems", h2),
        Paragraph(
            "While traveling on approved company business, employees may expense actual meal costs "
            "up to $75 per day for domestic travel and $100 per day for international travel. "
            "Alcohol is excluded from standard per diem limits except for pre-approved client "
            "entertainment events.",
            body,
        ),
        Paragraph("2. Airfare & Rail Travel", h2),
        Paragraph(
            "Flights under 6 hours must be booked in Economy class using the corporate travel portal "
            "(Navan) at least 14 days prior to departure. Flights of 6 hours or longer may be upgraded "
            "to Premium Economy with manager approval. Business class requires Vice President "
            "approval in writing prior to booking.",
            body,
        ),
        Paragraph("3. Hotel & Lodging Limits", h2),
        Paragraph(
            "Standard hotel nightly caps are $250 per night (before taxes) for standard domestic "
            "cities and $350 per night for designated high-cost cities (New York, San Francisco, "
            "London, Tokyo, Zurich, and Singapore). Stays exceeding the cap require Finance "
            "Director approval.",
            body,
        ),
        PageBreak(),
        Paragraph("4. Receipts & Submission Deadlines", h2),
        Paragraph(
            "Itemized receipts are required for every individual expense of $25 or more. "
            "All expense reports must be submitted in Expensify within 30 calendar days of the "
            "transaction date. Reports submitted more than 60 days after the transaction date "
            "may be denied or treated as taxable income.",
            body,
        ),
        Paragraph("5. Mileage & Ground Transportation", h2),
        Paragraph(
            "Employees using a personal vehicle for business travel are reimbursed at the current "
            "IRS standard mileage rate ($0.70 per mile in 2026). Standard ride-share services "
            "(UberX, Lyft Standard) and airport public transit are reimbursable. Luxury black-car "
            "services require director approval.",
            body,
        ),
        Paragraph("6. Non-Reimbursable Expenses", h2),
        Paragraph(
            "Non-reimbursable items include personal travel extensions, airline lounge memberships "
            "(unless covered by a VP travel exception), traffic or parking fines, mini-bar items, "
            "and personal electronics not approved under the Home Office Stipend.",
            body,
        ),
    ]
    doc.build(story)


def build_remote_docx(path: Path) -> None:
    doc = Document()
    doc.core_properties.title = "Acme Corp Remote Work and Equipment Policy"
    doc.core_properties.category = "Remote Work"

    doc.add_heading("Acme Corp — Remote Work & Equipment Policy", level=0)
    meta = doc.add_paragraph("Category: Remote Work | Version: 4.0 | Effective Date: 2026-01-15")
    meta.runs[0].italic = True

    doc.add_heading("1. Hybrid & Remote Work Classifications", level=1)
    doc.add_paragraph(
        "Employees assigned to a hub city (within 35 miles of an Acme office) follow the Hybrid "
        "Work Model and are expected in the office 3 days per week (Tuesday, Wednesday, and "
        "Thursday are core anchor days). Employees designated as Remote-First in their offer letter "
        "or approved via the Remote Work Request form may work primarily from home."
    )

    doc.add_heading("2. Core Collaboration Hours", level=1)
    doc.add_paragraph(
        "Regardless of work location, all employees must maintain core collaboration availability "
        "from 10:00 AM to 3:00 PM in their team's anchor time zone to support synchronous meetings, "
        "design reviews, and incident response."
    )

    doc.add_heading("3. Home Office Equipment Stipend", level=1)
    p = doc.add_paragraph(
        "New full-time employees receive a one-time $1,000 Home Office Stipend to purchase "
        "ergonomic furniture, an external monitor, keyboard, mouse, webcam, or noise-cancelling "
        "headset. The stipend must be used within 90 days of the employee's start date. "
        "Additionally, Acme reimburses up to $75 per month for high-speed home internet service "
        "via the monthly expense tool."
    )
    for run in p.runs:
        run.font.size = Pt(11)

    doc.add_heading("4. Company-Issued Hardware", level=1)
    doc.add_paragraph(
        "All laptops, YubiKeys, and mobile test devices remain the property of Acme Corp and must "
        "be enrolled in corporate MDM with full-disk encryption enabled. Hardware refreshes occur "
        "every 36 months. Upon separation, company-issued hardware must be returned within 10 "
        "business days using the prepaid shipping kit provided by IT."
    )

    doc.add_heading("5. Work From Anywhere (Temporary Relocation)", level=1)
    doc.add_paragraph(
        "Full-time employees in good standing may work remotely from an approved domestic or "
        "international location for up to 4 weeks (20 business days) per calendar year. Requests "
        "for international temporary work must be submitted to HR and Legal at least 30 days in "
        "advance to verify tax, visa, and export-control compliance. Embargoed jurisdictions "
        "are strictly prohibited."
    )

    doc.save(str(path))


def build_security_docx(path: Path) -> None:
    doc = Document()
    doc.core_properties.title = "Acme Corp Code of Conduct and AI Acceptable Use Policy"
    doc.core_properties.category = "Security & Conduct"

    doc.add_heading("Acme Corp — Code of Conduct & AI Acceptable Use Policy", level=0)
    meta = doc.add_paragraph(
        "Category: Security & Conduct | Version: 2.1 | Effective Date: 2026-03-01"
    )
    meta.runs[0].italic = True

    doc.add_heading("1. Acceptable Use of Generative AI", level=1)
    doc.add_paragraph(
        "Employees may use only Acme-approved enterprise AI tools (such as the internal HR Policy "
        "Assistant and enterprise Gemini Workspace) for business tasks. Employees MUST NOT paste "
        "customer personally identifiable information (PII), payroll data, medical records, "
        "trade secrets, API keys, or proprietary source code into unapproved consumer AI services."
    )

    doc.add_heading("2. Workplace Respect & Anti-Harassment", level=1)
    doc.add_paragraph(
        "Acme Corp maintains a zero-tolerance policy for harassment, discrimination, bullying, or "
        "retaliation based on race, gender, religion, age, disability, sexual orientation, veteran "
        "status, or any other protected characteristic. All complaints are investigated promptly "
        "and confidentially by People Operations and Legal."
    )

    doc.add_heading("3. Confidentiality & Data Privacy", level=1)
    doc.add_paragraph(
        "Access to employee personnel files, compensation bands, and performance records is "
        "strictly limited to authorized HR partners and direct management chains on a "
        "need-to-know basis. Employees may never attempt to access or query another coworker's "
        "private salary, leave balance, or disciplinary record."
    )

    doc.add_heading("4. Conflicts of Interest", level=1)
    doc.add_paragraph(
        "Employees must disclose any outside employment, board seats, advisory roles, or "
        "financial interests exceeding 5% in a vendor, customer, or competitor via the Annual "
        "Ethics Disclosure Form. Gifts or hospitality valued above $100 from external vendors must "
        "be declined or pre-approved by Compliance."
    )

    doc.add_heading("5. Reporting & Whistleblower Protection", level=1)
    doc.add_paragraph(
        "Suspected policy violations, security incidents, or unethical conduct should be reported "
        "immediately to ethics@acme.corp, Security Operations (secops@acme.corp), or the anonymous "
        "24/7 Ethics Hotline (1-800-555-0199). Good-faith reporters are strictly protected from "
        "retaliation."
    )

    doc.save(str(path))


def build_benefits_pptx(path: Path) -> None:
    prs = Presentation()
    prs.core_properties.title = "Acme Corp Benefits and Wellness Guide"
    prs.core_properties.category = "Benefits & Compensation"

    slides_data = [
        (
            "Acme Corp — Benefits & Wellness Guide",
            [
                "Category: Benefits & Compensation",
                "Version: 2026.1 | Effective Date: 2026-01-01",
                "Comprehensive overview of health, retirement, learning, and wellness perks.",
            ],
        ),
        (
            "Medical, Dental & Vision Coverage",
            [
                "Coverage begins on the first day of employment (no waiting period).",
                "Acme pays 90% of employee medical premiums and 75% of dependent premiums.",
                "Options include a PPO plan, an HDHP with HSA ($1,000 individual / $2,000 family employer seed), and HMO plans in select states.",
                "Annual open enrollment runs from November 1 to November 15 each year.",
            ],
        ),
        (
            "401(k) Retirement Savings Match",
            [
                "Employees are eligible to contribute immediately upon hire, up to annual IRS limits.",
                "Acme matches 100% of the first 4% of eligible pay contributed, plus 50% of the next 2%.",
                "Total maximum employer match equals 5% of base compensation when you contribute 6%.",
                "All employer matching contributions vest 100% immediately (no cliff vesting).",
            ],
        ),
        (
            "Learning & Development Stipend",
            [
                "Full-time employees receive $2,500 per calendar year for job-related courses, certifications, books, and conferences.",
                "Cloud and AI certifications (such as GCP Professional ML Engineer) are pre-approved.",
                "Manager approval is required for single purchases over $500; unused funds do not roll over.",
                "Employees also receive 2 dedicated paid learning days per year.",
            ],
        ),
        (
            "Wellness Allowance & Employee Assistance",
            [
                "Annual Wellness Allowance: $600 per calendar year for gym memberships, fitness classes, ergonomic apps, or mental health tools.",
                "Employee Assistance Program (EAP): 8 free confidential counseling sessions per issue per year for employees and household members.",
                "Commuter Benefits: Up to $325/month pre-tax transit or parking contribution where eligible.",
            ],
        ),
    ]

    for idx, (title, bullets) in enumerate(slides_data):
        layout = prs.slide_layouts[0] if idx == 0 else prs.slide_layouts[1]
        slide = prs.slides.add_slide(layout)
        slide.shapes.title.text = title
        if idx == 0:
            subtitle = slide.placeholders[1]
            subtitle.text = "\n".join(bullets)
        else:
            tf = slide.placeholders[1].text_frame
            tf.clear()
            for b_idx, bullet in enumerate(bullets):
                p = tf.paragraphs[0] if b_idx == 0 else tf.add_paragraph()
                p.text = bullet
                p.level = 0
                p.space_after = Inches(0.12)

    prs.save(str(path))


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_leave_pdf(OUT_DIR / "acme_leave_and_pto_policy.pdf")
    build_expense_pdf(OUT_DIR / "acme_expense_and_travel_policy.pdf")
    build_remote_docx(OUT_DIR / "acme_remote_work_and_equipment_policy.docx")
    build_security_docx(OUT_DIR / "acme_code_of_conduct_and_ai_security.docx")
    build_benefits_pptx(OUT_DIR / "acme_benefits_and_wellness_guide.pptx")
    print(f"Generated 5 synthetic HR policy files in {OUT_DIR}")


if __name__ == "__main__":
    main()
