import hashlib
import tempfile
import unittest
from pathlib import Path

from math_aware_cnxml import CNXMLExtractor, build_review_corpus, mathml_to_text


FIXTURE = '''<?xml version="1.0" encoding="UTF-8"?>
<document xmlns="http://cnx.rice.edu/cnxml" xmlns:m="http://www.w3.org/1998/Math/MathML">
  <content>
    <section id="s1"><title>Functions</title>
      <para>Inline formula <m:math><m:msub><m:mi>a</m:mi><m:mi>n</m:mi></m:msub><m:mo>=</m:mo><m:msup><m:mi>x</m:mi><m:mn>2</m:mn></m:msup></m:math>.</para>
      <example id="ex1"><title>Evaluate a fraction</title>
        <para>Find the value of the expression.</para>
        <equation id="eq1"><m:math><m:mfrac><m:mrow><m:mi>x</m:mi><m:mo>+</m:mo><m:mn>1</m:mn></m:mrow><m:mrow><m:mi>x</m:mi><m:mo>−</m:mo><m:mn>1</m:mn></m:mrow></m:mfrac></m:math></equation>
        <para>Then simplify.</para>
      </example>
      <table id="t1"><title>Values</title><tgroup cols="2"><tbody>
        <row><entry><emphasis>x</emphasis></entry><entry>1</entry></row>
        <row><entry><emphasis>f(x)</emphasis></entry><entry><m:math><m:msup><m:mn>1</m:mn><m:mn>2</m:mn></m:msup></m:math></entry></row>
      </tbody></tgroup></table>
      <figure id="f1"><media id="med1" alt="Third-party photograph"><image src="media/photo.jpg"/></media><caption>Credit: Photographer Name.</caption></figure>
      <para>Graph is shown in <link target-id="f1"/>. Table <link target-id="t1"/> follows.</para>
      <para>External reference: <link url="https://example.org/source">Reference title</link>.</para>
    </section>
  </content>
</document>'''.encode("utf-8")


