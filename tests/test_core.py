import csv
import hashlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from documind.chunking import build_chunks
from documind.database import Database,DuplicateDocument,DocumentNotFound
from documind.parsers import DocumentError,extract_document,validate_upload
from documind.retrieval import bm25_search,extract_fields,summarize
from documind.service import DocuMindService

class ParserTests(unittest.TestCase):
    def test_text_file_and_filename_sanitization(self):
        result=extract_document("../../business-plan.txt",b"Revenue is USD 185,000. Contact finance@example.test.")
        self.assertEqual(result["filename"],"business-plan.txt")
        self.assertEqual(result["extension"],"txt")
        self.assertIn("Revenue",result["segments"][0]["text"])
    def test_csv_rows_keep_locations(self):
        data=b"Name,Amount\nNorthstar,185000\nOrchid,42000\n"
        result=extract_document("budget.csv",data)
        self.assertEqual(len(result["segments"]),3)
        self.assertEqual(result["segments"][1]["locator"],"CSV row 2")
        self.assertIn("Northstar",result["segments"][1]["text"])
    def test_reject_unsupported_and_empty(self):
        with self.assertRaises(DocumentError):validate_upload("malware.exe",b"x")
        with self.assertRaises(DocumentError):validate_upload("empty.txt",b"")
    def test_reject_fake_pdf_and_office_zip(self):
        with self.assertRaises(DocumentError):extract_document("fake.pdf",b"not a pdf")
        with self.assertRaises(DocumentError):extract_document("fake.docx",b"not a zip")
    def test_office_container_requires_expected_parts(self):
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w") as z:z.writestr("random.txt","hello")
        with self.assertRaises(DocumentError):validate_upload("fake.docx",stream.getvalue())
    def test_csv_text_is_searchable(self):
        result=extract_document("data.csv",b"key,value\nlaunch_date,2027-02-08\n")
        self.assertIn("2027-02-08",result["segments"][1]["text"])
    def test_docx_paragraphs_and_tables(self):
        from docx import Document
        doc=Document();doc.add_paragraph("Supplier contract renewal is due in March 2027.")
        table=doc.add_table(rows=1,cols=2);table.cell(0,0).text="Owner";table.cell(0,1).text="Maya Chen"
        stream=io.BytesIO();doc.save(stream)
        result=extract_document("contract.docx",stream.getvalue())
        combined=" ".join(x["text"] for x in result["segments"])
        self.assertIn("Maya Chen",combined);self.assertTrue(any("Table" in x["locator"] for x in result["segments"]))
    def test_xlsx_sheet_rows(self):
        from openpyxl import Workbook
        book=Workbook();sheet=book.active;sheet.title="Budget"
        sheet.append(["Category","Amount"]);sheet.append(["Launch","185000"])
        stream=io.BytesIO();book.save(stream)
        result=extract_document("budget.xlsx",stream.getvalue())
        self.assertIn("185000",result["segments"][1]["text"])
        self.assertEqual(result["segments"][1]["locator"],"Sheet Budget, row 2")
    def test_pptx_slide_text(self):
        from pptx import Presentation
        from pptx.util import Inches
        deck=Presentation();slide=deck.slides.add_slide(deck.slide_layouts[5])
        slide.shapes.title.text="Expansion plan"
        slide.shapes.add_textbox(Inches(1),Inches(2),Inches(5),Inches(1)).text="Pilot begins in February 2027."
        stream=io.BytesIO();deck.save(stream)
        result=extract_document("plan.pptx",stream.getvalue())
        self.assertEqual(result["page_count"],1)
        self.assertIn("February 2027",result["segments"][0]["text"])

class ChunkAndRetrievalTests(unittest.TestCase):
    def test_chunking_splits_large_segment_and_keeps_locator(self):
        text=("Important warehouse reconciliation detail. "*60)
        chunks=build_chunks([{"locator":"Page 4","text":text}],size=300,overlap=40)
        self.assertGreater(len(chunks),2)
        self.assertTrue(all(x["locator"]=="Page 4" for x in chunks))
        self.assertTrue(all(x["content"] for x in chunks))
    def test_invalid_chunk_configuration(self):
        with self.assertRaises(ValueError):build_chunks([],size=200,overlap=200)
    def test_bm25_ranks_relevant_evidence(self):
        rows=[
            {"content":"The supplier dispatch date is 18 December 2026.","filename":"ops.txt","locator":"Page 1","document_id":"a","ordinal":0,"token_count":8},
            {"content":"The website design uses a purple and blue palette.","filename":"design.txt","locator":"Page 2","document_id":"b","ordinal":0,"token_count":9}
        ]
        results=bm25_search("supplier dispatch date",rows,5)
        self.assertEqual(results[0]["filename"],"ops.txt")
        self.assertGreater(results[0]["score"],0)
    def test_summary_and_field_extraction(self):
        text=("The pilot launch date is 8 February 2027. "
              "The approved budget is USD 185,000. "
              "Contact finance@example.test for the purchase order PO-48291.")
        self.assertIn("8 February 2027",summarize(text,3))
        fields=extract_fields(text)
        self.assertIn("finance@example.test",fields["emails"])
        self.assertIn("USD 185,000",fields["monetary_amounts"])
        self.assertTrue(any("PO-48291" in x for x in fields["references"]))

