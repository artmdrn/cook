import re

from .models import RecipePost

# Word beginnings: "вар" must match "варить", not "товар".
COOKING_WORDS = re.compile(
    r"\b(ингредиент|рецепт|пригото|нареж|наруб|смеш|добав|запек|выпек|вари|отвар|свар|жар|обжар|"
    r"туш|ложк|сол[ьи]|посол|перец|перц|масл|мук[аиу]|сахар|яйц|яиц|духовк|сковород|кастрюл|"
    r"тест[оа]|сливк|чеснок|лук)\w*"
)
MEASUREMENT = re.compile(
    r"\d\s*(г|гр|грамм\w*|кг|мл|л|шт|мин|минут\w*|°|градус\w*|(ст|ч)\.?\s*л|стакан\w*)(?!\w)"
)


def is_recipe_like(post: RecipePost) -> bool:
    """
    A cheap first look that saves asking Claude about obvious chatter. It only needs to be
    roughly right: Claude has the final say through SongBrief.is_recipe.
    """
    text = post.text.lower().replace("ё", "е")
    stems = {match[1] for match in COOKING_WORDS.finditer(text)}
    return len(stems) >= 3 or (len(stems) >= 2 and MEASUREMENT.search(text) is not None)
