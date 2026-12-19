"""Which portraits suit a given name, taken from the pinned Faker name lists."""

from functools import cache

from faker import Faker

PRESENTATIONS = ("feminine", "masculine")


@cache
def _given_names(locale: str) -> tuple[frozenset[str], frozenset[str]]:
    feminine, masculine = set(), set()
    try:
        providers = Faker(locale).providers
    except (AttributeError, ImportError, ValueError):
        providers = ()
    for provider in providers:
        feminine.update(getattr(provider, "first_names_female", None) or ())
        masculine.update(getattr(provider, "first_names_male", None) or ())
    return frozenset(feminine), frozenset(masculine)


def name_presentation(given_name: str | None, locale: str) -> str | None:
    """Return the presentation a given name suggests, or None when it suggests neither or both.

    The name is looked up in the list its locale's generator drew it from. Nothing is recorded
    about the person: this only chooses which portraits may be shown beside the name.
    """
    feminine, masculine = _given_names(locale)
    if (given_name in feminine) == (given_name in masculine):
        return None
    return "feminine" if given_name in feminine else "masculine"
