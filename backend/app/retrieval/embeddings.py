import logging
from typing import List

logger = logging.getLogger(__name__)

class EmbeddingService:
    """
    Handles generating dense embeddings for text using sentence-transformers.
    """
    
    def __init__(self):
        logger.warning("EmbeddingService is not yet implemented.")
        
    def get_embedding(self, text: str) -> List[float]:
        """
        Gets embedding for a single text.
        """
        raise NotImplementedError("get_embedding is not yet implemented")
        
    def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Gets embeddings for multiple texts.
        """
        raise NotImplementedError("get_embeddings is not yet implemented")
