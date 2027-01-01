<<<<<<< HEAD
"""Professional PDF report generator for The Sweep."""

from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


# -------------------------------------------------------------------
# THE SWEEP REPORT
# -------------------------------------------------------------------

def generate_pdf_report(
    output_path: Path,
    *,
    filename: str,
    report: dict,
    analysis: dict | None = None,
) -> Path:

    output_path.parent.mkdir(parents=True, exist_ok=True)

    analysis = analysis or {}

    styles = getSampleStyleSheet()

    title = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=27,
        leading=31,
        textColor=colors.HexColor("#173b35"),
        alignment=TA_LEFT,
        spaceAfter=8,
    )

    cover_subtitle = ParagraphStyle(
        "CoverSubtitle",
        parent=styles["Normal"],
        fontSize=12,
        leading=18,
        textColor=colors.HexColor("#667085"),
        spaceAfter=12,
    )

    section = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=23,
        textColor=colors.HexColor("#173b35"),
        spaceBefore=8,
        spaceAfter=10,
    )

    subsection = ParagraphStyle(
        "Subsection",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#344054"),
        spaceBefore=8,
        spaceAfter=6,
    )

    body = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#344054"),
        spaceAfter=7,
    )

    small = ParagraphStyle(
        "Small",
        parent=styles["BodyText"],
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#667085"),
        spaceAfter=4,
    )

    insight = ParagraphStyle(
        "Insight",
        parent=styles["BodyText"],
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#344054"),
        leftIndent=8,
        rightIndent=8,
        spaceBefore=5,
        spaceAfter=8,
    )

    chart_title = ParagraphStyle(
        "ChartTitle",
        parent=styles["Heading4"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#173b35"),
        spaceBefore=6,
        spaceAfter=5,
    )

    story = []

    before = report.get("before", {})
    after = report.get("after", {})
    changes = report.get("changes", {})
    before_analysis = report.get("analysis", {})
    after_analysis = report.get("after_analysis", {})

    intelligence = analysis.get(
        "data_intelligence",
        before_analysis.get("data_intelligence", {}),
    )

    provenance = analysis.get(
        "provenance",
        before_analysis.get("provenance"),
    )

    # ================================================================
    # COVER
    # ================================================================

    story.append(Spacer(1, 25 * mm))

    story.append(
        Paragraph(
            "THE SWEEP",
            title,
        )
    )

    story.append(
        Paragraph(
            "Data Quality & Cleaning Report",
            cover_subtitle,
        )
    )

    story.append(
        Paragraph(
            "Clear data. Confident decisions.",
            ParagraphStyle(
                "Tagline",
                parent=cover_subtitle,
                fontSize=15,
                textColor=colors.HexColor("#2f6f5b"),
            ),
        )
    )

    story.append(Spacer(1, 12 * mm))

    story.append(
        _cover_box(
            [
                ["Dataset", filename],
                ["Job ID", str(report.get("job_id", "N/A"))],
                ["Rows analysed", str(before.get("rows", 0))],
                ["Columns analysed", str(before.get("columns", 0))],
                [
                    "Quality grade",
                    str(
                        intelligence.get(
                            "quality_grade",
                            "Not available",
                        )
                    ),
                ],
            ]
        )
    )

    story.append(Spacer(1, 15 * mm))

    story.append(
        Paragraph(
            _executive_statement(
                before,
                after,
                changes,
                intelligence,
            ),
            body,
        )
    )

    story.append(
        Spacer(1, 15 * mm)
    )

    story.append(
        Paragraph(
            "Generated automatically from the analysis, cleaning audit trail, "
            "validation results and visual diagnostics produced by The Sweep.",
            small,
        )
    )

    story.append(PageBreak())

    # ================================================================
    # 1. EXECUTIVE FINDINGS
    # ================================================================

    story.append(
        Paragraph(
            "1. Executive Findings",
            section,
        )
    )

    story.append(
        Paragraph(
            "This section summarizes the most important observations from "
            "the dataset before and after cleaning. The findings below are "
            "calculated from the recorded analysis rather than manually entered.",
            body,
        )
    )

    story.append(
        _kpi_table(
            [
                (
                    "QUALITY SCORE",
                    intelligence.get(
                        "quality_score",
                        "N/A",
                    ),
                ),
                (
                    "COMPLETENESS",
                    f"{intelligence.get('completeness_score', 'N/A')}%",
                ),
                (
                    "DUPLICATES",
                    before.get("duplicates", 0),
                ),
                (
                    "MISSING CELLS",
                    before.get("missing_values", 0),
                ),
            ]
        )
    )

    story.append(Spacer(1, 8))

    for finding in _build_findings(
        before,
        after,
        changes,
        intelligence,
        provenance,
    ):
        story.append(
            _insight_box(
                finding["title"],
                finding["text"],
                finding["level"],
            )
        )

    # ================================================================
    # 2. DATASET PROFILE
    # ================================================================

    story.append(
        Paragraph(
            "2. Dataset Profile",
            section,
        )
    )

    story.append(
        Paragraph(
            _dataset_profile_text(
                before,
                intelligence,
            ),
            body,
        )
    )

    profile_data = [
        ["Metric", "Before cleaning", "After cleaning", "Change"],
        [
            "Rows",
            _fmt(before.get("rows")),
            _fmt(after.get("rows")),
            _change(
                before.get("rows", 0),
                after.get("rows", 0),
            ),
        ],
        [
            "Columns",
            _fmt(before.get("columns")),
            _fmt(after.get("columns")),
            _change(
                before.get("columns", 0),
                after.get("columns", 0),
            ),
        ],
        [
            "Missing cells",
            _fmt(before.get("missing_values")),
            _fmt(after.get("missing_values")),
            _change(
                before.get("missing_values", 0),
                after.get("missing_values", 0),
            ),
        ],
        [
            "Duplicate rows",
            _fmt(before.get("duplicates")),
            _fmt(after.get("duplicates")),
            _change(
                before.get("duplicates", 0),
                after.get("duplicates", 0),
            ),
        ],
        [
            "Empty rows",
            _fmt(before.get("empty_rows")),
            _fmt(after.get("empty_rows", 0)),
            _change(
                before.get("empty_rows", 0),
                after.get("empty_rows", 0),
            ),
        ],
        [
            "Empty columns",
            _fmt(before.get("empty_columns")),
            _fmt(after.get("empty_columns", 0)),
            _change(
                before.get("empty_columns", 0),
                after.get("empty_columns", 0),
            ),
        ],
    ]

    story.append(_data_table(profile_data))

    # ================================================================
    # 3. QUALITY ANALYSIS
    # ================================================================

    story.append(
        Paragraph(
            "3. Data Quality Analysis",
            section,
        )
    )

    story.append(
        Paragraph(
            _quality_analysis_text(
                before_analysis,
                after_analysis,
                intelligence,
            ),
            body,
        )
    )

    missing = before_analysis.get(
        "missing_values",
        {},
    )

    if missing:
        story.append(
            Paragraph(
                "Missing-value concentration",
                subsection,
            )
        )

        missing_rows = [
            ["Column", "Missing cells"]
        ]

        for column, count in sorted(
            missing.items(),
            key=lambda item: item[1],
            reverse=True,
        )[:15]:

            missing_rows.append(
                [
                    str(column),
                    str(count),
                ]
            )

        story.append(
            _data_table(missing_rows)
        )

    # ================================================================
    # 4. BEFORE CLEANING VISUAL ANALYSIS
    # ================================================================

    charts_before = before_analysis.get(
        "visualizations",
        [],
    )

    if charts_before:

        story.append(PageBreak())

        story.append(
            Paragraph(
                "4. Visual Analysis — Before Cleaning",
                section,
            )
        )

        story.append(
            Paragraph(
                "The following visualizations show the structure, "
                "distribution and relationships detected in the original dataset.",
                body,
            )
        )

        _append_charts(
            story,
            charts_before,
            small,
            chart_title,
            before_analysis,
        )

    # ================================================================
    # 5. CLEANING IMPACT
    # ================================================================

    story.append(PageBreak())

    story.append(
        Paragraph(
            "5. Cleaning Impact",
            section,
        )
    )

    story.append(
        Paragraph(
            _cleaning_impact_text(
                before,
                after,
                changes,
            ),
            body,
        )
    )

    cleaning_rows = [
        ["Cleaning action", "Result"],
        [
            "Rows removed",
            _fmt(
                changes.get(
                    "rows_removed",
                    0,
                )
            ),
        ],
        [
            "Rows removed for missing values",
            _fmt(
                changes.get(
                    "rows_removed_for_missing_values",
                    0,
                )
            ),
        ],
        [
            "Duplicates removed",
            _fmt(
                changes.get(
                    "duplicates_removed",
                    0,
                )
            ),
        ],
        [
            "Columns removed",
            _fmt(
                changes.get(
                    "columns_removed",
                    0,
                )
            ),
        ],
        [
            "Values trimmed",
            _fmt(
                changes.get(
                    "values_trimmed",
                    0,
                )
            ),
        ],
        [
            "Audit events",
            _fmt(
                changes.get(
                    "audit_events_total",
                    0,
                )
            ),
        ],
    ]

    story.append(
        _data_table(cleaning_rows)
    )

    # ================================================================
    # 6. POST-CLEANING ANALYSIS
    # ================================================================

    charts_after = after_analysis.get(
        "visualizations",
        [],
    )

    if after_analysis:

        story.append(
            Paragraph(
                "6. Post-Cleaning Results",
                section,
            )
        )

        story.append(
            Paragraph(
                _post_cleaning_text(
                    before,
                    after,
                ),
                body,
            )
        )

    if charts_after:

        story.append(
            Paragraph(
                "Post-cleaning visual diagnostics",
                subsection,
            )
        )

        _append_charts(
            story,
            charts_after,
            small,
            chart_title,
            after_analysis,
        )

    # ================================================================
    # 7. DATA INTELLIGENCE
    # ================================================================

    story.append(PageBreak())

    story.append(
        Paragraph(
            "7. Data Intelligence",
            section,
        )
    )

    story.append(
        Paragraph(
            "The Sweep performs additional diagnostics beyond basic "
            "missing-value and duplicate checks. These signals help identify "
            "risks that may affect downstream analysis or machine-learning workflows.",
            body,
        )
    )

    intelligence_rows = [
        ["Diagnostic", "Finding"],
        [
            "Quality grade",
            str(
                intelligence.get(
                    "quality_grade",
                    "N/A",
                )
            ),
        ],
        [
            "Quality score",
            _fmt(
                intelligence.get(
                    "quality_score",
                    "N/A",
                )
            ),
        ],
        [
            "Completeness score",
            f"{_fmt(intelligence.get('completeness_score', 'N/A'))}%",
        ],
        [
            "Validity score",
            _score_percent(
                intelligence.get(
                    "validity_score",
                    "N/A",
                )
            ),
        ],
        [
            "PII signals",
            str(
                len(
                    intelligence.get(
                        "pii_findings",
                        [],
                    )
                )
            ),
        ],
        [
            "Potential outlier columns",
            str(
                len(
                    intelligence.get(
                        "outliers",
                        [],
                    )
                )
            ),
        ],
        [
            "Constant columns",
            str(
                len(
                    intelligence.get(
                        "constant_columns",
                        [],
                    )
                )
            ),
        ],
        [
            "High-cardinality columns",
            str(
                len(
                    intelligence.get(
                        "high_cardinality_columns",
                        [],
                    )
                )
            ),
        ],
        [
            "Formula-like cells",
            _fmt(
                intelligence.get(
                    "formula_like_cells",
                    0,
                )
            ),
        ],
    ]

    story.append(
        _data_table(
            intelligence_rows
        )
    )

    story.append(Spacer(1, 8))

    for text in _intelligence_interpretations(
        intelligence
    ):
        story.append(
            Paragraph(
                f"• {_escape(text)}",
                body,
            )
        )

    # ================================================================
    # 8. PROVENANCE
    # ================================================================

    if provenance:

        story.append(
            Paragraph(
                "8. Data Provenance",
                section,
            )
        )

        status = provenance.get(
            "status",
            "unverified",
        )

        confidence = provenance.get(
            "confidence",
            0,
        )

        story.append(
            Paragraph(
                _provenance_text(
                    status,
                    confidence,
                ),
                body,
            )
        )

        provenance_rows = [
            ["Property", "Result"],
            [
                "Assessment",
                str(status).replace(
                    "_",
                    " ",
                ).title(),
            ],
            [
                "Confidence",
                f"{confidence}%",
            ],
        ]

        if provenance.get(
            "source_url"
        ):
            provenance_rows.append(
                [
                    "Source",
                    _escape(
                        str(
                            provenance[
                                "source_url"
                            ]
                        )
                    ),
                ]
            )

        story.append(
            _data_table(
                provenance_rows
            )
        )

        for reason in provenance.get(
            "reasons",
            [],
        )[:8]:

            story.append(
                Paragraph(
                    f"• {_escape(str(reason))}",
                    body,
                )
            )

    # ================================================================
    # 9. CLEANING PLAN
    # ================================================================

    story.append(
        Paragraph(
            "9. Approved Cleaning Plan",
            section,
        )
    )

    plan = report.get(
        "approved_cleaning_plan",
        {},
    )

    operations = plan.get(
        "operations",
        {},
    )

    if operations:

        operation_rows = [
            ["Operation", "Applied"]
        ]

        for operation, enabled in operations.items():

            operation_rows.append(
                [
                    str(operation)
                    .replace(
                        "_",
                        " ",
                    )
                    .title(),
                    "Yes" if enabled else "No",
                ]
            )

        story.append(
            _data_table(
                operation_rows
            )
        )

    missing_plan = plan.get(
        "missing_values",
        {},
    )

    if missing_plan:

        story.append(
            Paragraph(
                "Missing-value treatment",
                subsection,
            )
        )

        missing_plan_rows = [
            ["Column", "Strategy"]
        ]

        for column, strategy in missing_plan.items():

            missing_plan_rows.append(
                [
                    str(column),
                    str(strategy),
                ]
            )

        story.append(
            _data_table(
                missing_plan_rows
            )
        )

    # ================================================================
    # 10. VALIDATION
    # ================================================================

    story.append(
        Paragraph(
            "10. Validation & Audit",
            section,
        )
    )

    validation = report.get(
        "validation",
        {},
    )

    validation_rows = [
        ["Validation check", "Result"]
    ]

    for key, value in validation.items():

        validation_rows.append(
            [
                str(key)
                .replace(
                    "_",
                    " ",
                )
                .title(),
                "PASS" if value is True else str(value),
            ]
        )

    story.append(
        _data_table(
            validation_rows
        )
    )

    story.append(Spacer(1, 8))

    audit_count = changes.get(
        "audit_events_total",
        len(
            changes.get(
                "audit_trail",
                [],
            )
        ),
    )

    story.append(
        Paragraph(
            f"The cleaning operation produced {audit_count} recorded "
            "audit event(s). The original uploaded dataset remains "
            "separate from the cleaned output, allowing the transformation "
            "process to be reviewed without overwriting the source.",
            body,
        )
    )

    # ================================================================
    # 11. ALGORITHM GUIDANCE
    # ================================================================

    guidance = report.get(
        "algorithm_guidance"
    )

    if guidance:

        story.append(
            Paragraph(
                "11. Analytical & Algorithm Guidance",
                section,
            )
        )

        story.append(
            Paragraph(
                "These recommendations are guidance for downstream "
                "analysis or machine-learning workflows. They are not "
                "claims that a particular model will perform best.",
                body,
            )
        )

        _append_guidance(
            story,
            guidance,
            body,
        )

    # ================================================================
    # FINAL CONCLUSION
    # ================================================================

    story.append(PageBreak())

    story.append(
        Paragraph(
            "Final Assessment",
            section,
        )
    )

    story.append(
        Paragraph(
            _final_assessment(
                before,
                after,
                intelligence,
                changes,
            ),
            body,
        )
    )

    story.append(
        Spacer(1, 15)
    )

    story.append(
        _conclusion_box(
            "The Sweep assessment",
            _final_conclusion(
                before,
                after,
                intelligence,
            ),
        )
    )

    # ================================================================
    # BUILD
    # ================================================================

    document = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=17 * mm,
        leftMargin=17 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="The Sweep — Data Quality & Cleaning Report",
        author="The Sweep",
    )

    document.build(
        story,
        onFirstPage=_draw_page,
        onLaterPages=_draw_page,
    )

    return output_path