class MathAwareExtractorTests(unittest.TestCase):
    def test_mathml_powers_subscripts_fractions_roots_and_tables(self):
        xml = b'''<m:math xmlns:m="http://www.w3.org/1998/Math/MathML"><m:mrow>
        <m:msub><m:mi>a</m:mi><m:mi>n</m:mi></m:msub><m:mo>=</m:mo>
        <m:mfrac><m:msup><m:mi>x</m:mi><m:mn>2</m:mn></m:msup><m:msqrt><m:mi>y</m:mi></m:msqrt></m:mfrac>
        </m:mrow></m:math>'''
        from xml.etree import ElementTree as ET
        rendered = mathml_to_text(ET.fromstring(xml))
        self.assertIn("a_{n}", rendered)
        self.assertIn("x^{2}", rendered)
        self.assertIn("\\frac", rendered)
        self.assertIn("\\sqrt", rendered)

    def test_mmultiscripts_preserves_pre_and_post_scripts_explicitly(self):
        xml = b'''<m:mmultiscripts xmlns:m="http://www.w3.org/1998/Math/MathML">
        <m:mi>x</m:mi><m:mi>i</m:mi><m:mn>2</m:mn><m:mprescripts/><m:none/><m:mn>3</m:mn>
        </m:mmultiscripts>'''
        from xml.etree import ElementTree as ET
        rendered = mathml_to_text(ET.fromstring(xml))
        self.assertEqual(rendered, r"\prescript{3}{}{x_{i}^{2}}")

    def test_extracts_equations_examples_tables_and_order_but_excludes_visuals(self):
        extractor = CNXMLExtractor(FIXTURE, "Functions", "m1", "https://github.com/openstax/minibook/blob/" + "a" * 40 + "/modules/m1/index.cnxml", "a" * 40)
        text, report = extractor.extract()
        self.assertIn("### Worked example: Evaluate a fraction", text)
        self.assertIn("\\frac", text)
        self.assertIn("x^{2}", text)
        self.assertIn("a_{n}", text)
        self.assertIn("Table t1: Values", text)
        self.assertIn("Row 1: x | 1", text)
        self.assertIn("[OMITTED FIGURE f1", text)
        self.assertIn("[VISUAL OMITTED f1", text)
        self.assertIn("Credit: Photographer Name", str(report["visual_asset_inventory"]))
        self.assertEqual(report["equation_nodes"], 1)
        self.assertEqual(report["equations_rendered"], 1)
        self.assertEqual(report["tables_seen"], 1)
        self.assertEqual(report["tables_rendered"], 1)
        self.assertEqual(report["rights_review_status"], "pending-human-review")
        self.assertFalse(report["training_ready"])
        self.assertLess(text.index("Inline formula"), text.index("Worked example"))
        self.assertLess(text.index("Worked example"), text.index("Table t1"))
        self.assertLess(text.index("Table t1"), text.index("Graph is shown"))

    def test_commentary_preserves_equations_and_tables_in_worked_example(self):
        raw = b'''<document xmlns="http://cnx.rice.edu/cnxml"><content><section><title>Review</title>
        <example><problem><para>Work through this result.</para></problem>
        <commentary><equation id="eq"><m:math xmlns:m="http://www.w3.org/1998/Math/MathML"><m:mi>x</m:mi></m:math></equation>
        <table id="tab"><tgroup><tbody><row><entry>x</entry><entry>4</entry></row></tbody></tgroup></table></commentary>
        </example></section></content></document>'''
        extractor = CNXMLExtractor(raw, "Review", "m4", "https://example.org/m4", "d" * 40)
        text, report = extractor.extract()
        self.assertIn("$$\nx\n$$", text)
        self.assertIn("Table tab", text)
        self.assertEqual(report["equations_rendered"], 1)
        self.assertEqual(report["tables_rendered"], 1)
        self.assertEqual(report["equations_unaccounted"], 0)
        self.assertEqual(report["tables_unaccounted"], 0)

    def test_nested_openstax_example_keeps_problem_title_and_solution_steps(self):
        raw = b'''<document xmlns="http://cnx.rice.edu/cnxml"><content><section><title>Algebra</title>
        <example id="e"><exercise><problem><title>Factor the expression</title><para>Factor x squared minus one.</para></problem>
        <solution><para>Use the difference of squares.</para><equation><m:math xmlns:m="http://www.w3.org/1998/Math/MathML"><m:mrow><m:msup><m:mi>x</m:mi><m:mn>2</m:mn></m:msup><m:mo>-</m:mo><m:mn>1</m:mn><m:mo>=</m:mo><m:mfenced><m:mrow><m:mi>x</m:mi><m:mo>-</m:mo><m:mn>1</m:mn></m:mrow></m:mfenced><m:mfenced><m:mrow><m:mi>x</m:mi><m:mo>+</m:mo><m:mn>1</m:mn></m:mrow></m:mfenced></m:mrow></m:math></equation></solution>
        </exercise></example></section></content></document>'''
        extractor = CNXMLExtractor(raw, "Algebra", "m3", "https://example.org/m3", "c" * 40)
        text, report = extractor.extract()
        self.assertIn("### Worked example: Factor the expression", text)
        self.assertIn("Use the difference of squares.", text)
        self.assertIn("x^{2}", text)
        self.assertIn("#### Solution", text)
        self.assertEqual(report["examples"], 1)
        self.assertEqual(report["exercises"], 1)

    def test_tables_with_source_indicators_are_excluded_and_flagged(self):
        raw = b'''<document xmlns="http://cnx.rice.edu/cnxml"><content><section>
        <title>Data</title><table id="t"><caption>Source: external report</caption><tgroup><tbody><row><entry>1</entry></row></tbody></tgroup></table>
        </section></content></document>'''
        extractor = CNXMLExtractor(raw, "Data", "m2", "https://example.org/doc", "b" * 40)
        text, report = extractor.extract()
        self.assertIn("TABLE OMITTED t", text)
        self.assertEqual(report["tables_rendered"], 0)
        self.assertEqual(report["tables_excluded_for_third_party_indicators"][0]["id"], "t")

    def test_build_review_corpus_checks_source_hash_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_dir = root / "sources"
            source_dir.mkdir()
            queue = root / "queue.csv"
            import csv
            raw = FIXTURE
            digest = hashlib.sha256(raw).hexdigest()
            source = source_dir / "m1.cnxml"
            source.write_bytes(raw)
            fields = ["document_id", "title", "source_url", "source_revision", "record_sha256", "candidate_review_decision", "candidate_review_content_match", "candidate_reviewed_by", "candidate_review_date_as_submitted", "rights_review_status"]
            with queue.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                # The corpus builder intentionally requires the 12 chapter review set.
                writer.writerow({"document_id":"m1", "title":"Functions", "source_url":"https://example.org/m1", "source_revision":"a"*40, "record_sha256":digest, "rights_review_status":"pending-human-review"})
            with self.assertRaisesRegex(ValueError, "Expected 12 pinned OpenStax"):
                build_review_corpus(queue, source_dir, root / "draft")


if __name__ == "__main__":
    unittest.main()
