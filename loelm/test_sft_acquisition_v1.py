import tempfile
import unittest
from pathlib import Path

from acquire_sft_sources_v1 import SOURCES
from build_sft_acquisition_v1 import file_meta, row_fits
from fit_sft_tokenizer_v1 import fit


class CharacterTokenizer:
    def __init__(self):
        self.inputs=[]
    def encode(self, text):
        self.inputs.append(text)
        return list(text)


class AcquisitionBuilderTests(unittest.TestCase):
    def test_single_prompt_gets_role_boundaries(self):
        tok=CharacterTokenizer()
        self.assertTrue(row_fits({'prompt':'What is this?','response':'A thing.'},tok))
        self.assertEqual(tok.inputs[0],'User: What is this?\nAssistant:')

    def test_dialogue_prompt_is_not_double_wrapped(self):
        prompt='User: Hi.\nAssistant: Hello.\nUser: How are you?\nAssistant:'
        tok=CharacterTokenizer()
        self.assertTrue(row_fits({'prompt':prompt,'response':'Well, thanks.'},tok))
        self.assertEqual(tok.inputs[0],prompt)

    def test_long_answer_is_rejected_without_truncation(self):
        tok=CharacterTokenizer()
        row={'prompt':'A question?','response':'x'*600}
        self.assertFalse(row_fits(row,tok))
        self.assertEqual(row['response'],'x'*600)

    def test_tokenizer_fit_excludes_malformed_dialogue_and_records_source(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);raw=root/'raw';(raw/'ccpe').mkdir(parents=True)
            conversations=[
                {'conversationId':'good','utterances':[{'speaker':'USER','text':'Hello there.'},{'speaker':'ASSISTANT','text':'Good morning.'}]},
                {'conversationId':'bad','utterances':[{'speaker':'USER','text':'First.'},{'speaker':'USER','text':'Repeated role.'},{'speaker':'ASSISTANT','text':'Reply.'}]},
            ]
            (raw/'ccpe/data.json').write_text(__import__('json').dumps(conversations),encoding='utf-8')
            record=fit(raw,root/'tokenizer',vocab_size=300)
            self.assertEqual(record['eligible_conversations'],1)
            self.assertEqual(record['excluded_adjacent_same_role_conversations'],1)
            self.assertEqual(record['source_family'],'ccpe-m')

    def test_source_provenance_retains_revision_licence_and_url(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/'data.json';p.write_text('data',encoding='utf-8')
            record=file_meta(p,root,SOURCES['ccpe']['revision'],'ccpe-m','CC-BY-4.0','https://creativecommons.org/licenses/by/4.0/','CCPE authors')
            self.assertIn(SOURCES['ccpe']['revision'],record['source_url'])
            self.assertEqual(record['source_license'],'CC-BY-4.0')
            self.assertEqual(record['source_file_sha256'],'3a6eb0790f39ac87c94f3856b2dd2c5d110e6811602261a9a923d3bb23adc8b7')


if __name__=='__main__':unittest.main()