# ====================================================================
# DATA-DRIVEN TEXT
# ====================================================================


def _executive_statement(
    before,
    after,
    changes,
    intelligence,
):
    score = intelligence.get(
        "quality_score"
    )

    grade = intelligence.get(
        "quality_grade",
        "Not classified",
    )

    missing_before = before.get(
        "missing_values",
        0,
    )

    missing_after = after.get(
        "missing_values",
        0,
    )

    if missing_before > missing_after:
        missing_sentence = (
            f"Missing cells decreased from {missing_before:,} "
            f"to {missing_after:,}."
        )
    elif missing_before == missing_after:
        missing_sentence = (
            f"The dataset contains {missing_before:,} missing cell(s), "
            "with no recorded reduction in the cleaning run."
        )
    else:
        missing_sentence = (
            "The recorded cleaning process did not reduce the total "
            "missing-cell count."
        )

    return (
        f"<b>Overall assessment:</b> The dataset received a quality "
        f"score of <b>{_fmt(score)}/100</b> and was classified as "
        f"<b>{_escape(str(grade))}</b>. "
        f"{missing_sentence} "
        f"The cleaning process recorded "
        f"<b>{_fmt(changes.get('audit_events_total', 0))}</b> audit event(s), "
        "providing a traceable record of the transformations applied."
    )


