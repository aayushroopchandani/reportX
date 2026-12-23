from pathlib import Path

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

PDF = "sample_reports/FY2025-26_Annual_Report.pdf"

# OCR reads text from images. Our PDF already has real text, so turn it off.
options = PdfPipelineOptions(do_ocr=False)
converter = DocumentConverter(
    format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
)

result = converter.convert(PDF, page_range=(302, 302))

# Save as a .md file so we can open it in a Markdown preview
OUT = Path("output/step2_docling.md")
OUT.parent.mkdir(exist_ok=True)
OUT.write_text(result.document.export_to_markdown(), encoding="utf-8")
print(f"Saved to {OUT}")
