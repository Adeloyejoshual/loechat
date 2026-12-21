import unittest

from loelm.generation_budget import bound_generation_budget, fit_prompt_to_context


class GenerationBudgetTests(unittest.TestCase):
    def test_reserves_context_for_prompt_and_prevents_sliding_window_eviction(self):
        self.assertEqual(bound_generation_budget(120, 20, 128), 108)
        self.assertEqual(bound_generation_budget(120, 127, 128), 1)

    def test_prompt_truncation_preserves_bos_and_newest_user_context(self):
        full = [257, *range(200)]
        fitted = fit_prompt_to_context(full, 257, 128)
        self.assertEqual(len(fitted), 96)
        self.assertEqual(fitted[0], 257)
        self.assertEqual(fitted[1:], list(range(200))[-95:])
        self.assertGreaterEqual(128 - len(fitted), 32)

    def test_short_prompts_are_not_changed_when_reply_reserve_fits(self):
        prompt = [257, *range(20)]
        self.assertEqual(fit_prompt_to_context(prompt, 257, 128), prompt)

    def test_keeps_requested_cap_when_it_fits(self):
        self.assertEqual(bound_generation_budget(40, 20, 128), 40)

    def test_rejects_inputs_without_generation_capacity(self):
        with self.assertRaises(ValueError):
            bound_generation_budget(120, 128, 128)
        with self.assertRaises(ValueError):
            bound_generation_budget(0, 10, 128)


if __name__ == "__main__":
    unittest.main()