def _build_findings(
    before,
    after,
    changes,
    intelligence,
    provenance,
):

    findings = []

    missing_before = before.get(
        "missing_values",
        0,
    )

    missing_after = after.get(
        "missing_values",
        0,
    )

    if missing_before:
        if missing_after < missing_before:
            findings.append(
                {
                    "title": "Missingness improved",
                    "text": (
                        f"Missing cells decreased from "
                        f"{missing_before:,} to "
                        f"{missing_after:,}, indicating that the "
                        "approved cleaning strategy addressed part "
                        "of the dataset's missingness."
                    ),
                    "level": "positive",
                }
            )
        else:
            findings.append(
                {
                    "title": "Missing data requires attention",
                    "text": (
                        f"The original dataset contains "
                        f"{missing_before:,} missing cell(s). "
                        "Review the column-level missingness analysis "
                        "before using affected fields for modelling."
                    ),
                    "level": "warning",
                }
            )

    duplicates = before.get(
        "duplicates",
        0,
    )

    if duplicates:
        findings.append(
            {
                "title": "Duplicate records detected",
                "text": (
                    f"{duplicates:,} duplicate row(s) were detected "
                    "before cleaning. "
                    f"{changes.get('duplicates_removed', 0):,} "
                    "duplicate row(s) were removed during the approved "
                    "cleaning process."
                ),
                "level": "warning",
            }
        )
    else:
        findings.append(
            {
                "title": "No duplicate rows detected",
                "text": (
                    "The profiling stage did not identify duplicate "
                    "rows in the original dataset."
                ),
                "level": "positive",
            }
        )

    pii = intelligence.get(
        "pii_findings",
        [],
    )

    if pii:
        findings.append(
            {
                "title": "Potential PII signals",
                "text": (
                    f"The intelligence layer identified "
                    f"{len(pii)} potential PII signal(s). "
                    "These findings are indicators based on column "
                    "semantics and should be reviewed before sharing "
                    "the dataset externally."
                ),
                "level": "warning",
            }
        )
    else:
        findings.append(
            {
                "title": "No obvious PII signals",
                "text": (
                    "No obvious personally identifiable information "
                    "signals were detected by the configured semantic checks."
                ),
                "level": "positive",
            }
        )

    outliers = intelligence.get(
        "outliers",
        [],
    )

    if outliers:
        findings.append(
            {
                "title": "Potential outliers detected",
                "text": (
                    f"{len(outliers)} numeric column(s) contain "
                    "potential outlier observations. "
                    "These should be investigated rather than "
                    "automatically removed without domain context."
                ),
                "level": "warning",
            }
        )

    if provenance:

        status = provenance.get(
            "status",
            "unverified",
        )

        if status == "verified":
            findings.append(
                {
                    "title": "Government provenance verified",
                    "text": (
                        "The provenance assessment found strong evidence "
                        "supporting a government source classification."
                    ),
                    "level": "positive",
                }
            )
        elif status == "likely_government":
            findings.append(
                {
                    "title": "Government provenance appears likely",
                    "text": (
                        "The provenance assessment found government-related "
                        "signals, but the evidence is not strong enough "
                        "for the highest-confidence classification."
                    ),
                    "level": "neutral",
                }
            )
        else:
            findings.append(
                {
                    "title": "Source provenance could not be verified",
                    "text": (
                        "No sufficient evidence was found to verify "
                        "government provenance. This does not mean the "
                        "dataset is invalid; it means its origin could "
                        "not be established from the available evidence."
                    ),
                    "level": "warning",
                }
            )

    return findings


def _dataset_profile_text(
    before,
    intelligence,
):

    rows = before.get(
        "rows",
        0,
    )

    columns = before.get(
        "columns",
        0,
    )

    score = intelligence.get(
        "quality_score",
        "N/A",
    )

    return (
        f"The dataset contains <b>{_fmt(rows)}</b> row(s) across "
        f"<b>{_fmt(columns)}</b> column(s). "
        f"The initial quality assessment produced a score of "
        f"<b>{_fmt(score)}/100</b>. "
        "The profile combines structural checks, missingness, "
        "duplicates and additional data-intelligence diagnostics "
        "to establish a baseline before transformation."
    )


def _quality_analysis_text(
    before,
    after,
    intelligence,
):

    completeness = intelligence.get(
        "completeness_score",
        "N/A",
    )

    validity = intelligence.get(
        "validity_score",
        "N/A",
    )

    missing = before.get(
        "missing_values",
        0,
    )

    duplicates = before.get(
        "duplicates",
        0,
    )

    return (
        f"The initial completeness score was <b>{_fmt(completeness)}%</b> "
        f"and the recorded validity score was <b>{_score_percent(validity)}%</b>. "
        f"The profiler identified <b>{_fmt(missing)}</b> missing cell(s) "
        f"and <b>{_fmt(duplicates)}</b> duplicate row(s). "
        "These measurements form the baseline against which the "
        "cleaned output is evaluated."
    )


def _cleaning_impact_text(
    before,
    after,
    changes,
):

    rows_removed = changes.get(
        "rows_removed",
        0,
    )

    duplicates_removed = changes.get(
        "duplicates_removed",
        0,
    )

    columns_removed = changes.get(
        "columns_removed",
        0,
    )

    trimmed = changes.get(
        "values_trimmed",
        0,
    )

    return (
        f"The approved cleaning workflow removed "
        f"<b>{_fmt(rows_removed)}</b> row(s), "
        f"<b>{_fmt(duplicates_removed)}</b> duplicate row(s), "
        f"and <b>{_fmt(columns_removed)}</b> column(s), "
        f"while trimming <b>{_fmt(trimmed)}</b> value(s). "
        "The original source remains preserved separately from "
        "the cleaned output, supporting reproducibility and auditability."
    )


def _post_cleaning_text(
    before,
    after,
):

    missing_before = before.get(
        "missing_values",
        0,
    )

    missing_after = after.get(
        "missing_values",
        0,
    )

    duplicate_before = before.get(
        "duplicates",
        0,
    )

    duplicate_after = after.get(
        "duplicates",
        0,
    )

    return (
        f"After cleaning, the dataset contains "
        f"<b>{_fmt(after.get('rows', 0))}</b> row(s) and "
        f"<b>{_fmt(after.get('columns', 0))}</b> column(s). "
        f"Missing cells changed from "
        f"<b>{_fmt(missing_before)}</b> to "
        f"<b>{_fmt(missing_after)}</b>, while duplicate rows changed "
        f"from <b>{_fmt(duplicate_before)}</b> to "
        f"<b>{_fmt(duplicate_after)}</b>. "
        "The post-cleaning profile provides a second quality checkpoint "
        "for evaluating the effect of the approved transformations."
    )


def _intelligence_interpretations(
    intelligence,
):

    results = []

    constants = intelligence.get(
        "constant_columns",
        [],
    )

    high_cardinality = intelligence.get(
        "high_cardinality_columns",
        [],
    )

    outliers = intelligence.get(
        "outliers",
        [],
    )

    formulas = intelligence.get(
        "formula_like_cells",
        0,
    )

    if constants:
        results.append(
            f"{len(constants)} constant column(s) contain only one "
            "unique value and may provide limited analytical value."
        )

    if high_cardinality:
        results.append(
            f"{len(high_cardinality)} high-cardinality column(s) "
            "were identified and may represent identifiers or "
            "near-unique attributes."
        )

    if outliers:
        results.append(
            f"{len(outliers)} numeric column(s) contain potential "
            "outliers based on the configured statistical checks."
        )

    if formulas:
        results.append(
            f"{_fmt(formulas)} formula-like cell(s) were detected. "
            "These values should be reviewed when the dataset will "
            "be exported to spreadsheet software."
        )

    if not results:
        results.append(
            "No major structural intelligence warnings were identified "
            "by the configured diagnostics."
        )

    return results


def _provenance_text(
    status,
    confidence,
):

    readable = str(
        status
    ).replace(
        "_",
        " ",
    ).lower()

    if status == "verified":
        explanation = (
            "Strong evidence was detected for government provenance."
        )
    elif status == "likely_government":
        explanation = (
            "Government-related evidence was detected, but the "
            "available evidence does not reach the highest confidence level."
        )
    else:
        explanation = (
            "The system could not establish sufficient provenance evidence. "
            "This classification does not imply that the dataset is invalid."
        )

    return (
        f"The dataset was classified as <b>{_escape(readable)}</b> "
        f"with a provenance confidence of <b>{confidence}%</b>. "
        f"{explanation}"
    )


def _final_assessment(
    before,
    after,
    intelligence,
    changes,
):

    quality = intelligence.get(
        "quality_score",
        "N/A",
    )

    rows_before = before.get(
        "rows",
        0,
    )

    rows_after = after.get(
        "rows",
        0,
    )

    return (
        f"The Sweep completed a structured assessment of the dataset "
        f"and produced a quality score of <b>{_fmt(quality)}/100</b>. "
        f"The workflow transformed the original "
        f"<b>{_fmt(rows_before)}</b>-row dataset into a cleaned output "
        f"containing <b>{_fmt(rows_after)}</b> row(s), while retaining "
        "the original source separately. "
        f"A total of <b>{_fmt(changes.get('audit_events_total', 0))}</b> "
        "audit event(s) were recorded. "
        "The resulting dataset should be considered in the context of "
        "the domain-specific meaning of its fields and the cleaning "
        "decisions approved by the user."
    )


def _final_conclusion(
    before,
    after,
    intelligence,
):

    missing_before = before.get(
        "missing_values",
        0,
    )

    missing_after = after.get(
        "missing_values",
        0,
    )

    if missing_after < missing_before:
        return (
            "The cleaning workflow produced a measurable improvement "
            "in data completeness while maintaining a traceable audit "
            "record. The cleaned output is suitable for further "
            "exploration subject to domain validation."
        )

    if before.get(
        "duplicates",
        0,
    ) > after.get(
        "duplicates",
        0,
    ):
        return (
            "The cleaning workflow successfully reduced duplicate "
            "records and produced a traceable cleaned output. "
            "Further domain-level validation is recommended before "
            "using the dataset for critical decisions."
        )

    return (
        "The Sweep completed the requested profiling and cleaning "
        "workflow and produced a validated output with an auditable "
        "transformation history. Further domain-specific review "
        "should be performed before high-stakes use."
    )


# ====================================================================
# CHARTS
# ====================================================================


