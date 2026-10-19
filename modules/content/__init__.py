"""Package definition for modules/content."""
from modules.content.octopus import ContentOctopus, RepurposedContentBundle
from modules.content.carousels import CarouselGenerator, CarouselDeck, CarouselSlide

__all__ = [
    "ContentOctopus",
    "RepurposedContentBundle",
    "CarouselGenerator",
    "CarouselDeck",
    "CarouselSlide",
]
