"""Unit and integration tests for Content Octopus & Carousel Generator."""

import unittest
import os
import json
import tempfile
from modules.content.octopus import ContentOctopus, RepurposedContentBundle
from modules.content.carousels import CarouselGenerator, CarouselDeck, CarouselSlide


class TestCarouselGenerator(unittest.TestCase):
    def setUp(self):
        self.generator = CarouselGenerator(default_platform="linkedin")

    def test_build_carousel_structure(self):
        insights = [
            "Autonomous swarms execute without human waiting loops.",
            "Memory persistence via SQLite or Honcho prevents context loss.",
            "Zero-touch automation delivers 10x faster execution."
        ]
        deck = self.generator.build_carousel_from_insights(
            topic="Autonomous Swarms",
            insights=insights,
            max_slides=5
        )

        self.assertIsInstance(deck, CarouselDeck)
        self.assertEqual(deck.title, "Autonomous Swarms")
        self.assertEqual(deck.target_platform, "linkedin")
        self.assertGreater(len(deck.slides), 2)
        
        # Verify cover slide
        cover = deck.slides[0]
        self.assertEqual(cover.slide_number, 1)
        self.assertEqual(cover.layout, "cover")
        self.assertIn("Autonomous Swarms", cover.headline)

        # Verify CTA slide
        cta = deck.slides[-1]
        self.assertEqual(cta.layout, "cta")

    def test_carousel_serialization(self):
        insights = ["Single core insight for test."]
        deck = self.generator.build_carousel_from_insights("Test Topic", insights)
        deck_dict = deck.to_dict()

        self.assertIn("slides", deck_dict)
        self.assertIn("slide_count", deck_dict)
        self.assertEqual(deck_dict["slide_count"], len(deck.slides))

        markdown = deck.to_markdown()
        self.assertIn("# CAROUSEL: Test Topic", markdown)
        self.assertIn("Slide 1", markdown)


class TestContentOctopus(unittest.TestCase):
    def setUp(self):
        self.engine = ContentOctopus()

    def test_process_transcript_generates_all_assets(self):
        raw_text = (
            "Multi-agent architecture enables decentralized problem solving. "
            "Agents communicate using asynchronous JSON payloads and deterministic schemas. "
            "Continuous verification ensures code robustness before deployment. "
            "Zero human bottlenecks ensure uninterrupted production flow."
        )
        bundle = self.engine.process_transcript(raw_text, title="Multi-Agent Architecture")

        self.assertIsInstance(bundle, RepurposedContentBundle)
        self.assertEqual(bundle.source_title, "Multi-Agent Architecture")
        self.assertEqual(bundle.source_type, "transcript")
        
        # Check hooks
        self.assertGreaterEqual(len(bundle.key_hooks), 1)
        
        # Check X thread
        self.assertGreaterEqual(len(bundle.x_thread), 3)
        self.assertIn("🧵👇", bundle.x_thread[0])
        self.assertIn("TL;DR:", bundle.x_thread[-1])

        # Check LinkedIn post
        self.assertIn("#AutonomousAI", bundle.linkedin_post)
        self.assertIn("Multi-Agent Architecture", bundle.linkedin_post)

        # Check Carousel integration
        self.assertIsNotNone(bundle.carousel)
        self.assertIn("slides", bundle.carousel)
        self.assertGreaterEqual(bundle.carousel["slide_count"], 3)

        # Check Action items
        self.assertGreaterEqual(len(bundle.action_items), 1)

    def test_process_youtube_url(self):
        url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        bundle = self.engine.process_youtube_url(url, fallback_title="Rick Roll Protocol")

        self.assertEqual(bundle.source_type, "url")
        self.assertIn("dQw4w9WgXcQ", bundle.source_title)
        self.assertTrue(len(bundle.x_thread) > 0)
        self.assertTrue(len(bundle.linkedin_post) > 0)

    def test_markdown_and_dict_export(self):
        bundle = self.engine.process_transcript("Simple test statement for export testing.")
        
        # Verify dict
        data = bundle.to_dict()
        self.assertIsInstance(data, dict)
        self.assertEqual(data["source_title"], "Autonomous Blueprint")

        # Verify markdown
        md = bundle.to_markdown()
        self.assertIn("# 🐙 CONTENT OCTOPUS ASSET BUNDLE", md)
        self.assertIn("## 🧵 X / Twitter Thread", md)
        self.assertIn("## 💼 LinkedIn Long-Form Post", md)

    def test_empty_or_sparse_input_graceful_handling(self):
        bundle = self.engine.process_transcript("")
        self.assertIsNotNone(bundle.summary_brief)
        self.assertGreater(len(bundle.x_thread), 0)
        self.assertGreater(len(bundle.key_hooks), 0)

    def test_youtube_offline_or_invalid_fallback(self):
        bundle = self.engine.process_youtube_url("https://example.com/invalid_video", fallback_title="Offline Video")
        self.assertEqual(bundle.source_type, "url")
        self.assertIn("Offline Video", bundle.source_title)

    def test_cli_execution_with_output_file(self):
        import subprocess
        import sys
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            cmd = [
                sys.executable,
                os.path.join(os.path.dirname(__file__), "..", "modules", "content", "octopus.py"),
                "--title", "CLI Smoke Test",
                "--output", tmp_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, f"CLI failed: {result.stderr}")
            self.assertTrue(os.path.exists(tmp_path))
            with open(tmp_path, "r", encoding="utf-8") as f:
                saved = json.load(f)
            self.assertEqual(saved["source_title"], "CLI Smoke Test")
            self.assertIn("carousel", saved)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


if __name__ == "__main__":
    unittest.main()