def _append_charts(
    story,
    charts,
    small,
    chart_title,
    analysis,
):

    for index, chart in enumerate(charts):

        title = chart.get(
            "title",
            "Data visualization",
        )

        story.append(
            Paragraph(
                _escape(str(title)),
                chart_title,
            )
        )

        svg = chart.get(
            "svg"
        )

        if not svg:
            continue

        try:
            import cairosvg

            png = cairosvg.svg2png(
                bytestring=svg.encode(
                    "utf-8"
                ),
                output_width=1200,
            )

            image = Image(
                BytesIO(png)
            )

            image._restrictSize(
                176 * mm,
                93 * mm,
            )

            story.append(
                image
            )

            interpretation = _chart_interpretation(
                chart,
                analysis,
            )

            if interpretation:

                story.append(
                    Paragraph(
                        f"<b>Interpretation:</b> "
                        f"{_escape(interpretation)}",
                        small,
                    )
                )

            story.append(
                Spacer(
                    1,
                    8,
                )
            )

        except Exception as exc:

            story.append(
                Paragraph(
                    "Chart could not be rendered in the PDF.",
                    small,
                )
            )


def _chart_interpretation(
    chart,
    analysis,
):

    kind = chart.get(
        "kind",
        "",
    )

    relationship = chart.get(
        "relationship",
        "",
    )

    title = str(
        chart.get(
            "title",
            "",
        )
    )

    correlation = chart.get(
        "correlation"
    )

    if kind == "scatter" and correlation is not None:

        r = float(
            correlation
        )

        if r >= 0.7:
            strength = "strong positive"
        elif r >= 0.3:
            strength = "moderate positive"
        elif r <= -0.7:
            strength = "strong negative"
        elif r <= -0.3:
            strength = "moderate negative"
        else:
            strength = "weak or limited"

        return (
            f"The chart indicates a {strength} linear relationship "
            f"between the variables, with Pearson correlation "
            f"r = {r:.3f}. Correlation does not by itself establish causation."
        )

    if kind == "histogram":

        return (
            "The distribution chart shows how observations are spread "
            "across numeric ranges and can be used to identify skewness, "
            "concentration and unusual ranges."
        )

    if kind == "donut":

        return (
            "The share visualization summarizes the relative composition "
            "of the observed categories."
        )

    if kind == "line":

        return (
            "The time-series visualization shows how the selected numeric "
            "measure changes across the detected time points."
        )

    if relationship == "category_numeric":

        return (
            "The comparison summarizes the numeric measure across "
            "categories and can help identify groups with materially "
            "different average values."
        )

    if "missing" in title.lower():

        return (
            "This visualization highlights where missing data is "
            "concentrated, helping prioritize columns for remediation."
        )

    if "completeness" in title.lower():

        return (
            "This visualization compares the proportion of populated "
            "values across columns and highlights fields with weaker coverage."
        )

    return (
        "This visualization provides an additional structural view of "
        "the dataset and complements the numerical quality metrics."
    )


# ====================================================================
# PDF UI HELPERS
# ====================================================================


def _cover_box(rows):

    table = Table(
        [
            [
                Paragraph(
                    f"<b>{_escape(str(label))}</b>",
                    ParagraphStyle(
                        "CoverLabel",
                        fontSize=9,
                        textColor=colors.HexColor("#667085"),
                    ),
                ),
                Paragraph(
                    _escape(str(value)),
                    ParagraphStyle(
                        "CoverValue",
                        fontSize=10,
                        textColor=colors.HexColor("#172b24"),
                    ),
                ),
            ]
            for label, value in rows
        ],
        colWidths=[
            45 * mm,
            110 * mm,
        ],
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, -1),
                    colors.HexColor("#f4f8f5"),
                ),
                (
                    "BOX",
                    (0, 0),
                    (-1, -1),
                    0.8,
                    colors.HexColor("#c9d8d0"),
                ),
                (
                    "INNERGRID",
                    (0, 0),
                    (-1, -1),
                    0.3,
                    colors.HexColor("#dbe5df"),
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE",
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    10,
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    10,
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    8,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    8,
                ),
            ]
        )
    )

    return table


def _kpi_table(values):

    cells = []

    for label, value in values:

        cells.append(
            Paragraph(
                f"<font size='8' color='#667085'>{label}</font><br/>"
                f"<font size='18' color='#173b35'><b>{_escape(str(value))}</b></font>",
                ParagraphStyle(
                    "KPI",
                    leading=22,
                    alignment=TA_LEFT,
                ),
            )
        )

    table = Table(
        [cells],
        colWidths=[
            43 * mm,
            43 * mm,
            43 * mm,
            43 * mm,
        ],
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, -1),
                    colors.HexColor("#f3f7f4"),
                ),
                (
                    "BOX",
                    (0, 0),
                    (-1, -1),
                    0.7,
                    colors.HexColor("#cad9d1"),
                ),
                (
                    "INNERGRID",
                    (0, 0),
                    (-1, -1),
                    0.5,
                    colors.HexColor("#d9e4de"),
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE",
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    9,
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    9,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    9,
                ),
            ]
        )
    )

    return table


def _insight_box(
    title,
    text,
    level,
):

    if level == "positive":
        background = "#edf7f0"
        border = "#b8d9c2"
    elif level == "warning":
        background = "#fff7ed"
        border = "#f0c89c"
    else:
        background = "#f5f7f9"
        border = "#d6dce1"

    content = Paragraph(
        f"<b>{_escape(title)}</b><br/>"
        f"{_escape(text)}",
        ParagraphStyle(
            "InsightBox",
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#344054"),
        ),
    )

    table = Table(
        [[content]],
        colWidths=[
            175 * mm
        ],
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, -1),
                    colors.HexColor(background),
                ),
                (
                    "BOX",
                    (0, 0),
                    (-1, -1),
                    0.7,
                    colors.HexColor(border),
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    10,
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    10,
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    8,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    8,
                ),
            ]
        )
    )

    return table


def _conclusion_box(
    title,
    text,
):

    content = Paragraph(
        f"<font size='12'><b>{_escape(title)}</b></font><br/><br/>"
        f"{_escape(text)}",
        ParagraphStyle(
            "Conclusion",
            fontSize=10,
            leading=15,
            textColor=colors.HexColor("#173b35"),
        ),
    )

    table = Table(
        [[content]],
        colWidths=[
            175 * mm
        ],
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, -1),
                    colors.HexColor("#edf5f1"),
                ),
                (
                    "BOX",
                    (0, 0),
                    (-1, -1),
                    1,
                    colors.HexColor("#8fb7a4"),
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    14,
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    14,
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    12,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    12,
                ),
            ]
        )
    )

    return table


def _data_table(data):

    converted = []

    for row_index, row in enumerate(data):

        converted_row = []

        for value in row:

            converted_row.append(
                Paragraph(
                    _escape(str(value)),
                    ParagraphStyle(
                        "TableCell",
                        fontSize=8,
                        leading=11,
                        textColor=(
                            colors.white
                            if row_index == 0
                            else colors.HexColor("#344054")
                        ),
                    ),
                )
            )

        converted.append(
            converted_row
        )

    table = Table(
        converted,
        repeatRows=1,
        hAlign="LEFT",
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor("#173b35"),
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.4,
                    colors.HexColor("#d5ddd8"),
                ),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [
                        colors.white,
                        colors.HexColor("#f7f9f8"),
                    ],
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "TOP",
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    7,
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    7,
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    6,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    6,
                ),
            ]
        )
    )

    return table


def _append_guidance(
    story,
    guidance,
    body,
):

    if not isinstance(
        guidance,
        dict,
    ):
        return

    for key, value in guidance.items():

        if isinstance(
            value,
            (dict, list),
        ):
            continue

        story.append(
            Paragraph(
                f"<b>{_escape(str(key).replace('_', ' ').title())}:</b> "
                f"{_escape(str(value))}",
                body,
            )
        )


def _draw_page(
    canvas,
    document,
):

    canvas.saveState()

    width, height = A4

    canvas.setStrokeColor(
        colors.HexColor("#d8e1dc")
    )

    canvas.line(
        17 * mm,
        13 * mm,
        width - 17 * mm,
        13 * mm,
    )

    canvas.setFont(
        "Helvetica",
        7.5,
    )

    canvas.setFillColor(
        colors.HexColor("#7a8580")
    )

    canvas.drawString(
        17 * mm,
        8 * mm,
        "THE SWEEP  •  DATA QUALITY REPORT",
    )

    canvas.drawRightString(
        width - 17 * mm,
        8 * mm,
        f"Page {document.page}",
    )

    canvas.restoreState()


def _fmt(value):

    if value is None:
        return "0"

    if isinstance(
        value,
        float,
    ):

        if value.is_integer():
            return f"{int(value):,}"

        return f"{value:,.2f}"

    try:
        return f"{int(value):,}"
    except (
        ValueError,
        TypeError,
    ):
        return str(value)


def _score_percent(value):

    if value in (
        None,
        "N/A",
    ):
        return "N/A"

    try:
        number = float(value)

        if number <= 1:
            number *= 100

        return f"{number:.1f}"

    except (
        ValueError,
        TypeError,
    ):
        return str(value)


def _change(
    before,
    after,
):

    try:
        difference = after - before

        if difference == 0:
            return "—"

        sign = "+" if difference > 0 else ""

        return f"{sign}{difference:,}"

    except (
        TypeError,
        ValueError,
    ):
        return "—"


