"""Fixed merchant rules: which category a bank description belongs to.

Bank statements rarely have a category column, so imported rows are matched against
the description: first the user's own earlier choices for the same merchant, then the
keyword list below. This is plain rule matching (no machine learning): the same
description always gives the same category, and the user can change it in the preview.

Matching is on whole words, case-insensitive, after punctuation that banks add ("UBER*
EATS", "AMZN MKTP UK*AB12") is turned into spaces. When several keywords match, the
longest wins: "UBER EATS" is Food but "UBER" is Transport, "TESCO MOBILE" is Phone but
"TESCO" is Groceries, "ENTERPRISE RENT-A-CAR" is Transport, not Rent.
"""

import re

# Category -> keywords found in bank descriptions (UK first, then common Indian merchants).
RULES: dict[str, list[str]] = {
    "Groceries": [
        "tesco", "sainsbury", "sainsburys", "sainsbury's", "asda", "aldi", "lidl", "morrisons",
        "waitrose", "co-op", "coop", "co op", "ocado", "iceland", "m&s food", "m&s simply food",
        "marks spencer food", "spar", "londis", "costcutter", "whole foods", "farmfoods", "nisa",
        "budgens", "amazon fresh", "getir", "supermarket", "grocery", "groceries",
        "bigbasket", "blinkit", "zepto", "dmart", "d-mart", "jiomart", "reliance fresh", "reliance smart",
        "more supermarket", "nature's basket", "swiggy instamart", "instamart", "spencer's",
    ],
    "Food": [
        "deliveroo", "just eat", "uber eats", "ubereats", "mcdonalds", "mcdonald's", "kfc",
        "burger king", "nandos", "nando's", "domino", "dominos", "domino's", "pizza hut", "subway",
        "greggs", "wagamama", "five guys", "itsu", "wasabi", "tortilla", "pizza express",
        "pizzaexpress", "franco manca", "dishoom", "chipotle", "taco bell", "popeyes", "wingstop",
        "papa johns", "papa john's", "honest burgers", "zizzi", "prezzo", "bella italia", "toby carvery",
        "wetherspoon", "j d wetherspoon", "restaurant", "takeaway", "take away", "grill", "pizza",
        "swiggy", "zomato", "haldiram", "haldirams", "barbeque nation",
    ],
    "Coffee": [
        "costa", "starbucks", "pret", "pret a manger", "caffe nero", "caffè nero", "nero",
        "gail's", "gails", "black sheep coffee", "coffee", "cafe", "café",
        "chaayos", "third wave coffee", "cafe coffee day", "ccd", "chai point", "blue tokai",
    ],
    "Rent": [
        "rent", "landlord", "letting", "lettings", "estate agent", "unite students", "iq student",
        "student accommodation", "openrent", "nestaway",
    ],
    "Bills": [
        "octopus energy", "british gas", "edf", "edf energy", "eon", "e.on", "ovo", "ovo energy",
        "scottish power", "shell energy", "so energy", "utility warehouse", "bulb energy",
        "thames water", "united utilities", "severn trent", "anglian water", "yorkshire water",
        "southern water", "welsh water", "dwr cymru", "south west water", "council tax",
        "tv licence", "tv licensing", "energy", "electricity",
        "tata power", "bescom", "adani electricity", "mahanagar gas", "bses", "msedcl",
    ],
    "Phone": [
        "vodafone", "ee limited", "ee ltd", "o2", "three.co.uk", "hutchison 3g", "giffgaff", "lebara",
        "lyca", "lycamobile", "voxi", "smarty", "id mobile", "tesco mobile", "sky mobile",
        "virgin media", "bt group", "sky broadband", "talktalk", "plusnet", "community fibre",
        "hyperoptic", "broadband", "jio", "airtel", "bsnl", "vi postpaid",
    ],
    "Transport": [
        "tfl", "transport for london", "merseyrail", "trainline", "national rail", "avanti",
        "avanti west coast", "lner", "gwr", "crosscountry", "scotrail", "thameslink", "southeastern",
        "southern railway", "transpennine", "northern trains", "northern rail", "c2c", "greater anglia",
        "west midlands trains", "chiltern railways", "arriva", "stagecoach", "first bus",
        "national express", "megabus", "uber", "bolt", "lime", "addison lee", "zipcar",
        "enterprise rent-a-car", "rent-a-car", "car rental", "shell", "bp", "esso", "texaco",
        "petrol", "fuel", "parking", "ncp", "ringgo", "paybyphone", "dart charge",
        "ola", "rapido", "fastag", "indian oil", "hpcl", "bharat petroleum", "delhi metro", "dmrc",
        "namma metro",
    ],
    "Travel": [
        "ryanair", "easyjet", "british airways", "jet2", "wizz", "wizz air", "emirates", "qatar airways",
        "air india", "indigo airlines", "interglobe", "vistara", "eurostar", "booking.com", "airbnb",
        "expedia", "hotels.com", "premier inn", "travelodge", "hotel", "airline", "airways",
        "makemytrip", "goibibo", "cleartrip", "yatra", "oyo", "irctc",
    ],
    "Shopping": [
        "amazon", "amzn", "amazon marketplace", "ebay", "argos", "primark", "next retail", "next plc",
        "next directory", "h&m", "zara", "asos", "boohoo", "jd sports", "sports direct", "tk maxx",
        "ikea", "currys", "john lewis", "apple store", "uniqlo", "new look", "river island",
        "marks & spencer", "marks and spencer", "matalan", "decathlon", "poundland", "b&m",
        "home bargains", "the range", "dunelm", "screwfix", "b&q", "wickes", "homebase", "shein", "vinted",
        "flipkart", "myntra", "ajio", "nykaa", "meesho", "tata cliq", "croma", "reliance digital",
    ],
    "Gym": [
        "puregym", "pure gym", "the gym group", "gym group", "david lloyd", "nuffield",
        "anytime fitness", "fitness first", "virgin active", "better leisure", "snap fitness",
        "jd gym", "1rebel", "f45", "gold's gym", "cult.fit", "cultfit", "gym", "fitness", "myprotein",
    ],
    "Health": [
        "boots", "superdrug", "lloyds pharmacy", "pharmacy", "chemist", "dentist", "dental", "nhs",
        "optician", "specsavers", "vision express", "holland & barrett", "holland and barrett",
        "apollo pharmacy", "1mg", "pharmeasy", "netmeds", "practo",
    ],
    "Entertainment": [
        "cinema", "odeon", "cineworld", "vue", "everyman", "picturehouse", "ticketmaster", "eventbrite",
        "see tickets", "o2 academy", "steampowered", "steam games", "playstation", "xbox", "nintendo",
        "bowling", "theatre", "bookmyshow", "pvr", "inox",
    ],
    "Subscriptions": [
        "netflix", "spotify", "disney plus", "disney+", "amazon prime", "prime video", "apple.com/bill",
        "apple music", "youtube premium", "now tv", "sky digital", "paramount+", "crunchyroll", "audible",
        "icloud", "google storage", "google one", "dropbox", "adobe", "microsoft 365", "office 365",
        "linkedin premium", "patreon", "chatgpt", "openai", "claude.ai",
        "hotstar", "jiocinema", "sonyliv", "zee5",
    ],
    "Education": [
        "university", "college", "tuition", "school fees", "udemy", "coursera", "edx", "skillshare",
        "duolingo", "waterstones", "whsmith", "books", "bookshop", "byju", "byju's", "unacademy",
    ],
    "Insurance": [
        "insurance", "aviva", "admiral", "direct line", "axa", "churchill", "hastings direct",
        "legal & general", "legal and general", "vitality", "bupa", "more than", "lv=",
        "lic of india", "hdfc ergo", "icici lombard", "star health", "acko", "policybazaar",
    ],
    "Loans": [
        "loan", "loans", "student loans company", "slc", "mortgage", "emi", "bajaj finance", "zopa",
    ],
    "Gifts": ["moonpig", "card factory", "interflora", "funky pigeon", "charity", "donation", "gofundme", "justgiving"],
    "Pets": ["pets at home", "vet", "vets", "petplan", "zooplus", "tails.com", "jollyes"],
}

# Characters that can be part of a keyword; anything else ("*", "/", ",") separates words.
_KEPT = re.compile(r"[^a-z0-9&.+/=' -]+")


def _normalise(text: str | None) -> str:
    text = _KEPT.sub(" ", (text or "").lower().replace("’", "'"))
    return " ".join(text.split())


_PATTERNS: list[tuple[int, re.Pattern[str], str]] = sorted(
    (
        (len(keyword), re.compile(rf"(?<![a-z0-9]){re.escape(keyword)}(?![a-z0-9])"), category)
        for category, keywords in RULES.items()
        for keyword in keywords
    ),
    key=lambda item: -item[0],
)


def merchant_key(description: str | None) -> str:
    """A description reduced to its merchant: "TESCO STORES 2041 LIVERPOOL" -> "tesco stores liverpool"."""
    text = (description or "").lower()
    text = re.sub(r"\d+", " ", text)  # store numbers, dates, card digits
    text = re.sub(r"[^a-z&+.' ]+", " ", text)
    return " ".join(text.split())[:80]


def category_for(description: str | None) -> str | None:
    """The category for a bank description from the keyword rules, or None if none match."""
    text = _normalise(description)
    for _, pattern, category in _PATTERNS:
        if pattern.search(text):
            return category
    return None
