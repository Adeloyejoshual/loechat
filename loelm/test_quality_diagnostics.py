import unittest

try:
    from .quality_diagnostics import build_inference_diagnostics, diagnose_generated_text
except ImportError:
    from quality_diagnostics import build_inference_diagnostics, diagnose_generated_text


class GenerationDiagnosticsTests(unittest.TestCase):
    def test_flags_dominant_token_loop_without_returning_text(self):
        result = diagnose_generated_text("the the the the the the the the the the")
        self.assertEqual(result["reliability_status"], "flagged")
        self.assertIn("dominant-token", result["signals"])
        self.assertEqual(result["dominant_word_share"], 1.0)
        self.assertNotIn("text", result)

    def test_flags_short_clipped_word_pattern_that_word_count_gate_misses(self):
        result = diagnose_generated_text("Where as asks about a ute pla place.")
        self.assertIn("possible-word-fragment", result["signals"])
        self.assertEqual(result["possible_prefix_fragment_pairs"], 1)

    def test_reports_effective_generation_cap_when_prompt_uses_context(self):
        result = build_inference_diagnostics(
            diagnose_generated_text("A short reply."),
            prompt_tokens_before_truncation=20,
            prompt_tokens_used=20,
            context_window_tokens=128,
            generated_tokens=108,
            max_new_tokens=108,
            max_new_tokens_requested=120,
            eos_reached=False,
            temperature_requested=0.2,
            temperature_used=0.2,
            top_k_requested=10,
            top_k_used=10,
            latency_ms=12.0,
        )
        generation = result["generation"]
        self.assertEqual(generation["max_new_tokens_requested"], 120)
        self.assertEqual(generation["max_new_tokens"], 108)
        self.assertTrue(generation["generation_budget_limited_by_context"])
        self.assertTrue(generation["prompt_preserved_during_generation"])

    def test_reports_context_truncation_and_token_cap_as_inference_signals(self):
        # Text analysis remains neutral; generation metadata is added by inference.py.
        result = diagnose_generated_text("A short answer.")
        self.assertEqual(result["reliability_status"], "no-obvious-mechanical-issue")
        self.assertIn("not semantic", result["scope"])

    def test_does_not_claim_a_short_clear_reply_is_semantically_correct(self):
        result = diagnose_generated_text("The word where asks about a place.")
        self.assertEqual(result["signals"], [])
        self.assertEqual(result["reliability_status"], "no-obvious-mechanical-issue")
        self.assertIn("factuality", result["scope"])

    def test_flags_unicode_replacement_characters(self):
        result = diagnose_generated_text("A word with \ufffd corruption.")
        self.assertIn("invalid-utf8-replacement-character", result["signals"])
        self.assertEqual(result["replacement_character_count"], 1)

    def test_inference_metadata_flags_truncated_prompt_and_missing_eos_at_cap(self):
        text = diagnose_generated_text("A concise answer.")
        result = build_inference_diagnostics(
            text,
            prompt_tokens_before_truncation=210,
            prompt_tokens_used=127,
            context_window_tokens=128,
            generated_tokens=48,
            max_new_tokens=48,
            eos_reached=False,
            temperature_requested=0.0,
            temperature_used=1.0,
            top_k_requested=16,
            top_k_used=1,
            latency_ms=34.5,
        )
        self.assertEqual(result["reliability_status"], "flagged")
        self.assertEqual(result["signals"], [
            "prompt-truncated-to-context-window",
            "generation-ended-at-token-limit-without-eos",
        ])
        self.assertEqual(result["generation"]["prompt_tokens_removed"], 83)
        self.assertEqual(result["generation"]["top_k_used"], 1)
        self.assertEqual(result["generation"]["max_new_tokens_requested"], 48)
        self.assertFalse(result["generation"]["generation_budget_limited_by_context"])
        self.assertTrue(result["generation"]["prompt_preserved_during_generation"])
        self.assertNotIn("prompt", result["generation"])


if __name__ == "__main__":
    unittest.main()