def _escape(value):

    return (
        str(value)
        .replace(
            "&",
            "&amp;",
        )
        .replace(
            "<",
            "&lt;",
        )
        .replace(
            ">",
            "&gt;",
        )
=======
"""Professional PDF report generator for The Sweep."""

from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


# -------------------------------------------------------------------
# THE SWEEP REPORT
# -------------------------------------------------------------------

def generate_pdf_report(
    output_path: Path,
    *,
    filename: str,
    report: dict,
    analysis: dict | None = None,
) -> Path:

    output_path.parent.mkdir(parents=True, exist_ok=True)

    analysis = analysis or {}

    styles = getSampleStyleSheet()

    title = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=27,
        leading=31,
        textColor=colors.HexColor("#173b35"),
        alignment=TA_LEFT,
        spaceAfter=8,
    )

    cover_subtitle = ParagraphStyle(
        "CoverSubtitle",
        parent=styles["Normal"],
        fontSize=12,
        leading=18,
        textColor=colors.HexColor("#667085"),
        spaceAfter=12,
    )

    section = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=23,
        textColor=colors.HexColor("#173b35"),
        spaceBefore=8,
        spaceAfter=10,
    )

    subsection = ParagraphStyle(
        "Subsection",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#344054"),
        spaceBefore=8,
        spaceAfter=6,
    )

    body = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#344054"),
        spaceAfter=7,
    )

    small = ParagraphStyle(
        "Small",
        parent=styles["BodyText"],
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#667085"),
        spaceAfter=4,
    )

    insight = ParagraphStyle(
        "Insight",
        parent=styles["BodyText"],
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#344054"),
        leftIndent=8,
        rightIndent=8,
        spaceBefore=5,
        spaceAfter=8,
    )

    chart_title = ParagraphStyle(
        "ChartTitle",
        parent=styles["Heading4"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#173b35"),
        spaceBefore=6,
        spaceAfter=5,
    )

    story = []

    before = report.get("before", {})
    after = report.get("after", {})
    changes = report.get("changes", {})
    before_analysis = report.get("analysis", {})
    after_analysis = report.get("after_analysis", {})

    intelligence = analysis.get(
        "data_intelligence",
        before_analysis.get("data_intelligence", {}),
    )

    provenance = analysis.get(
        "provenance",
        before_analysis.get("provenance"),
    )

    # ================================================================
    # COVER
    # ================================================================

    story.append(Spacer(1, 25 * mm))

    story.append(
        Paragraph(
            "THE SWEEP",
            title,
        )
    )

    story.append(
        Paragraph(
            "Data Quality & Cleaning Report",
            cover_subtitle,
        )
    )

    story.append(
        Paragraph(
            "Clear data. Confident decisions.",
            ParagraphStyle(
                "Tagline",
                parent=cover_subtitle,
                fontSize=15,
                textColor=colors.HexColor("#2f6f5b"),
            ),
        )
    )

    story.append(Spacer(1, 12 * mm))

    story.append(
        _cover_box(
            [
                ["Dataset", filename],
                ["Job ID", str(report.get("job_id", "N/A"))],
                ["Rows analysed", str(before.get("rows", 0))],
                ["Columns analysed", str(before.get("columns", 0))],
                [
                    "Quality grade",
                    str(
                        intelligence.get(
                            "quality_grade",
                            "Not available",
                        )
                    ),
                ],
            ]
        )
    )

    story.append(Spacer(1, 15 * mm))

    story.append(
        Paragraph(
            _executive_statement(
                before,
                after,
                changes,
                intelligence,
            ),
            body,
        )
    )

    story.append(
        Spacer(1, 15 * mm)
    )

    story.append(
        Paragraph(
            "Generated automatically from the analysis, cleaning audit trail, "
            "validation results and visual diagnostics produced by The Sweep.",
            small,
        )
    )

    story.append(PageBreak())

    # ================================================================
    # 1. EXECUTIVE FINDINGS
    # ================================================================

    story.append(
        Paragraph(
            "1. Executive Findings",
            section,
        )
    )

    story.append(
        Paragraph(
            "This section summarizes the most important observations from "
            "the dataset before and after cleaning. The findings below are "
            "calculated from the recorded analysis rather than manually entered.",
            body,
        )
    )

    story.append(
        _kpi_table(
            [
                (
                    "QUALITY SCORE",
                    intelligence.get(
                        "quality_score",
                        "N/A",
                    ),
                ),
                (
                    "COMPLETENESS",
                    f"{intelligence.get('completeness_score', 'N/A')}%",
                ),
                (
                    "DUPLICATES",
                    before.get("duplicates", 0),
                ),
                (
                    "MISSING CELLS",
                    before.get("missing_values", 0),
                ),
            ]
        )
    )

    story.append(Spacer(1, 8))

    for finding in _build_findings(
        before,
        after,
        changes,
        intelligence,
        provenance,
    ):
        story.append(
            _insight_box(
                finding["title"],
                finding["text"],
                finding["level"],
            )
        )

    # ================================================================
    # 2. DATASET PROFILE
    # ================================================================

    story.append(
        Paragraph(
            "2. Dataset Profile",
            section,
        )
    )

    story.append(
        Paragraph(
            _dataset_profile_text(
                before,
                intelligence,
            ),
            body,
        )
    )

    profile_data = [
        ["Metric", "Before cleaning", "After cleaning", "Change"],
        [
            "Rows",
            _fmt(before.get("rows")),
            _fmt(after.get("rows")),
            _change(
                before.get("rows", 0),
                after.get("rows", 0),
            ),
        ],
        [
            "Columns",
            _fmt(before.get("columns")),
            _fmt(after.get("columns")),
            _change(
                before.get("columns", 0),
                after.get("columns", 0),
            ),
        ],
        [
            "Missing cells",
            _fmt(before.get("missing_values")),
            _fmt(after.get("missing_values")),
            _change(
                before.get("missing_values", 0),
                after.get("missing_values", 0),
            ),
        ],
        [
            "Duplicate rows",
            _fmt(before.get("duplicates")),
            _fmt(after.get("duplicates")),
            _change(
                before.get("duplicates", 0),
                after.get("duplicates", 0),
            ),
        ],
        [
            "Empty rows",
            _fmt(before.get("empty_rows")),
            _fmt(after.get("empty_rows", 0)),
            _change(
                before.get("empty_rows", 0),
                after.get("empty_rows", 0),
            ),
        ],
        [
            "Empty columns",
            _fmt(before.get("empty_columns")),
            _fmt(after.get("empty_columns", 0)),
            _change(
                before.get("empty_columns", 0),
                after.get("empty_columns", 0),
            ),
        ],
    ]

    story.append(_data_table(profile_data))

    # ================================================================
    # 3. QUALITY ANALYSIS
    # ================================================================

    story.append(
        Paragraph(
            "3. Data Quality Analysis",
            section,
        )
    )

    story.append(
        Paragraph(
            _quality_analysis_text(
                before_analysis,
                after_analysis,
                intelligence,
            ),
            body,
        )
    )

    missing = before_analysis.get(
        "missing_values",
        {},
    )

    if missing:
        story.append(
            Paragraph(
                "Missing-value concentration",
                subsection,
            )
        )

        missing_rows = [
            ["Column", "Missing cells"]
        ]

        for column, count in sorted(
            missing.items(),
            key=lambda item: item[1],
            reverse=True,
        )[:15]:

            missing_rows.append(
                [
                    str(column),
                    str(count),
                ]
            )

        story.append(
            _data_table(missing_rows)
        )

    # ================================================================
    # 4. BEFORE CLEANING VISUAL ANALYSIS
    # ================================================================

    charts_before = before_analysis.get(
        "visualizations",
        [],
    )

    if charts_before:

        story.append(PageBreak())

        story.append(
            Paragraph(
                "4. Visual Analysis — Before Cleaning",
                section,
            )
        )

        story.append(
            Paragraph(
                "The following visualizations show the structure, "
                "distribution and relationships detected in the original dataset.",
                body,
            )
        )

        _append_charts(
            story,
            charts_before,
            small,
            chart_title,
            before_analysis,
        )

    # ================================================================
    # 5. CLEANING IMPACT
    # ================================================================

    story.append(PageBreak())

    story.append(
        Paragraph(
            "5. Cleaning Impact",
            section,
        )
    )

    story.append(
        Paragraph(
            _cleaning_impact_text(
                before,
                after,
                changes,
            ),
            body,
        )
    )

    cleaning_rows = [
        ["Cleaning action", "Result"],
        [
            "Rows removed",
            _fmt(
                changes.get(
                    "rows_removed",
                    0,
                )
            ),
        ],
        [
            "Rows removed for missing values",
            _fmt(
                changes.get(
                    "rows_removed_for_missing_values",
                    0,
                )
            ),
        ],
        [
            "Duplicates removed",
            _fmt(
                changes.get(
                    "duplicates_removed",
                    0,
                )
            ),
        ],
        [
            "Columns removed",
            _fmt(
                changes.get(
                    "columns_removed",
                    0,
                )
            ),
        ],
        [
            "Values trimmed",
            _fmt(
                changes.get(
                    "values_trimmed",
                    0,
                )
            ),
        ],
        [
            "Audit events",
            _fmt(
                changes.get(
                    "audit_events_total",
                    0,
                )
            ),
        ],
    ]

    story.append(
        _data_table(cleaning_rows)
    )

    # ================================================================
    # 6. POST-CLEANING ANALYSIS
    # ================================================================

    charts_after = after_analysis.get(
        "visualizations",
        [],
    )

    if after_analysis:

        story.append(
            Paragraph(
                "6. Post-Cleaning Results",
                section,
            )
        )

        story.append(
            Paragraph(
                _post_cleaning_text(
                    before,
                    after,
                ),
                body,
            )
        )

    if charts_after:

        story.append(
            Paragraph(
                "Post-cleaning visual diagnostics",
                subsection,
            )
        )

        _append_charts(
            story,
            charts_after,
            small,
            chart_title,
            after_analysis,
        )

    # ================================================================
    # 7. DATA INTELLIGENCE
    # ================================================================

    story.append(PageBreak())

    story.append(
        Paragraph(
            "7. Data Intelligence",
            section,
        )
    )

    story.append(
        Paragraph(
            "The Sweep performs additional diagnostics beyond basic "
            "missing-value and duplicate checks. These signals help identify "
            "risks that may affect downstream analysis or machine-learning workflows.",
            body,
        )
    )

    intelligence_rows = [
        ["Diagnostic", "Finding"],
        [
            "Quality grade",
            str(
                intelligence.get(
                    "quality_grade",
                    "N/A",
                )
            ),
        ],
        [
            "Quality score",
            _fmt(
                intelligence.get(
                    "quality_score",
                    "N/A",
                )
            ),
        ],
        [
            "Completeness score",
            f"{_fmt(intelligence.get('completeness_score', 'N/A'))}%",
        ],
        [
            "Validity score",
            _score_percent(
                intelligence.get(
                    "validity_score",
                    "N/A",
                )
            ),
        ],
        [
            "PII signals",
            str(
                len(
                    intelligence.get(
                        "pii_findings",
                        [],
                    )
                )
            ),
        ],
        [
            "Potential outlier columns",
            str(
                len(
                    intelligence.get(
                        "outliers",
                        [],
                    )
                )
            ),
        ],
        [
            "Constant columns",
            str(
                len(
                    intelligence.get(
                        "constant_columns",
                        [],
                    )
                )
            ),
        ],
        [
            "High-cardinality columns",
            str(
                len(
                    intelligence.get(
                        "high_cardinality_columns",
                        [],
                    )
                )
            ),
        ],
        [
            "Formula-like cells",
            _fmt(
                intelligence.get(
                    "formula_like_cells",
                    0,
                )
            ),
        ],
    ]

    story.append(
        _data_table(
            intelligence_rows
        )
    )

    story.append(Spacer(1, 8))

    for text in _intelligence_interpretations(
        intelligence
    ):
        story.append(
            Paragraph(
                f"• {_escape(text)}",
                body,
            )
        )

    # ================================================================
    # 8. PROVENANCE
    # ================================================================

    if provenance:

        story.append(
            Paragraph(
                "8. Data Provenance",
                section,
            )
        )

        status = provenance.get(
            "status",
            "unverified",
        )

        confidence = provenance.get(
            "confidence",
            0,
        )

        story.append(
            Paragraph(
                _provenance_text(
                    status,
                    confidence,
                ),
                body,
            )
        )

        provenance_rows = [
            ["Property", "Result"],
            [
                "Assessment",
                str(status).replace(
                    "_",
                    " ",
                ).title(),
            ],
            [
                "Confidence",
                f"{confidence}%",
            ],
        ]

        if provenance.get(
            "source_url"
        ):
            provenance_rows.append(
                [
                    "Source",
                    _escape(
                        str(
                            provenance[
                                "source_url"
                            ]
                        )
                    ),
                ]
            )

        story.append(
            _data_table(
                provenance_rows
            )
        )

        for reason in provenance.get(
            "reasons",
            [],
        )[:8]:

            story.append(
                Paragraph(
                    f"• {_escape(str(reason))}",
                    body,
                )
            )

    # ================================================================
    # 9. CLEANING PLAN
    # ================================================================

    story.append(
        Paragraph(
            "9. Approved Cleaning Plan",
            section,
        )
    )

    plan = report.get(
        "approved_cleaning_plan",
        {},
    )

    operations = plan.get(
        "operations",
        {},
    )

    if operations:

        operation_rows = [
            ["Operation", "Applied"]
        ]

        for operation, enabled in operations.items():

            operation_rows.append(
                [
                    str(operation)
                    .replace(
                        "_",
                        " ",
                    )
                    .title(),
                    "Yes" if enabled else "No",
                ]
            )

        story.append(
            _data_table(
                operation_rows
            )
        )

    missing_plan = plan.get(
        "missing_values",
        {},
    )

    if missing_plan:

        story.append(
            Paragraph(
                "Missing-value treatment",
                subsection,
            )
        )

        missing_plan_rows = [
            ["Column", "Strategy"]
        ]

        for column, strategy in missing_plan.items():

            missing_plan_rows.append(
                [
                    str(column),
                    str(strategy),
                ]
            )

        story.append(
            _data_table(
                missing_plan_rows
            )
        )

    # ================================================================
    # 10. VALIDATION
    # ================================================================

    story.append(
        Paragraph(
            "10. Validation & Audit",
            section,
        )
    )

    validation = report.get(
        "validation",
        {},
    )

    validation_rows = [
        ["Validation check", "Result"]
    ]

    for key, value in validation.items():

        validation_rows.append(
            [
                str(key)
                .replace(
                    "_",
                    " ",
                )
                .title(),
                "PASS" if value is True else str(value),
            ]
        )

    story.append(
        _data_table(
            validation_rows
        )
    )

    story.append(Spacer(1, 8))

    audit_count = changes.get(
        "audit_events_total",
        len(
            changes.get(
                "audit_trail",
                [],
            )
        ),
    )

    story.append(
        Paragraph(
            f"The cleaning operation produced {audit_count} recorded "
            "audit event(s). The original uploaded dataset remains "
            "separate from the cleaned output, allowing the transformation "
            "process to be reviewed without overwriting the source.",
            body,
        )
    )

    # ================================================================
    # 11. ALGORITHM GUIDANCE
    # ================================================================

    guidance = report.get(
        "algorithm_guidance"
    )

    if guidance:

        story.append(
            Paragraph(
                "11. Analytical & Algorithm Guidance",
                section,
            )
        )

        story.append(
            Paragraph(
                "These recommendations are guidance for downstream "
                "analysis or machine-learning workflows. They are not "
                "claims that a particular model will perform best.",
                body,
            )
        )

        _append_guidance(
            story,
            guidance,
            body,
        )

    # ================================================================
    # FINAL CONCLUSION
    # ================================================================

    story.append(PageBreak())

    story.append(
        Paragraph(
            "Final Assessment",
            section,
        )
    )

    story.append(
        Paragraph(
            _final_assessment(
                before,
                after,
                intelligence,
                changes,
            ),
            body,
        )
    )

    story.append(
        Spacer(1, 15)
    )

    story.append(
        _conclusion_box(
            "The Sweep assessment",
            _final_conclusion(
                before,
                after,
                intelligence,
            ),
        )
    )

    # ================================================================
    # BUILD
    # ================================================================

    document = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=17 * mm,
        leftMargin=17 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="The Sweep — Data Quality & Cleaning Report",
        author="The Sweep",
    )

    document.build(
        story,
        onFirstPage=_draw_page,
        onLaterPages=_draw_page,
    )

    return output_path