class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=Database(Path(self.tmp.name)/"documind.sqlite3")
        self.service=DocuMindService(self.db)
        self.one=b"""Northstar Studio expansion brief.
        The proposed launch budget is USD 185,000.
        The pilot storefront should be ready by 8 February 2027.
        Finance Lead Aisha Rahman owns the tax review.
        Contact finance@example.test for questions.
        Supplier dispatch commitments are due by 18 December 2026.
        """
        self.two=b"""Leadership meeting notes.
        The leadership team confirmed a pilot review on 17 March 2027.
        A go-no-go decision is planned for 31 March 2027.
        Finance must approve expenses above the agreed budget.
        The supplier dispatch date remains an open dependency.
        """
    def tearDown(self):self.tmp.cleanup()
    def upload_two(self):
        a=self.service.upload("brief.txt",self.one)
        b=self.service.upload("meeting.txt",self.two)
        return a,b
    def test_upload_indexes_and_persists(self):
        doc=self.service.upload("brief.txt",self.one)
        self.assertGreater(doc["chunk_count"],0)
        self.assertEqual(self.db.count_documents(),1)
        self.assertIn("Northstar",doc["content_text"])
    def test_exact_duplicate_is_rejected(self):
        self.service.upload("brief.txt",self.one)
        with self.assertRaises(DuplicateDocument):self.service.upload("renamed.txt",self.one)
    def test_search_returns_document_and_source_locator(self):
        doc=self.service.upload("brief.txt",self.one)
        hits=self.service.search("launch budget",top_k=4)
        self.assertTrue(hits)
        self.assertEqual(hits[0]["document_id"],doc["id"])
        self.assertTrue(hits[0]["locator"])
    def test_ask_without_llm_is_transparent_and_cited(self):
        self.service.upload("brief.txt",self.one)
        with patch("documind.service.generate_answer",return_value=None):
            answer=self.service.ask("What is the launch budget?")
        self.assertEqual(answer["mode"],"retrieval-only")
        self.assertIn("USD 185,000",answer["answer"])
        self.assertTrue(answer["sources"])
        self.assertEqual(answer["sources"][0]["citation"],1)
    def test_summary_and_extraction(self):
        doc=self.service.upload("brief.txt",self.one)
        summary=self.service.summarize_document(doc["id"])
        fields=self.service.extract_document_fields(doc["id"])
        self.assertTrue(summary["summary"])
        self.assertIn("finance@example.test",fields["fields"]["emails"])
    def test_compare_documents(self):
        a,b=self.upload_two()
        result=self.service.compare_documents([a["id"],b["id"]])
        self.assertEqual(len(result["documents"]),2)
        self.assertIn("supplier",{x["term"] for x in result["shared_keywords"]})
        self.assertGreaterEqual(result["keyword_overlap_ratio"],0)
    def test_compare_requires_two_to_six(self):
        a=self.service.upload("brief.txt",self.one)
        with self.assertRaises(ValueError):self.service.compare_documents([a["id"]])
    def test_delete_cascades_chunks(self):
        doc=self.service.upload("brief.txt",self.one)
        self.assertTrue(self.db.delete_document(doc["id"]))
        self.assertEqual(self.db.get_chunks(),[])
        with self.assertRaises(DocumentNotFound):self.db.get_document(doc["id"])
    def test_empty_query_is_rejected(self):
        with self.assertRaises(ValueError):self.service.search(" ")
    def test_extract_limit_and_file_hash(self):
        doc=self.service.upload("brief.txt",self.one)
        self.assertEqual(doc["sha256"],hashlib.sha256(self.one).hexdigest())

if __name__=="__main__":unittest.main(verbosity=2)
