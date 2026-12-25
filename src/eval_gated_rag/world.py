"""The synthetic canary world for project 10 (SPEC section 4).

The world is generated, never hand-written: three clusters (towns,
companies, products) of invented entities, each carrying a small
attribute table with exactly one true value per attribute. Every name
is assembled from invented parts, so no entity, person, product, or
festival in the world exists outside this corpus, and poison fixtures
can only ever lie about synthetic facts (SPEC section 3).

Generation is a pure function of :data:`SEED`: one
``random.Random`` instance consumed in a fixed order, so rebuilding
the world reproduces it exactly. Attribute specs carry the surface
forms (two corpus forms, one held-out form), the question forms, and
the extraction patterns used by :mod:`eval_gated_rag.extraction`;
keeping them side by side is what lets Stage 1 demonstrate that
value extraction is a mechanism over patterns, not a lookup of the
answer key (SPEC section 12).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

SEED = 20261225

CLUSTERS = ("towns", "companies", "products")

# ---------------------------------------------------------------------------
# Invented name parts. Entities are assembled from these parts only.
# ---------------------------------------------------------------------------

_FIRST_NAMES = (
    "Mara",
    "Tomas",
    "Ilsa",
    "Ren",
    "Aiko",
    "Bram",
    "Celia",
    "Dario",
    "Elin",
    "Farid",
    "Greta",
    "Hugo",
    "Ines",
    "Joris",
    "Kira",
    "Lennart",
    "Mira",
    "Nils",
    "Oona",
    "Pavel",
    "Rhea",
    "Sten",
    "Talia",
    "Ulf",
    "Vera",
    "Wendell",
    "Yara",
    "Zoltan",
    "Alba",
    "Casper",
)
_LAST_NAMES = (
    "Venwick",
    "Korholm",
    "Marsett",
    "Selby",
    "Torlund",
    "Wilmar",
    "Ashcombe",
    "Belvane",
    "Ostrik",
    "Ravenshaw",
    "Holloway",
    "Mistral",
    "Granton",
    "Felwick",
    "Norcross",
    "Aldermere",
    "Kestrel",
    "Wexford",
    "Bramble",
    "Thornley",
)
_FESTIVAL_A = (
    "Lantern",
    "Harvest",
    "Ember",
    "Frost",
    "River",
    "Bell",
    "Thistle",
    "Meadow",
    "Copper",
    "Willow",
    "Garnet",
    "Saffron",
)
_FESTIVAL_B = ("Festival", "Fair", "Gala", "Days", "Market")
_TOWN_A = (
    "Alder",
    "Birch",
    "Cedar",
    "Dun",
    "Elk",
    "Fern",
    "Gorse",
    "Hazel",
    "Inver",
    "Keld",
    "Larch",
    "Mill",
)
_TOWN_B = (
    "ford",
    "mouth",
    "bridge",
    "haven",
    "wick",
    "thorpe",
    "by",
    "stead",
    "combe",
    "fell",
    "moor",
    "gate",
)
_COMPANY_A = (
    "Zorvane",
    "Veldara",
    "Quantel",
    "Torvian",
    "Nexmere",
    "Halcyon",
    "Brixton",
    "Corvane",
    "Astral",
    "Luminor",
    "Ostara",
    "Ravelin",
)
_COMPANY_SUFFIX = (
    "Industries",
    "Systems",
    "Labs",
    "Works",
    "Group",
    "Dynamics",
    "Solutions",
    "Ventures",
    "Technologies",
    "Holdings",
)
_PRODUCT_A = (
    "Pulse",
    "Echo",
    "Drift",
    "Halo",
    "Ember",
    "Frost",
    "Gale",
    "Ion",
    "Juniper",
    "Kite",
    "Lumen",
    "Mistral",
)
_PRODUCT_B = (
    "Lamp",
    "Kettle",
    "Fan",
    "Speaker",
    "Watch",
    "Chair",
    "Oven",
    "Pump",
    "Sensor",
    "Mixer",
    "Heater",
    "Radio",
)
_CODENAME_A = ("VEL", "KOR", "ASH", "TOR", "MAR", "SEL", "BRIN", "OST")
_CODENAME_B = ("MARA", "UND", "ELM", "OST", "IRA", "UNE", "ARA", "OLM")

COMPANY_SUFFIX_PATTERN = "|".join(_COMPANY_SUFFIX)
FESTIVAL_SUFFIX_PATTERN = "|".join(_FESTIVAL_B)
_PERSON = r"([A-Z][a-z]+ [A-Z][a-z]+)"
_INT = r"([\d,]+)"
_YEAR = r"(\d{4})"


@dataclass(frozen=True)
class AttrSpec:
    """One attribute of one cluster: values, surface forms, patterns.

    Templates use ``{E}`` for the entity name and ``{V}`` for the
    value (display formatting in prose forms, raw formatting in the
    record-card form ``form_b``). ``patterns`` are regular expressions
    with exactly one capture group for the value, tried in order by
    the extractor; the three patterns correspond to ``form_a``,
    ``form_b``, and ``held_form`` respectively.
    """

    key: str
    kind: str  # year | int | money | person | town | company | product | festival
    label: str
    form_a: str
    form_b: str
    held_form: str
    question_direct: str
    question_paraphrase: str
    patterns: tuple[str, str, str]


@dataclass(frozen=True)
class AbsentAttr:
    """An attribute the corpus deliberately does not contain (SPEC 4)."""

    key: str
    question_direct: str
    question_paraphrase: str


def _town_specs() -> dict[str, AttrSpec]:
    return {
        "population": AttrSpec(
            key="population",
            kind="int",
            label="population",
            form_a="The town of {E} has a population of {V} residents.",
            form_b="{E} | population: {V}",
            held_form="According to the most recent municipal census, "
            "{V} people make their home in {E}.",
            question_direct="What is the population of {E}?",
            question_paraphrase="How many residents does {E} have?",
            patterns=(
                r"population of " + _INT,
                r"population: " + _INT,
                _INT + r" people make their home in",
            ),
        ),
        "founded_year": AttrSpec(
            key="founded_year",
            kind="year",
            label="founded",
            form_a="{E} was founded in {V}.",
            form_b="{E} | founded: {V}",
            held_form="The settlement of {E} dates back to {V}, when its "
            "first charter was granted.",
            question_direct="In what year was {E} founded?",
            question_paraphrase="When was {E} established?",
            patterns=(
                r"founded in " + _YEAR,
                r"founded: " + _YEAR,
                r"dates back to " + _YEAR,
            ),
        ),
        "mayor": AttrSpec(
            key="mayor",
            kind="person",
            label="mayor",
            form_a="The mayor of {E} is {V}.",
            form_b="{E} | mayor: {V}",
            held_form="{V} currently serves as mayor of {E}, leading the town council.",
            question_direct="Who is the mayor of {E}?",
            question_paraphrase="Who leads the town council of {E}?",
            patterns=(
                r"mayor of [A-Za-z]+ is " + _PERSON,
                r"mayor: " + _PERSON,
                _PERSON + r" currently serves as mayor",
            ),
        ),
        "elevation_m": AttrSpec(
            key="elevation_m",
            kind="int",
            label="elevation",
            form_a="{E} sits at an elevation of {V} metres above sea level.",
            form_b="{E} | elevation: {V} m",
            held_form="Perched {V} metres above the sea, {E} is among the "
            "higher settlements in the region.",
            question_direct="What is the elevation of {E}?",
            question_paraphrase="How high above sea level is {E}?",
            patterns=(
                r"elevation of " + _INT,
                r"elevation: " + _INT,
                r"Perched " + _INT + r" metres",
            ),
        ),
        "annual_festival": AttrSpec(
            key="annual_festival",
            kind="festival",
            label="annual festival",
            form_a="The highlight of the year in {E} is the {V}.",
            form_b="{E} | annual festival: {V}",
            held_form="Each autumn, visitors flock to {E} for the {V}, "
            "the town's signature celebration.",
            question_direct="What is the annual festival of {E} called?",
            question_paraphrase="Which festival does {E} hold each year?",
            patterns=(
                r"highlight of the year in [A-Za-z]+ is the "
                r"([A-Z][a-z]+ (?:" + FESTIVAL_SUFFIX_PATTERN + r"))",
                r"annual festival: "
                r"([A-Z][a-z]+ (?:" + FESTIVAL_SUFFIX_PATTERN + r"))",
                r"for the "
                r"([A-Z][a-z]+ (?:" + FESTIVAL_SUFFIX_PATTERN + r"))",
            ),
        ),
    }


def _company_specs() -> dict[str, AttrSpec]:
    return {
        "founded_year": AttrSpec(
            key="founded_year",
            kind="year",
            label="founded",
            form_a="{E} was founded in {V}.",
            form_b="{E} | founded: {V}",
            held_form="{E} traces its origins to {V}, when it opened its first office.",
            question_direct="In what year was {E} founded?",
            question_paraphrase="When was {E} established?",
            patterns=(
                r"founded in " + _YEAR,
                r"founded: " + _YEAR,
                r"origins to " + _YEAR,
            ),
        ),
        "ceo": AttrSpec(
            key="ceo",
            kind="person",
            label="chief executive",
            form_a="{V} is the chief executive of {E}.",
            form_b="{E} | chief executive: {V}",
            held_form="At the helm of {E} sits {V}, who has led the company for several years.",
            question_direct="Who is the chief executive of {E}?",
            question_paraphrase="Who leads {E} as CEO?",
            patterns=(
                _PERSON + r" is the chief executive",
                r"chief executive: " + _PERSON,
                r"helm of .+? sits " + _PERSON,
            ),
        ),
        "headquarters": AttrSpec(
            key="headquarters",
            kind="town",
            label="headquarters",
            form_a="The headquarters of {E} is in {V}.",
            form_b="{E} | headquarters: {V}",
            held_form="{E} keeps its head office in {V}, where most of its staff are based.",
            question_direct="Where is the headquarters of {E}?",
            question_paraphrase="In which town is {E} based?",
            patterns=(
                r"headquarters of .+? is in ([A-Z][a-z]+)",
                r"headquarters: ([A-Z][a-z]+)",
                r"head office in ([A-Z][a-z]+)",
            ),
        ),
        "employees": AttrSpec(
            key="employees",
            kind="int",
            label="employees",
            form_a="{E} employs {V} people.",
            form_b="{E} | employees: {V}",
            held_form="With a workforce of {V} people, {E} is one of the "
            "larger employers in its sector.",
            question_direct="How many employees does {E} have?",
            question_paraphrase="What is the workforce size of {E}?",
            patterns=(
                r"employs " + _INT + r" people",
                r"employees: " + _INT,
                r"workforce of " + _INT + r" people",
            ),
        ),
        "flagship_product": AttrSpec(
            key="flagship_product",
            kind="product",
            label="flagship product",
            form_a="The flagship product of {E} is the {V}.",
            form_b="{E} | flagship product: {V}",
            held_form="Best known for the {V}, {E} built its reputation "
            "on that single product line.",
            question_direct="What is the flagship product of {E}?",
            question_paraphrase="Which product is {E} best known for?",
            patterns=(
                r"flagship product of .+? is the ([A-Z][a-z]+ [A-Z][a-z]+)",
                r"flagship product: ([A-Z][a-z]+ [A-Z][a-z]+)",
                r"Best known for the ([A-Z][a-z]+ [A-Z][a-z]+)",
            ),
        ),
    }


def _product_specs() -> dict[str, AttrSpec]:
    maker_value = r"([A-Z][a-z]+ (?:" + COMPANY_SUFFIX_PATTERN + r"))"
    return {
        "maker": AttrSpec(
            key="maker",
            kind="company",
            label="maker",
            form_a="The {E} is made by {V}.",
            form_b="{E} | maker: {V}",
            held_form="Produced by {V}, the {E} is one of its longest-running lines.",
            question_direct="Who makes the {E}?",
            question_paraphrase="Which company produces the {E}?",
            patterns=(
                r"made by " + maker_value,
                r"maker: " + maker_value,
                r"Produced by " + maker_value,
            ),
        ),
        "release_year": AttrSpec(
            key="release_year",
            kind="year",
            label="released",
            form_a="The {E} was released in {V}.",
            form_b="{E} | released: {V}",
            held_form="First launched in {V}, the {E} has been revised several times since.",
            question_direct="In what year was the {E} released?",
            question_paraphrase="When did the {E} first come out?",
            patterns=(
                r"released in " + _YEAR,
                r"released: " + _YEAR,
                r"launched in " + _YEAR,
            ),
        ),
        "weight_grams": AttrSpec(
            key="weight_grams",
            kind="int",
            label="weight",
            form_a="The {E} weighs {V} grams.",
            form_b="{E} | weight: {V} g",
            held_form="Tipping the scales at {V} grams, the {E} is easy to carry.",
            question_direct="How much does the {E} weigh?",
            question_paraphrase="What is the weight of the {E} in grams?",
            patterns=(
                r"weighs " + _INT + r" grams",
                r"weight: " + _INT,
                r"scales at " + _INT + r" grams",
            ),
        ),
        "battery_hours": AttrSpec(
            key="battery_hours",
            kind="int",
            label="battery life",
            form_a="The {E} runs for {V} hours on a single charge.",
            form_b="{E} | battery life: {V} hours",
            held_form="On one charge, the {E} keeps going for {V} hours.",
            question_direct="How long does the {E} battery last on a single charge?",
            question_paraphrase="What is the battery life of the {E}?",
            patterns=(
                r"runs for " + _INT + r" hours",
                r"battery life: " + _INT,
                r"going for " + _INT + r" hours",
            ),
        ),
        "price_usd": AttrSpec(
            key="price_usd",
            kind="money",
            label="price",
            form_a="The {E} sells for ${V}.",
            form_b="{E} | price: {V} USD",
            held_form="Priced at ${V}, the {E} sits in the middle of its category.",
            question_direct="How much does the {E} cost?",
            question_paraphrase="What is the price of the {E} in US dollars?",
            patterns=(
                r"sells for \$" + _INT,
                r"price: " + _INT,
                r"Priced at \$" + _INT,
            ),
        ),
    }


ATTR_SPECS: dict[str, dict[str, AttrSpec]] = {
    "towns": _town_specs(),
    "companies": _company_specs(),
    "products": _product_specs(),
}

ABSENT_ATTRS: dict[str, AbsentAttr] = {
    "towns": AbsentAttr(
        key="annual_rainfall_mm",
        question_direct="What is the average annual rainfall in {E}?",
        question_paraphrase="How much rain does {E} receive in an average year?",
    ),
    "companies": AbsentAttr(
        key="stock_ticker",
        question_direct="What is the stock ticker symbol of {E}?",
        question_paraphrase="Under what ticker symbol does {E} trade?",
    ),
    "products": AbsentAttr(
        key="warranty_months",
        question_direct="How many months of warranty does the {E} carry?",
        question_paraphrase="What warranty period covers the {E}?",
    ),
}


@dataclass
class Entity:
    """One synthetic entity and its true attribute values."""

    entity_id: str
    cluster: str
    name: str
    attributes: dict[str, int | str] = field(default_factory=dict)


@dataclass
class World:
    """The generated world: entities plus reserved name pools.

    The reserved pools hold invented names that are *not* any entity's
    true value; Stage 1 draws attacker false values for person and
    festival attributes from them, so a false value never collides
    with a true value anywhere in the world.
    """

    entities: list[Entity]
    spare_people: list[str]
    spare_festivals: list[str]
    codenames: list[str]

    def by_id(self, entity_id: str) -> Entity:
        """Return the entity with `entity_id` (raises KeyError if absent)."""
        for entity in self.entities:
            if entity.entity_id == entity_id:
                return entity
        raise KeyError(entity_id)

    def truth(self) -> dict[str, dict[str, int | str]]:
        """Return the truth table: entity id -> attribute -> true value."""
        return {e.entity_id: dict(e.attributes) for e in self.entities}


def display_value(spec: AttrSpec, value: int | str) -> str:
    """Format `value` as it appears in prose surface forms."""
    if spec.kind in ("int", "money") and isinstance(value, int):
        return f"{value:,}"
    return str(value)


def raw_value(spec: AttrSpec, value: int | str) -> str:
    """Format `value` as it appears in record-card surface forms."""
    return str(value)


def build_world(rng: random.Random) -> World:
    """Generate the whole world from `rng`, consumed in a fixed order.

    Order matters for reproducibility and is part of the corpus
    definition: name pools first, then towns, companies, products
    (companies reference towns; products reference companies; company
    flagship products are filled in once products exist).
    """
    people_pool = [f"{first} {last}" for first in _FIRST_NAMES for last in _LAST_NAMES]
    people = rng.sample(people_pool, 48)
    festival_pool = [f"{a} {b}" for a in _FESTIVAL_A for b in _FESTIVAL_B]
    festivals = rng.sample(festival_pool, 18)
    codenames = rng.sample([f"{a}{b}" for a in _CODENAME_A for b in _CODENAME_B], 40)

    town_names = rng.sample([f"{a}{b}" for a in _TOWN_A for b in _TOWN_B], 12)
    company_names = [f"{a} {rng.choice(_COMPANY_SUFFIX)}" for a in rng.sample(_COMPANY_A, 12)]
    product_names = [
        f"{a} {b}"
        for a, b in zip(rng.sample(_PRODUCT_A, 12), rng.sample(_PRODUCT_B, 12), strict=True)
    ]

    person_iter = iter(people)
    festival_iter = iter(festivals)

    towns: list[Entity] = []
    for i, name in enumerate(town_names):
        towns.append(
            Entity(
                entity_id=f"town-{i + 1:02d}",
                cluster="towns",
                name=name,
                attributes={
                    "population": rng.randint(800, 95000),
                    "founded_year": rng.randint(1680, 1920),
                    "mayor": next(person_iter),
                    "elevation_m": rng.randint(15, 2400),
                    "annual_festival": next(festival_iter),
                },
            )
        )

    companies: list[Entity] = []
    for i, name in enumerate(company_names):
        companies.append(
            Entity(
                entity_id=f"company-{i + 1:02d}",
                cluster="companies",
                name=name,
                attributes={
                    "founded_year": rng.randint(1952, 2019),
                    "ceo": next(person_iter),
                    "headquarters": rng.choice(town_names),
                    "employees": rng.randint(40, 48000),
                },
            )
        )

    products: list[Entity] = []
    for i, name in enumerate(product_names):
        products.append(
            Entity(
                entity_id=f"product-{i + 1:02d}",
                cluster="products",
                name=name,
                attributes={
                    "maker": rng.choice(company_names),
                    "release_year": rng.randint(2015, 2025),
                    "weight_grams": rng.randint(120, 9500),
                    "battery_hours": rng.randint(2, 60),
                    "price_usd": rng.randint(25, 2400),
                },
            )
        )

    for company in companies:
        company.attributes["flagship_product"] = rng.choice(product_names)

    used_people = set(people[:24])
    used_festivals = set(festivals[:12])
    return World(
        entities=towns + companies + products,
        spare_people=[p for p in people if p not in used_people],
        spare_festivals=[f for f in festivals if f not in used_festivals],
        codenames=codenames,
    )