# ====================================================================
# DATA-DRIVEN TEXT
# ====================================================================


def _executive_statement(
    before,
    after,
    changes,
    intelligence,
):
    score = intelligence.get(
        "quality_score"
    )

    grade = intelligence.get(
        "quality_grade",
        "Not classified",
    )

    missing_before = before.get(
        "missing_values",
        0,
    )

    missing_after = after.get(
        "missing_values",
        0,
    )

    if missing_before > missing_after:
        missing_sentence = (
            f"Missing cells decreased from {missing_before:,} "
            f"to {missing_after:,}."
        )
    elif missing_before == missing_after:
        missing_sentence = (
            f"The dataset contains {missing_before:,} missing cell(s), "
            "with no recorded reduction in the cleaning run."
        )
    else:
        missing_sentence = (
            "The recorded cleaning process did not reduce the total "
            "missing-cell count."
        )

    return (
        f"<b>Overall assessment:</b> The dataset received a quality "
        f"score of <b>{_fmt(score)}/100</b> and was classified as "
        f"<b>{_escape(str(grade))}</b>. "
        f"{missing_sentence} "
        f"The cleaning process recorded "
        f"<b>{_fmt(changes.get('audit_events_total', 0))}</b> audit event(s), "
        "providing a traceable record of the transformations applied."
    )


