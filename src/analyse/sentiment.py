"""BERT-based sentiment analysis for Instagram comments."""

from transformers import pipeline


class SentimentAnalyser:
    """Scores comment sentiment using a multilingual BERT model.

    Model: nlptown/bert-base-multilingual-uncased-sentiment
    Returns 1-5 stars, normalised to -1..1 range.
    """

    def __init__(self, model: str = "nlptown/bert-base-multilingual-uncased-sentiment"):
        self.pipe = pipeline("sentiment-analysis", model=model)

    def analyse(self, text: str) -> dict:
        """Analyse a single comment. Returns score (-1 to 1), label, confidence."""
        if not text or not text.strip():
            return {"score": 0.0, "label": "neutral", "confidence": 0.0}

        result = self.pipe(text[:512])[0]  # BERT max 512 tokens
        # Model returns "1 star"..."5 stars" → normalise to -1..1
        star = int(result["label"][0])
        score = (star - 3) / 2  # 1→-1, 2→-0.5, 3→0, 4→0.5, 5→1

        if score > 0.25:
            label = "positive"
        elif score < -0.25:
            label = "negative"
        else:
            label = "neutral"

        return {
            "score": round(score, 3),
            "label": label,
            "confidence": round(result["score"], 3),
        }

    def analyse_batch(self, comments: list[dict]) -> list[dict]:
        """Analyse a list of comment dicts (must have 'text' key).

        Returns the same dicts with 'sentiment' key added.
        """
        results = []
        for comment in comments:
            sentiment = self.analyse(comment.get("text", ""))
            results.append({**comment, "sentiment": sentiment})
        return results
