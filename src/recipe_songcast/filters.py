from .models import RecipePost

RECIPE_KEYWORDS = {
    "ингредиенты", "рецепт", "приготов", "нареж", "смеш", "добав", "запек",
    "вар", "жар", "ложк", "грам", "гр", "мл", "соль", "перец", "масло",
    "мука", "сахар", "яйц", "минут", "духовк", "сковород", "кастрюл",
}


def is_recipe_like(post: RecipePost) -> bool:
    """Return True for posts that look like recipes, not channel chatter.

    The Telegram source is Russian-first, so this intentionally uses Russian
    cooking stems plus simple structure signals. It is conservative enough to
    skip obvious announcements while still processing terse recipe posts.
    """
    text = post.text.lower()
    keyword_hits = sum(1 for keyword in RECIPE_KEYWORDS if keyword in text)
    has_measurement = any(unit in text for unit in (" г", "гр", " мл", "ст. л", "ч. л", "°", "мин"))
    has_steps = any(marker in text for marker in ("1.", "2.", "•", "- ", "\n"))
    return keyword_hits >= 2 or (keyword_hits >= 1 and has_measurement and has_steps)