def _build_findings(
    before,
    after,
    changes,
    intelligence,
    provenance,
):

    findings = []

    missing_before = before.get(
        "missing_values",
        0,
    )

    missing_after = after.get(
        "missing_values",
        0,
    )

    if missing_before:
        if missing_after < missing_before:
            findings.append(
                {
                    "title": "Missingness improved",
                    "text": (
                        f"Missing cells decreased from "
                        f"{missing_before:,} to "
                        f"{missing_after:,}, indicating that the "
                        "approved cleaning strategy addressed part "
                        "of the dataset's missingness."
                    ),
                    "level": "positive",
                }
            )
        else:
            findings.append(
                {
                    "title": "Missing data requires attention",
                    "text": (
                        f"The original dataset contains "
                        f"{missing_before:,} missing cell(s). "
                        "Review the column-level missingness analysis "
                        "before using affected fields for modelling."
                    ),
                    "level": "warning",
                }
            )

    duplicates = before.get(
        "duplicates",
        0,
    )

    if duplicates:
        findings.append(
            {
                "title": "Duplicate records detected",
                "text": (
                    f"{duplicates:,} duplicate row(s) were detected "
                    "before cleaning. "
                    f"{changes.get('duplicates_removed', 0):,} "
                    "duplicate row(s) were removed during the approved "
                    "cleaning process."
                ),
                "level": "warning",
            }
        )
    else:
        findings.append(
            {
                "title": "No duplicate rows detected",
                "text": (
                    "The profiling stage did not identify duplicate "
                    "rows in the original dataset."
                ),
                "level": "positive",
            }
        )

    pii = intelligence.get(
        "pii_findings",
        [],
    )

    if pii:
        findings.append(
            {
                "title": "Potential PII signals",
                "text": (
                    f"The intelligence layer identified "
                    f"{len(pii)} potential PII signal(s). "
                    "These findings are indicators based on column "
                    "semantics and should be reviewed before sharing "
                    "the dataset externally."
                ),
                "level": "warning",
            }
        )
    else:
        findings.append(
            {
                "title": "No obvious PII signals",
                "text": (
                    "No obvious personally identifiable information "
                    "signals were detected by the configured semantic checks."
                ),
                "level": "positive",
            }
        )

    outliers = intelligence.get(
        "outliers",
        [],
    )

    if outliers:
        findings.append(
            {
                "title": "Potential outliers detected",
                "text": (
                    f"{len(outliers)} numeric column(s) contain "
                    "potential outlier observations. "
                    "These should be investigated rather than "
                    "automatically removed without domain context."
                ),
                "level": "warning",
            }
        )

    if provenance:

        status = provenance.get(
            "status",
            "unverified",
        )

        if status == "verified":
            findings.append(
                {
                    "title": "Government provenance verified",
                    "text": (
                        "The provenance assessment found strong evidence "
                        "supporting a government source classification."
                    ),
                    "level": "positive",
                }
            )
        elif status == "likely_government":
            findings.append(
                {
                    "title": "Government provenance appears likely",
                    "text": (
                        "The provenance assessment found government-related "
                        "signals, but the evidence is not strong enough "
                        "for the highest-confidence classification."
                    ),
                    "level": "neutral",
                }
            )
        else:
            findings.append(
                {
                    "title": "Source provenance could not be verified",
                    "text": (
                        "No sufficient evidence was found to verify "
                        "government provenance. This does not mean the "
                        "dataset is invalid; it means its origin could "
                        "not be established from the available evidence."
                    ),
                    "level": "warning",
                }
            )

    return findings


def _dataset_profile_text(
    before,
    intelligence,
):

    rows = before.get(
        "rows",
        0,
    )

    columns = before.get(
        "columns",
        0,
    )

    score = intelligence.get(
        "quality_score",
        "N/A",
    )

    return (
        f"The dataset contains <b>{_fmt(rows)}</b> row(s) across "
        f"<b>{_fmt(columns)}</b> column(s). "
        f"The initial quality assessment produced a score of "
        f"<b>{_fmt(score)}/100</b>. "
        "The profile combines structural checks, missingness, "
        "duplicates and additional data-intelligence diagnostics "
        "to establish a baseline before transformation."
    )


def _quality_analysis_text(
    before,
    after,
    intelligence,
):

    completeness = intelligence.get(
        "completeness_score",
        "N/A",
    )

    validity = intelligence.get(
        "validity_score",
        "N/A",
    )

    missing = before.get(
        "missing_values",
        0,
    )

    duplicates = before.get(
        "duplicates",
        0,
    )

    return (
        f"The initial completeness score was <b>{_fmt(completeness)}%</b> "
        f"and the recorded validity score was <b>{_score_percent(validity)}%</b>. "
        f"The profiler identified <b>{_fmt(missing)}</b> missing cell(s) "
        f"and <b>{_fmt(duplicates)}</b> duplicate row(s). "
        "These measurements form the baseline against which the "
        "cleaned output is evaluated."
    )


def _cleaning_impact_text(
    before,
    after,
    changes,
):

    rows_removed = changes.get(
        "rows_removed",
        0,
    )

    duplicates_removed = changes.get(
        "duplicates_removed",
        0,
    )

    columns_removed = changes.get(
        "columns_removed",
        0,
    )

    trimmed = changes.get(
        "values_trimmed",
        0,
    )

    return (
        f"The approved cleaning workflow removed "
        f"<b>{_fmt(rows_removed)}</b> row(s), "
        f"<b>{_fmt(duplicates_removed)}</b> duplicate row(s), "
        f"and <b>{_fmt(columns_removed)}</b> column(s), "
        f"while trimming <b>{_fmt(trimmed)}</b> value(s). "
        "The original source remains preserved separately from "
        "the cleaned output, supporting reproducibility and auditability."
    )


def _post_cleaning_text(
    before,
    after,
):

    missing_before = before.get(
        "missing_values",
        0,
    )

    missing_after = after.get(
        "missing_values",
        0,
    )

    duplicate_before = before.get(
        "duplicates",
        0,
    )

    duplicate_after = after.get(
        "duplicates",
        0,
    )

    return (
        f"After cleaning, the dataset contains "
        f"<b>{_fmt(after.get('rows', 0))}</b> row(s) and "
        f"<b>{_fmt(after.get('columns', 0))}</b> column(s). "
        f"Missing cells changed from "
        f"<b>{_fmt(missing_before)}</b> to "
        f"<b>{_fmt(missing_after)}</b>, while duplicate rows changed "
        f"from <b>{_fmt(duplicate_before)}</b> to "
        f"<b>{_fmt(duplicate_after)}</b>. "
        "The post-cleaning profile provides a second quality checkpoint "
        "for evaluating the effect of the approved transformations."
    )


def _intelligence_interpretations(
    intelligence,
):

    results = []

    constants = intelligence.get(
        "constant_columns",
        [],
    )

    high_cardinality = intelligence.get(
        "high_cardinality_columns",
        [],
    )

    outliers = intelligence.get(
        "outliers",
        [],
    )

    formulas = intelligence.get(
        "formula_like_cells",
        0,
    )

    if constants:
        results.append(
            f"{len(constants)} constant column(s) contain only one "
            "unique value and may provide limited analytical value."
        )

    if high_cardinality:
        results.append(
            f"{len(high_cardinality)} high-cardinality column(s) "
            "were identified and may represent identifiers or "
            "near-unique attributes."
        )

    if outliers:
        results.append(
            f"{len(outliers)} numeric column(s) contain potential "
            "outliers based on the configured statistical checks."
        )

    if formulas:
        results.append(
            f"{_fmt(formulas)} formula-like cell(s) were detected. "
            "These values should be reviewed when the dataset will "
            "be exported to spreadsheet software."
        )

    if not results:
        results.append(
            "No major structural intelligence warnings were identified "
            "by the configured diagnostics."
        )

    return results


def _provenance_text(
    status,
    confidence,
):

    readable = str(
        status
    ).replace(
        "_",
        " ",
    ).lower()

    if status == "verified":
        explanation = (
            "Strong evidence was detected for government provenance."
        )
    elif status == "likely_government":
        explanation = (
            "Government-related evidence was detected, but the "
            "available evidence does not reach the highest confidence level."
        )
    else:
        explanation = (
            "The system could not establish sufficient provenance evidence. "
            "This classification does not imply that the dataset is invalid."
        )

    return (
        f"The dataset was classified as <b>{_escape(readable)}</b> "
        f"with a provenance confidence of <b>{confidence}%</b>. "
        f"{explanation}"
    )


def _final_assessment(
    before,
    after,
    intelligence,
    changes,
):

    quality = intelligence.get(
        "quality_score",
        "N/A",
    )

    rows_before = before.get(
        "rows",
        0,
    )

    rows_after = after.get(
        "rows",
        0,
    )

    return (
        f"The Sweep completed a structured assessment of the dataset "
        f"and produced a quality score of <b>{_fmt(quality)}/100</b>. "
        f"The workflow transformed the original "
        f"<b>{_fmt(rows_before)}</b>-row dataset into a cleaned output "
        f"containing <b>{_fmt(rows_after)}</b> row(s), while retaining "
        "the original source separately. "
        f"A total of <b>{_fmt(changes.get('audit_events_total', 0))}</b> "
        "audit event(s) were recorded. "
        "The resulting dataset should be considered in the context of "
        "the domain-specific meaning of its fields and the cleaning "
        "decisions approved by the user."
    )


def _final_conclusion(
    before,
    after,
    intelligence,
):

    missing_before = before.get(
        "missing_values",
        0,
    )

    missing_after = after.get(
        "missing_values",
        0,
    )

    if missing_after < missing_before:
        return (
            "The cleaning workflow produced a measurable improvement "
            "in data completeness while maintaining a traceable audit "
            "record. The cleaned output is suitable for further "
            "exploration subject to domain validation."
        )

    if before.get(
        "duplicates",
        0,
    ) > after.get(
        "duplicates",
        0,
    ):
        return (
            "The cleaning workflow successfully reduced duplicate "
            "records and produced a traceable cleaned output. "
            "Further domain-level validation is recommended before "
            "using the dataset for critical decisions."
        )

    return (
        "The Sweep completed the requested profiling and cleaning "
        "workflow and produced a validated output with an auditable "
        "transformation history. Further domain-specific review "
        "should be performed before high-stakes use."
    )


# ====================================================================
# CHARTS
# ====================================================================


