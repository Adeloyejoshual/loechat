import unittest
from build_assistant_dataset import conversation_rows, faq_rows, grouped_split, seed_explanation_rows, seed_qa_rows, seed_dialogue_rows, seed_reading_qa_rows


class AssistantDatasetBuilderTests(unittest.TestCase):
    def setUp(self):
        self.source = {
            'document_id':'verified-test-doc', 'source_category':'natural_dialogue',
            'source_revision':'fixed-rev', 'source_url':'https://example.org/source',
            'license':'CC0 1.0', 'permitted_use':'public-domain', 'attribution_required':'yes',
            'rights_review_status':'approved', 'notes':'Author attribution retained.'
        }

    def test_assistant_rows_keep_only_prior_turns_and_do_not_cross_conversation(self):
        text = ('User: First question?\nAssistant: First answer.\n'
                'User: Follow up?\nAssistant: Follow up answer.\n\n'
                'User: Separate conversation?\nAssistant: Separate answer.')
        rows = conversation_rows(text, self.source, source_label='fixture')
        self.assertEqual(len(rows), 3)
        self.assertTrue(rows[0]['prompt'].startswith('User: First question?\nAssistant:'))
        self.assertIn('Assistant: First answer.\nUser: Follow up?', rows[1]['prompt'])
        self.assertNotIn('First question?', rows[2]['prompt'])
        self.assertEqual(rows[0]['response'], 'First answer.')
        self.assertTrue(all(r['source_document_id']=='verified-test-doc' for r in rows))

    def test_faq_pairs_keep_source_answers_without_inventing_content(self):
        text='Question: What is two plus two?\nAnswer: Four.\n\nQuestion: Why?\nAnswer: Because the example says so.'
        rows=faq_rows(text,self.source)
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['response'],'Four.')
        self.assertEqual(rows[1]['response'],'Because the example says so.')

    def test_source_explanation_template_retains_exact_definition_text(self):
        source=dict(self.source, document_id='seed', source_category='education',
            source_url='https://example.org/seed', license='permission-granted',
            permitted_use='permission-granted', attribution_required='yes', rights_review_status='approved')
        rows=seed_explanation_rows('Who asks about a person. Who is your teacher?\nWhat asks about a thing or an action. What is in the bag?',source)
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['response'],'about a person')
        self.assertEqual(rows[1]['response'],'about a thing or an action')
        self.assertEqual(rows[0]['task'],'explanation')

    def test_seed_pair_extractor_skips_malformed_question_fragments(self):
        source=dict(self.source,document_id='seed',source_url='https://example.org',
            license='permission-granted',permitted_use='permission-granted',
            attribution_required='yes',rights_review_status='approved')
        rows=seed_qa_rows('What is your name? My name is Ada.\nExamples: The sun is hot. Are you ready? What a day!\nCould you help me? is a request.',source)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['response'],'My name is Ada.')

    def test_seed_dialogue_and_reading_pairing_preserve_source_text(self):
        source=dict(self.source,document_id='seed',source_url='https://example.org',
            license='permission-granted',permitted_use='permission-granted',
            attribution_required='yes',rights_review_status='approved')
        rows=seed_dialogue_rows('A: Hello.\nB: Good morning.\nA: How are you?\nB: I am well.\n',source)
        self.assertEqual(len(rows),2)
        self.assertTrue(rows[0]['prompt'].endswith('Assistant:'))
        self.assertEqual(rows[1]['response'],'I am well.')
        passage='LESSON 1: STORY\nMusa lives in town.\nQuestions:\n1. Where does Musa live?\nAnswers:\n1. In town.\n'
        qa=seed_reading_qa_rows(passage,source)
        self.assertEqual(len(qa),1)
        self.assertIn('Passage: Musa lives in town.',qa[0]['prompt'])
        self.assertEqual(qa[0]['response'],'In town.')

    def test_split_keeps_complete_source_group_together(self):
        rows=[]
        for i in range(20):
            for t in range(3):
                rows.append({'task':'conversation','source_record_id':f'doc:conversation:{i}:assistant:{t}','prompt':f'q{i}-{t}'})
        train,val=grouped_split(rows,validation_fraction=.2)
        group=lambda r:r['source_record_id'].rsplit(':assistant:',1)[0]
        self.assertTrue({group(r) for r in train}.isdisjoint({group(r) for r in val}))
        self.assertEqual(len(train)+len(val),len(rows))
        self.assertTrue(train and val)
        self.assertTrue({r['prompt'] for r in train}.isdisjoint({r['prompt'] for r in val}))

if __name__=='__main__': unittest.main()
