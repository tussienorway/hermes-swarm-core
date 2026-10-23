"""Content repurposing engine for multi-slide social media carousels.

Generates structured slides (title, hook, core takeaways, action steps, outro/CTA)
ready for LinkedIn PDF carousel documents or Instagram slide decks.
"""

from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional
import re
import json


@dataclass
class CarouselSlide:
    slide_number: int
    layout: str  # cover, content, stat, quote, cta
    headline: str
    body_points: List[str] = field(default_factory=list)
    callout: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CarouselDeck:
    title: str
    target_platform: str  # linkedin, instagram
    slides: List[CarouselSlide] = field(default_factory=list)
    aspect_ratio: str = "4:5"  # 4:5 for IG/LinkedIn document standard

    @property
    def slide_count(self) -> int:
        return len(self.slides)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "target_platform": self.target_platform,
            "aspect_ratio": self.aspect_ratio,
            "slide_count": self.slide_count,
            "slides": [s.to_dict() for s in self.slides]
        }

    def to_markdown(self) -> str:
        """Render carousel into human-readable slide-by-slide markdown."""
        lines = [f"# CAROUSEL: {self.title}", f"**Platform:** {self.target_platform.title()} | **Ratio:** {self.aspect_ratio} | **Slides:** {len(self.slides)}\n---"]
        for s in self.slides:
            lines.append(f"### Slide {s.slide_number} [{s.layout.upper()}]")
            lines.append(f"**{s.headline}**\n")
            if s.body_points:
                for pt in s.body_points:
                    lines.append(f"- {pt}")
                lines.append("")
            if s.callout:
                lines.append(f"> 💡 *{s.callout}*\n")
            lines.append("---")
        return "\n".join(lines)


class CarouselGenerator:
    """Builds ready-to-render social carousels from raw insights and themes."""

    def __init__(self, default_platform: str = "linkedin"):
        self.default_platform = default_platform

    def build_carousel_from_insights(
        self,
        topic: str,
        insights: List[str],
        cta_text: str = "Save this & follow for autonomous AI workflows.",
        max_slides: int = 7
    ) -> CarouselDeck:
        """Converts extracted insights into an engaging slide deck."""
        slides: List[CarouselSlide] = []
        
        # Slide 1: Cover / Hook
        slides.append(CarouselSlide(
            slide_number=1,
            layout="cover",
            headline=f"How to master {topic} without human bottlenecks",
            body_points=[
                "Break free from manual workflows.",
                "Swipe to see the full autonomous breakdown 👉"
            ],
            callout="Autonomous Multi-Agent Blueprint"
        ))

        # Core insight slides (up to max_slides - 2 for cover and CTA)
        allowed_content_slots = max(1, max_slides - 2)
        active_insights = [i for i in insights if i and i.strip()] if insights else []
        if not active_insights:
            active_insights = ["Autonomous swarms require persistent memory and continuous execution checkpoints."]

        selected_insights = active_insights[:allowed_content_slots]
        
        for idx, insight in enumerate(selected_insights, start=2):
            # Layout variation for visual engagement
            if idx == 2:
                layout = "content"
            elif idx % 3 == 0:
                layout = "quote"
            elif idx % 2 == 0:
                layout = "stat"
            else:
                layout = "content"

            # Safe regex sentence splitting preserving decimals (e.g. 1.5, v2.0)
            raw_chunks = re.split(r"(?<=[.!?])\s+", insight.strip())
            sentences = [s.strip().rstrip(".!?").strip() for s in raw_chunks if s.strip()]
            headline = sentences[0] if sentences else f"Step {idx - 1}: Core Principle"
            body = sentences[1:] if len(sentences) > 1 else ["Execute deterministically with verified agent checkpoints."]

            slides.append(CarouselSlide(
                slide_number=idx,
                layout=layout,
                headline=headline,
                body_points=body,
                callout="Key Takeaway" if layout == "quote" else None
            ))

        # Final Slide: CTA / Outro
        slides.append(CarouselSlide(
            slide_number=len(slides) + 1,
            layout="cta",
            headline="Ready to automate the swarm?",
            body_points=[
                "1. Repurpose content automatically with Content Octopus.",
                "2. Zero human friction across multi-agent pipelines.",
                "3. Drop your thoughts below."
            ],
            callout=cta_text
        ))

        return CarouselDeck(
            title=topic,
            target_platform=self.default_platform,
            slides=slides
        )
