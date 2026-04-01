"""LDA-based topic/theme extraction from comment batches."""

from sklearn.decomposition import LatentDirichletAllocation
from sklearn.feature_extraction.text import CountVectorizer


class ThemeExtractor:
    """Extracts recurring themes from a batch of comments using LDA."""

    def __init__(self, n_topics: int = 5, min_comments: int = 5):
        self.n_topics = n_topics
        self.min_comments = min_comments

    def extract(self, comments: list[str]) -> list[dict]:
        """Extract top themes from comment texts.

        Returns empty list if fewer than min_comments provided.
        Each theme has: theme_id, keywords (top 5 words), weight.
        """
        # Filter out empty/very short comments
        texts = [c for c in comments if c and len(c.strip()) > 3]
        if len(texts) < self.min_comments:
            return []

        vectorizer = CountVectorizer(
            max_df=0.95,
            min_df=2,
            stop_words="english",
            max_features=1000,
        )

        try:
            dtm = vectorizer.fit_transform(texts)
        except ValueError:
            # Not enough vocabulary after filtering
            return []

        # Adjust n_topics if we have very few documents
        n_topics = min(self.n_topics, max(1, len(texts) // 3))

        lda = LatentDirichletAllocation(
            n_components=n_topics,
            random_state=42,
            max_iter=20,
        )
        lda.fit(dtm)

        feature_names = vectorizer.get_feature_names_out()
        themes = []
        for idx, topic in enumerate(lda.components_):
            top_indices = topic.argsort()[-5:][::-1]
            keywords = [feature_names[i] for i in top_indices]
            themes.append({
                "theme_id": idx,
                "keywords": keywords,
                "weight": round(float(topic.sum()), 2),
            })

        return sorted(themes, key=lambda t: t["weight"], reverse=True)