def _append_charts(
    story,
    charts,
    small,
    chart_title,
    analysis,
):

    for index, chart in enumerate(charts):

        title = chart.get(
            "title",
            "Data visualization",
        )

        story.append(
            Paragraph(
                _escape(str(title)),
                chart_title,
            )
        )

        svg = chart.get(
            "svg"
        )

        if not svg:
            continue

        try:
            import cairosvg

            png = cairosvg.svg2png(
                bytestring=svg.encode(
                    "utf-8"
                ),
                output_width=1200,
            )

            image = Image(
                BytesIO(png)
            )

            image._restrictSize(
                176 * mm,
                93 * mm,
            )

            story.append(
                image
            )

            interpretation = _chart_interpretation(
                chart,
                analysis,
            )

            if interpretation:

                story.append(
                    Paragraph(
                        f"<b>Interpretation:</b> "
                        f"{_escape(interpretation)}",
                        small,
                    )
                )

            story.append(
                Spacer(
                    1,
                    8,
                )
            )

        except Exception as exc:

            story.append(
                Paragraph(
                    "Chart could not be rendered in the PDF.",
                    small,
                )
            )


def _chart_interpretation(
    chart,
    analysis,
):

    kind = chart.get(
        "kind",
        "",
    )

    relationship = chart.get(
        "relationship",
        "",
    )

    title = str(
        chart.get(
            "title",
            "",
        )
    )

    correlation = chart.get(
        "correlation"
    )

    if kind == "scatter" and correlation is not None:

        r = float(
            correlation
        )

        if r >= 0.7:
            strength = "strong positive"
        elif r >= 0.3:
            strength = "moderate positive"
        elif r <= -0.7:
            strength = "strong negative"
        elif r <= -0.3:
            strength = "moderate negative"
        else:
            strength = "weak or limited"

        return (
            f"The chart indicates a {strength} linear relationship "
            f"between the variables, with Pearson correlation "
            f"r = {r:.3f}. Correlation does not by itself establish causation."
        )

    if kind == "histogram":

        return (
            "The distribution chart shows how observations are spread "
            "across numeric ranges and can be used to identify skewness, "
            "concentration and unusual ranges."
        )

    if kind == "donut":

        return (
            "The share visualization summarizes the relative composition "
            "of the observed categories."
        )

    if kind == "line":

        return (
            "The time-series visualization shows how the selected numeric "
            "measure changes across the detected time points."
        )

    if relationship == "category_numeric":

        return (
            "The comparison summarizes the numeric measure across "
            "categories and can help identify groups with materially "
            "different average values."
        )

    if "missing" in title.lower():

        return (
            "This visualization highlights where missing data is "
            "concentrated, helping prioritize columns for remediation."
        )

    if "completeness" in title.lower():

        return (
            "This visualization compares the proportion of populated "
            "values across columns and highlights fields with weaker coverage."
        )

    return (
        "This visualization provides an additional structural view of "
        "the dataset and complements the numerical quality metrics."
    )


# ====================================================================
# PDF UI HELPERS
# ====================================================================


def _cover_box(rows):

    table = Table(
        [
            [
                Paragraph(
                    f"<b>{_escape(str(label))}</b>",
                    ParagraphStyle(
                        "CoverLabel",
                        fontSize=9,
                        textColor=colors.HexColor("#667085"),
                    ),
                ),
                Paragraph(
                    _escape(str(value)),
                    ParagraphStyle(
                        "CoverValue",
                        fontSize=10,
                        textColor=colors.HexColor("#172b24"),
                    ),
                ),
            ]
            for label, value in rows
        ],
        colWidths=[
            45 * mm,
            110 * mm,
        ],
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, -1),
                    colors.HexColor("#f4f8f5"),
                ),
                (
                    "BOX",
                    (0, 0),
                    (-1, -1),
                    0.8,
                    colors.HexColor("#c9d8d0"),
                ),
                (
                    "INNERGRID",
                    (0, 0),
                    (-1, -1),
                    0.3,
                    colors.HexColor("#dbe5df"),
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE",
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    10,
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    10,
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    8,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    8,
                ),
            ]
        )
    )

    return table


def _kpi_table(values):

    cells = []

    for label, value in values:

        cells.append(
            Paragraph(
                f"<font size='8' color='#667085'>{label}</font><br/>"
                f"<font size='18' color='#173b35'><b>{_escape(str(value))}</b></font>",
                ParagraphStyle(
                    "KPI",
                    leading=22,
                    alignment=TA_LEFT,
                ),
            )
        )

    table = Table(
        [cells],
        colWidths=[
            43 * mm,
            43 * mm,
            43 * mm,
            43 * mm,
        ],
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, -1),
                    colors.HexColor("#f3f7f4"),
                ),
                (
                    "BOX",
                    (0, 0),
                    (-1, -1),
                    0.7,
                    colors.HexColor("#cad9d1"),
                ),
                (
                    "INNERGRID",
                    (0, 0),
                    (-1, -1),
                    0.5,
                    colors.HexColor("#d9e4de"),
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE",
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    9,
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    9,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    9,
                ),
            ]
        )
    )

    return table


def _insight_box(
    title,
    text,
    level,
):

    if level == "positive":
        background = "#edf7f0"
        border = "#b8d9c2"
    elif level == "warning":
        background = "#fff7ed"
        border = "#f0c89c"
    else:
        background = "#f5f7f9"
        border = "#d6dce1"

    content = Paragraph(
        f"<b>{_escape(title)}</b><br/>"
        f"{_escape(text)}",
        ParagraphStyle(
            "InsightBox",
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#344054"),
        ),
    )

    table = Table(
        [[content]],
        colWidths=[
            175 * mm
        ],
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, -1),
                    colors.HexColor(background),
                ),
                (
                    "BOX",
                    (0, 0),
                    (-1, -1),
                    0.7,
                    colors.HexColor(border),
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    10,
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    10,
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    8,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    8,
                ),
            ]
        )
    )

    return table


def _conclusion_box(
    title,
    text,
):

    content = Paragraph(
        f"<font size='12'><b>{_escape(title)}</b></font><br/><br/>"
        f"{_escape(text)}",
        ParagraphStyle(
            "Conclusion",
            fontSize=10,
            leading=15,
            textColor=colors.HexColor("#173b35"),
        ),
    )

    table = Table(
        [[content]],
        colWidths=[
            175 * mm
        ],
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, -1),
                    colors.HexColor("#edf5f1"),
                ),
                (
                    "BOX",
                    (0, 0),
                    (-1, -1),
                    1,
                    colors.HexColor("#8fb7a4"),
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    14,
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    14,
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    12,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    12,
                ),
            ]
        )
    )

    return table


def _data_table(data):

    converted = []

    for row_index, row in enumerate(data):

        converted_row = []

        for value in row:

            converted_row.append(
                Paragraph(
                    _escape(str(value)),
                    ParagraphStyle(
                        "TableCell",
                        fontSize=8,
                        leading=11,
                        textColor=(
                            colors.white
                            if row_index == 0
                            else colors.HexColor("#344054")
                        ),
                    ),
                )
            )

        converted.append(
            converted_row
        )

    table = Table(
        converted,
        repeatRows=1,
        hAlign="LEFT",
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor("#173b35"),
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.4,
                    colors.HexColor("#d5ddd8"),
                ),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [
                        colors.white,
                        colors.HexColor("#f7f9f8"),
                    ],
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "TOP",
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    7,
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    7,
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    6,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    6,
                ),
            ]
        )
    )

    return table


def _append_guidance(
    story,
    guidance,
    body,
):

    if not isinstance(
        guidance,
        dict,
    ):
        return

    for key, value in guidance.items():

        if isinstance(
            value,
            (dict, list),
        ):
            continue

        story.append(
            Paragraph(
                f"<b>{_escape(str(key).replace('_', ' ').title())}:</b> "
                f"{_escape(str(value))}",
                body,
            )
        )


def _draw_page(
    canvas,
    document,
):

    canvas.saveState()

    width, height = A4

    canvas.setStrokeColor(
        colors.HexColor("#d8e1dc")
    )

    canvas.line(
        17 * mm,
        13 * mm,
        width - 17 * mm,
        13 * mm,
    )

    canvas.setFont(
        "Helvetica",
        7.5,
    )

    canvas.setFillColor(
        colors.HexColor("#7a8580")
    )

    canvas.drawString(
        17 * mm,
        8 * mm,
        "THE SWEEP  •  DATA QUALITY REPORT",
    )

    canvas.drawRightString(
        width - 17 * mm,
        8 * mm,
        f"Page {document.page}",
    )

    canvas.restoreState()


def _fmt(value):

    if value is None:
        return "0"

    if isinstance(
        value,
        float,
    ):

        if value.is_integer():
            return f"{int(value):,}"

        return f"{value:,.2f}"

    try:
        return f"{int(value):,}"
    except (
        ValueError,
        TypeError,
    ):
        return str(value)


def _score_percent(value):

    if value in (
        None,
        "N/A",
    ):
        return "N/A"

    try:
        number = float(value)

        if number <= 1:
            number *= 100

        return f"{number:.1f}"

    except (
        ValueError,
        TypeError,
    ):
        return str(value)


def _change(
    before,
    after,
):

    try:
        difference = after - before

        if difference == 0:
            return "—"

        sign = "+" if difference > 0 else ""

        return f"{sign}{difference:,}"

    except (
        TypeError,
        ValueError,
    ):
        return "—"


def _escape(value):

    return (
        str(value)
        .replace(
            "&",
            "&amp;",
        )
        .replace(
            "<",
            "&lt;",
        )
        .replace(
            ">",
            "&gt;",
        )
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
    )