"""Unit and integration tests for Content Octopus & Carousel Generator."""

import unittest
from unittest.mock import patch, MagicMock
from dataclasses import dataclass
import os
import sys
import json
import tempfile
import subprocess
from modules.content.octopus import ContentOctopus, RepurposedContentBundle
from modules.content.carousels import CarouselGenerator, CarouselDeck, CarouselSlide


@dataclass
class MockTranscriptSnippet:
    text: str
    start: float = 0.0
    duration: float = 2.0


class TestCarouselGenerator(unittest.TestCase):
    def setUp(self):
        self.generator = CarouselGenerator(default_platform="linkedin")

    def test_build_carousel_structure(self):
        insights = [
            "Autonomous swarms execute without human waiting loops.",
            "Memory persistence via SQLite or Honcho prevents context loss.",
            "Zero-touch automation delivers 10x faster execution.",
        ]
        deck = self.generator.build_carousel_from_insights(
            topic="Autonomous Swarms",
            insights=insights,
            max_slides=5,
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

    def test_carousel_slide_count_property(self):
        deck = self.generator.build_carousel_from_insights("Topic", ["Insight 1", "Insight 2"])
        self.assertEqual(deck.slide_count, len(deck.slides))
        self.assertIsInstance(deck.slide_count, int)

    def test_carousel_empty_insights_fallback(self):
        # Empty insights should yield at least 3 slides: Cover, Core Insight, CTA
        deck = self.generator.build_carousel_from_insights("Empty Topic", [])
        self.assertGreaterEqual(deck.slide_count, 3)
        layouts = [s.layout for s in deck.slides]
        self.assertEqual(layouts[0], "cover")
        self.assertIn("content", layouts)
        self.assertEqual(layouts[-1], "cta")

    def test_carousel_decimal_preservation(self):
        # Decimals like v2.0 or 1.5x should not be chopped up by naive dot splitting
        deck = self.generator.build_carousel_from_insights(
            "Version Test",
            ["Autonomous swarm v2.0 boosts throughput by 1.5x with 99.9% uptime."],
        )
        content_slide = deck.slides[1]
        self.assertIn("1.5x", content_slide.headline)
        self.assertIn("v2.0", content_slide.headline)
        self.assertIn("99.9%", content_slide.headline)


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

    @patch("modules.content.octopus.ContentOctopus._fetch_youtube_transcript", return_value=None)
    @patch("modules.content.octopus.ContentOctopus._fetch_youtube_title", return_value="Never Gonna Give You Up")
    def test_process_youtube_url(self, mock_title, mock_transcript):
        url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        bundle = self.engine.process_youtube_url(url, fallback_title="Rick Roll Protocol")

        self.assertEqual(bundle.source_type, "url")
        self.assertIn("dQw4w9WgXcQ", bundle.source_title)
        self.assertIn("Never Gonna Give You Up", bundle.source_title)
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

    @patch("modules.content.octopus.ContentOctopus._fetch_youtube_title", return_value=None)
    @patch("modules.content.octopus.ContentOctopus._fetch_youtube_transcript", return_value=None)
    def test_youtube_offline_or_invalid_fallback(self, mock_title, mock_transcript):
        bundle = self.engine.process_youtube_url("https://example.com/invalid_video", fallback_title="Offline Video")
        self.assertEqual(bundle.source_type, "url")
        self.assertIn("Offline Video", bundle.source_title)

    def test_decimal_preservation_and_no_double_periods(self):
        text = (
            "Hermes swarm core v2.0 delivers 1.5x performance gains across all tasks. "
            "System reliability reaches 99.9% in multi-agent orchestration environments. "
            "Autonomous bots eliminate 85.5% of human coordination overhead."
        )
        bundle = self.engine.process_transcript(text, title="Performance Benchmark")

        # Check decimals are intact
        all_text = " ".join(bundle.x_thread) + " " + bundle.linkedin_post + " " + bundle.summary_brief
        self.assertIn("1.5x", all_text)
        self.assertIn("v2.0", all_text)
        self.assertIn("99.9%", all_text)
        self.assertIn("85.5%", all_text)

        # Check no double periods in any output strings
        for hook in bundle.key_hooks:
            self.assertNotIn("..", hook)
        for tweet in bundle.x_thread:
            self.assertNotIn("..", tweet)
        self.assertNotIn("..", bundle.summary_brief)

    def test_vtt_srt_timestamp_stripping(self):
        vtt_sample = (
            "WEBVTT\n\n"
            "1\n"
            "00:00:01.000 --> 00:00:04.500\n"
            "Autonomous agents handle end-to-end task execution.\n\n"
            "2\n"
            "00:00:05.100 --> 00:00:09.200\n"
            "Continuous verification prevents regressions before deployment.\n\n"
            "3\n"
            "00:00:10.000 --> 00:00:14.000\n"
            "Zero human bottlenecks enable round-the-clock throughput.\n"
        )
        bundle = self.engine.process_transcript(vtt_sample, title="VTT Test")
        combined_output = bundle.to_markdown()
        self.assertNotIn("00:00:01", combined_output)
        self.assertNotIn("00:00:04", combined_output)
        self.assertNotIn("-->", combined_output)
        self.assertNotIn("WEBVTT", combined_output)
        self.assertIn("Autonomous agents handle end-to-end task execution", combined_output)

    def test_tweet_length_strict_limit_and_harmonized_numbering(self):
        # Long statements exceeding standard limits
        long_part = "Autonomous swarms continuously verify code and maintain persistent state without human interaction " * 4
        text = f"{long_part}. {long_part}. {long_part}."
        bundle = self.engine.process_transcript(text, title="Extremely Long Thread Generation Test")

        self.assertGreaterEqual(len(bundle.x_thread), 3)
        for tweet in bundle.x_thread:
            self.assertLessEqual(len(tweet), 280, f"Tweet exceeds 280 chars ({len(tweet)} chars): {tweet}")

        # Check harmonized numbering in body tweets
        body_tweets = bundle.x_thread[1:-1]
        for idx, tweet in enumerate(body_tweets, 1):
            self.assertTrue(tweet.startswith(f"{idx}/{len(body_tweets)} "), f"Tweet does not start with '{idx}/{len(body_tweets)} ': {tweet}")

    def test_long_transcript_distribution(self):
        # 50 sentences representing beginning, middle, and end of a transcript
        sentences = [f"Milestone step {i:02d} executes autonomous phase {i:02d}." for i in range(50)]
        text = " ".join(sentences)
        bundle = self.engine.process_transcript(text, title="Distributed Pipeline")

        combined = " ".join(bundle.x_thread) + " " + bundle.linkedin_post
        # Sentence 0 (beginning) should be present
        self.assertIn("00", combined)
        # Sentence 49 (end) should be present
        self.assertIn("49", combined)

    @patch("modules.content.octopus.ContentOctopus._fetch_youtube_title", return_value="Dataclass Test Video")
    def test_youtube_dataclass_transcript_snippets(self, mock_title):
        snippets = [
            MockTranscriptSnippet(text="Dataclass snippet one describes autonomous operations"),
            MockTranscriptSnippet(text="Dataclass snippet two confirms verified test suites"),
            MockTranscriptSnippet(text="Dataclass snippet three handles zero-touch deployment"),
        ]

        mock_api_instance = MagicMock()
        mock_api_instance.fetch.return_value = snippets

        with patch("youtube_transcript_api.YouTubeTranscriptApi", return_value=mock_api_instance):
            bundle = self.engine.process_youtube_url("dQw4w9WgXcQ")

        self.assertIn("Dataclass snippet one", bundle.summary_brief)
        self.assertEqual(bundle.source_type, "url")
        self.assertIn("Dataclass Test Video (dQw4w9WgXcQ)", bundle.source_title)

    def test_youtube_id_extraction(self):
        self.assertEqual(self.engine._extract_youtube_id("dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(self.engine._extract_youtube_id("https://youtu.be/dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(self.engine._extract_youtube_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10s"), "dQw4w9WgXcQ")
        self.assertEqual(self.engine._extract_youtube_id("https://www.youtube.com/embed/dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(self.engine._extract_youtube_id("https://www.youtube.com/shorts/dQw4w9WgXcQ"), "dQw4w9WgXcQ")

    @patch("modules.content.octopus.ContentOctopus._fetch_youtube_title", return_value="Fallback Test")
    def test_youtube_api_exception_fallback(self, mock_title):
        with patch("modules.content.octopus.ContentOctopus._fetch_youtube_transcript", side_effect=Exception("Blocked")):
            bundle = self.engine.process_youtube_url("dQw4w9WgXcQ", fallback_title="Fallback Title")
            self.assertEqual(bundle.source_type, "url")
            self.assertIn("Autonomous multi-agent orchestration", bundle.summary_brief)

    def test_cli_execution_with_output_file(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            cmd = [
                sys.executable,
                os.path.join(os.path.dirname(__file__), "..", "modules", "content", "octopus.py"),
                "--title",
                "CLI Smoke Test",
                "--output",
                tmp_path,
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
            self.assertEqual(result.returncode, 0, f"CLI failed: {result.stderr}")
            self.assertTrue(os.path.exists(tmp_path))
            with open(tmp_path, "r", encoding="utf-8") as f:
                saved = json.load(f)
            self.assertEqual(saved["source_title"], "CLI Smoke Test")
            self.assertIn("carousel", saved)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_cli_exit_code_on_missing_file(self):
        missing_file = os.path.join(os.path.dirname(__file__), "non_existent_file_987654.txt")
        cmd = [
            sys.executable,
            os.path.join(os.path.dirname(__file__), "..", "modules", "content", "octopus.py"),
            "--input",
            missing_file,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode, 1)
        self.assertIn("not found", result.stderr.lower())

    def test_cli_auto_creates_parent_directories(self):
        temp_dir = tempfile.mkdtemp()
        nested_file = os.path.join(temp_dir, "deeply", "nested", "path", "bundle.json")
        try:
            cmd = [
                sys.executable,
                os.path.join(os.path.dirname(__file__), "..", "modules", "content", "octopus.py"),
                "--title",
                "Directory Creation Test",
                "--output",
                nested_file,
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
            self.assertEqual(result.returncode, 0, f"CLI failed: {result.stderr}")
            self.assertTrue(os.path.exists(nested_file))
            with open(nested_file, "r", encoding="utf-8") as f:
                saved = json.load(f)
            self.assertEqual(saved["source_title"], "Directory Creation Test")
        finally:
            import shutil
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)

    def test_utf8_handling(self):
        norwegian_text = (
            "Autonome agenter utfører kontinuerlig testing av systemet. "
            "Vi sikrer at bokstaver som æ, ø og å håndteres korrekt i JSON og Markdown. "
            "Dette forhindrer feilaktig escaping og sikrer feilfri visning på tvers av verktøy."
        )
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            cmd = [
                sys.executable,
                os.path.join(os.path.dirname(__file__), "..", "modules", "content", "octopus.py"),
                "--title",
                "Norsk Tittel",
                "--output",
                tmp_path,
            ]
            # Pass norwegian_text via stdin to test stdin support as well!
            result = subprocess.run(cmd, input=norwegian_text, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, f"CLI failed: {result.stderr}")
            with open(tmp_path, "r", encoding="utf-8") as f:
                raw_content = f.read()
            # Verify ensure_ascii=False kept æ, ø, å unescaped
            self.assertIn("æ", raw_content)
            self.assertIn("ø", raw_content)
            self.assertIn("å", raw_content)
            self.assertNotIn("\\u00e6", raw_content)
            self.assertNotIn("\\u00f8", raw_content)
            self.assertNotIn("\\u00e5", raw_content)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


if __name__ == "__main__":
    unittest.main()
