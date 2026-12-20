import unittest
from conversation_format import format_assistant_prompt

class ConversationFormatTests(unittest.TestCase):
    def test_wraps_single_user_turn(self):
        self.assertEqual(format_assistant_prompt('Hello'), 'User: Hello\nAssistant:')
    def test_preserves_multiturn_transcript(self):
        text='User: Hi\nAssistant: Hello\nUser: Explain this.\nAssistant:'
        self.assertEqual(format_assistant_prompt(text),text)
    def test_rejects_empty_input(self):
        with self.assertRaises(ValueError): format_assistant_prompt('  ')

if __name__=='__main__':unittest.main()
