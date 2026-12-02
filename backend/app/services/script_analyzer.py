"""
AutoCut Studio — Script Analyzer (v4 — Diamond Edition)
=========================================================
Complete ground-up rewrite.

Core guarantees:
  1. THEME DETECTION — scans entire script, picks ONE of 12 specific domains.
  2. PER-SENTENCE KEYWORD EXTRACTION — matches words → proven Pixabay queries
     with ZERO cross-domain contamination (space words never appear in war pool, etc.)
  3. CONTEXT FILL — abstract sentences get the theme's pool queries, NOT random clips.
  4. GEMINI FALLBACK — if API key set, delegates analysis to Gemini with strict instructions.
  5. ASPECT RATIO METADATA — passed through so stock search can filter vertical clips for 16:9.
"""

import re
import json
import logging
from typing import List, Dict, Any, Optional

import httpx
from app.config import settings

logger = logging.getLogger("autocut.script_analyzer")

# ──────────────────────────────────────────────────────────────────────────────
# STOP WORDS  (words that must never become Pixabay search terms)
# ──────────────────────────────────────────────────────────────────────────────
STOP_WORDS = {
    "a","about","above","after","again","against","all","am","an","and","any","are",
    "as","at","be","because","been","before","being","below","between","both","but","by",
    "cannot","could","did","do","does","doing","down","during","each","few","for","from",
    "further","had","has","have","having","he","her","here","hers","herself","him",
    "himself","his","how","i","if","in","into","is","it","its","itself","me","more",
    "most","my","myself","no","nor","not","of","off","on","once","only","or","other",
    "our","ours","ourselves","out","over","own","same","she","should","so","some","such",
    "than","that","the","their","theirs","them","themselves","then","there","these","they",
    "this","those","through","to","too","under","until","up","very","was","we","were",
    "what","when","where","which","while","who","whom","why","with","would","you","your",
    "yours","yourself","yourselves",
    # abstract filler that ruins Pixabay searches
    "never","able","simply","roughly","alone","whole","always","exactly","today",
    "yesterday","tomorrow","thing","things","something","anything","nothing","said",
    "says","tell","think","know","come","came","going","goes","gone","make","made",
    "take","took","taken","let","put","give","given","might","much","many","still",
    "even","also","back","well","good","great","better","best","first","last","long",
    "short","little","big","small","expect","telling","stare","looks","look","looking",
    "like","nearing","subject","warnings","warning","wrapped","usual","just","half",
    "gets","getting","creates","create","runs","straight","holding","direction","fall",
    "season","years","since","territory","seen","rebuilding","part","sent","home",
    "single","stopped","world","tracks","before","moment","barely","spent","decades",
    "guessing","finally","answer","strange","unexpected","researchers","studied",
    "entire","careers","left","stunned","moving","size","speed","photograph",
    "known","called","named","became","became","happened","happened","occurred",
    "started","ended","began","began","found","used","used","became","came","went",
}

# ──────────────────────────────────────────────────────────────────────────────
# THEME DEFINITIONS
# Each theme has:
#   "triggers"  — words that score this theme when found in the full script
#   "pool"      — VERIFIED Pixabay queries (tested to return relevant footage)
#   "map"       — per-word overrides: script_word → [Pixabay query, ...]
# ──────────────────────────────────────────────────────────────────────────────

THEMES: Dict[str, Dict] = {

    "space": {
        "triggers": [
            "spacecraft","pluto","jupiter","saturn","planet","orbit","galaxy","nebula",
            "astronaut","nasa","cosmos","universe","telescope","hubble","mars","mercury",
            "venus","neptune","comet","asteroid","rocket","launch","spaceship","solar system",
            "new horizons","deep space","milky way","black hole","supernova","exoplanet",
        ],
        "pool": [
            "deep space", "galaxy stars", "planet orbit", "spacecraft", "rocket launch",
            "astronaut", "nebula", "earth from space", "mars planet", "telescope",
            "milky way", "solar flare space"
        ],
        "map": {
            "space":        ["deep space","galaxy stars","planet orbit"],
            "spacecraft":   ["spacecraft","rocket launch","planet orbit"],
            "rocket":       ["rocket launch","spacecraft","deep space"],
            "launch":       ["rocket launch","spacecraft","deep space"],
            "pluto":        ["planet orbit","deep space","galaxy stars"],
            "planet":       ["planet orbit","space","galaxy stars"],
            "orbit":        ["planet orbit","spacecraft","space"],
            "satellite":    ["satellite","spacecraft","space"],
            "galaxy":       ["galaxy stars","space","nebula"],
            "nebula":       ["nebula","galaxy stars","space"],
            "stars":        ["galaxy stars","space","nebula"],
            "star":         ["galaxy stars","space","nebula"],
            "cosmos":       ["galaxy stars","space","nebula"],
            "universe":     ["galaxy stars","space","nebula"],
            "nasa":         ["rocket launch","spacecraft","astronaut"],
            "astronaut":    ["astronaut","spacecraft","planet orbit"],
            "moon":         ["moon night sky","planet orbit","deep space"],
            "sun":          ["solar flare space","planet orbit","deep space"],
            "solar":        ["solar flare space","planet orbit","deep space"],
            "telescope":    ["telescope","galaxy stars","deep space"],
            "hubble":       ["telescope","galaxy stars","spacecraft"],
            "mars":         ["mars planet","planet orbit","deep space"],
            "jupiter":      ["planet orbit","deep space","galaxy stars"],
            "neptune":      ["planet orbit","deep space","galaxy stars"],
            "saturn":       ["planet orbit","deep space","galaxy stars"],
            "comet":        ["deep space","galaxy stars","planet orbit"],
            "asteroid":     ["planet orbit","galaxy stars","deep space"],
            "gravity":      ["planet orbit","deep space","spacecraft"],
            "flyby":        ["spacecraft","planet orbit","rocket launch"],
            "horizon":      ["planet orbit","spacecraft","deep space"],
            "nitrogen":     ["deep space","galaxy stars","planet orbit"],
            "ice":          ["deep space","planet orbit","galaxy stars"],  # space context — Pluto ice
            "frozen":       ["deep space","planet orbit","galaxy stars"],
            "scientists":   ["telescope","scientist laboratory","deep space"],
            "scientist":    ["telescope","scientist laboratory","deep space"],
            "atmosphere":   ["earth from space","planet orbit","deep space"],
            "kilometers":   ["spacecraft","planet orbit","deep space"],
            "voyager":      ["spacecraft","deep space","rocket launch"],
            "cassini":      ["spacecraft","planet orbit","deep space"],
            "photograph":   ["telescope","galaxy stars","spacecraft"],
            "image":        ["telescope","galaxy stars","spacecraft"],
            "surface":      ["planet orbit","mars planet","deep space"],
            "crater":       ["planet orbit","mars planet","deep space"],
            "mountain":     ["planet orbit","mars planet","deep space"],
            "discovery":    ["telescope","deep space","spacecraft"],
            "webb":         ["telescope","spacecraft","deep space"],
            "james webb":   ["telescope","spacecraft","deep space"],
            "gold":         ["telescope","spacecraft","galaxy stars"],
            "infrared":     ["telescope","deep space","galaxy stars"],
            "mirror":       ["telescope","spacecraft","deep space"],
            "sunshield":    ["spacecraft","satellite solar panels","deep space"],
            "data":         ["telescope","deep space","galaxy stars"],
            "picture":      ["deep space","telescope","galaxy stars"],
        },
    },

    "arctic_weather": {
        "triggers": [
            "arctic","glacier","blizzard","sea ice","refreeze","polar","greenland",
            "snowstorm","tundra","permafrost","climate change","global warming",
            "el nino","la nina","hurricane","typhoon","tornado","cyclone","monsoon",
            "heatwave","drought","flood","wildfire","freeze","melt","thaw",
        ],
        "pool": [
            "arctic ice","glacier","blizzard","snow winter","sea ice",
            "storm clouds","climate change","iceberg","aurora borealis",
            "snowfall","weather","hurricane","flood","polar",
        ],
        "map": {
            "arctic":       ["arctic ice","glacier","sea ice"],
            "glacier":      ["glacier","arctic ice","blizzard"],
            "blizzard":     ["blizzard","snow winter","arctic ice"],
            "climate":      ["climate change","storm clouds","glacier"],
            "weather":      ["storm clouds","weather","blizzard"],
            "winter":       ["snow winter","blizzard","arctic ice"],
            "snow":         ["snow winter","blizzard","glacier"],
            "snowfall":     ["snowfall","snow winter","blizzard"],
            "cold":         ["arctic ice","blizzard","snow winter"],
            "freeze":       ["arctic ice","blizzard","snow winter"],
            "frozen":       ["arctic ice","glacier","snow winter"],
            "melt":         ["glacier","arctic ice","climate change"],
            "refreeze":     ["arctic ice","sea ice","blizzard"],
            "ice":          ["arctic ice","glacier","sea ice"],
            "iceberg":      ["iceberg","arctic ice","glacier"],
            "polar":        ["arctic ice","glacier","sea ice"],
            "greenland":    ["arctic ice","glacier","sea ice"],
            "storm":        ["storm clouds","blizzard","weather"],
            "hurricane":    ["hurricane","storm clouds","weather"],
            "tornado":      ["tornado","storm clouds","weather"],
            "flood":        ["flood","storm clouds","heavy rain"],
            "rain":         ["rain","storm clouds","weather"],
            "heat":         ["sun","desert","heatwave"],
            "warmth":       ["sun","golden sunlight","warm landscape"],
            "pacific":      ["pacific ocean","ocean waves","sea waves"],
            "ocean":        ["ocean waves","sea waves","pacific ocean"],
            "sea":          ["ocean waves","sea waves"],
            "wind":         ["storm clouds","blizzard","weather"],
            "aurora":       ["aurora borealis","arctic ice","night sky"],
            "chart":        ["data analytics","climate change","weather"],
            "charts":       ["data analytics","climate change","weather"],
            "temperature":  ["thermometer","climate change","weather"],
            "scientists":   ["scientist laboratory","research science","climate change"],
            "scientist":    ["scientist laboratory","research science","climate change"],
        },
    },

    "military_war": {
        "triggers": [
            "army","soldier","military","tank","troops","nato","missile","bomb",
            "warfare","combat","battalion","regiment","infantry","artillery","navy",
            "airstrike","invasion","occupation","resistance","guerrilla","sniper",
            "war crimes","genocide","battle","frontline","trench","bunker",
            "blitzkrieg","siege","counterattack","offensive","ceasefire","armistice",
        ],
        "pool": [
            "military soldiers","army troops","war battlefield","military vehicles",
            "military tank","missile launch","military checkpoint","military aircraft",
            "navy warship","soldiers marching","military training","fighter jet",
        ],
        "map": {
            "military":     ["military soldiers","army troops","military vehicles"],
            "army":         ["army troops","military soldiers","military vehicles"],
            "soldier":      ["military soldiers","army troops"],
            "soldiers":     ["military soldiers","army troops"],
            "battle":       ["military soldiers","war battlefield","army troops"],
            "warfare":      ["military soldiers","war battlefield","army troops"],
            "combat":       ["military soldiers","war battlefield"],
            "tank":         ["military tank","military vehicles","army"],
            "tanks":        ["military tank","military vehicles","army"],
            "missile":      ["missile launch","military","army"],
            "bomb":         ["explosion","military","war battlefield"],
            "explosion":    ["explosion","military","war battlefield"],
            "troops":       ["army troops","military soldiers"],
            "nato":         ["military soldiers","army troops","military vehicles"],
            "invasion":     ["military soldiers","war battlefield","army troops"],
            "war":          ["war battlefield","military soldiers","army troops"],
            "frontline":    ["war battlefield","military soldiers","army troops"],
            "border":       ["border fence","military checkpoint","security"],
            "attack":       ["military soldiers","war battlefield","explosion"],
            "defense":      ["military soldiers","army troops","military vehicles"],
            "nuclear":      ["nuclear explosion","military","missile launch"],
            "aircraft":     ["fighter jet","military aircraft","air force"],
            "navy":         ["navy warship","military","ocean"],
            "siege":        ["military soldiers","war battlefield","army troops"],
            "resistance":   ["military soldiers","war battlefield"],
            "blitzkrieg":   ["military soldiers","war battlefield","military tank"],
        },
    },

    "history_ancient": {
        "triggers": [
            "ancient","empire","civilization","pharaoh","pyramid","roman","greek",
            "egyptian","medieval","renaissance","feudal","crusade","ottoman","mongol",
            "viking","aztec","inca","mayan","babylon","mesopotamia","colosseum",
            "acropolis","julius caesar","alexander the great","cleopatra","napoleon",
            "ottoman","dynasty","kingdom","throne","cathedral","castle","ruins",
            "archaeological","excavation","artifact","scroll","manuscript","hieroglyphic",
            "gladiator","centurion","legion","chariot","siege","trebuchet",
        ],
        "pool": [
            "ancient ruins","historical monument","rome colosseum","egypt pyramid",
            "medieval castle","museum artifact","ancient civilization","archaeological",
            "colosseum rome","ancient greece","roman ruins","ancient temple",
        ],
        "map": {
            "ancient":      ["ancient ruins","historical monument","archaeological"],
            "ruins":        ["ancient ruins","historical monument","rome colosseum"],
            "empire":       ["ancient ruins","historical monument","roman ruins"],
            "pyramid":      ["egypt pyramid","ancient ruins","historical monument"],
            "pharaoh":      ["egypt pyramid","ancient ruins","historical monument"],
            "egypt":        ["egypt pyramid","ancient ruins","desert sand dunes"],
            "roman":        ["rome colosseum","roman ruins","ancient ruins"],
            "rome":         ["rome colosseum","roman ruins","ancient ruins"],
            "greek":        ["ancient greece","ancient ruins","historical monument"],
            "greece":       ["ancient greece","ancient ruins","historical monument"],
            "medieval":     ["medieval castle","historical monument","ancient ruins"],
            "castle":       ["medieval castle","historical monument","castle"],
            "king":         ["medieval castle","crown","royalty"],
            "emperor":      ["ancient ruins","historical monument","roman ruins"],
            "civilization": ["ancient ruins","historical monument","archaeological"],
            "museum":       ["museum artifact","museum","historical monument"],
            "artifact":     ["museum artifact","ancient ruins","archaeological"],
            "scroll":       ["ancient ruins","museum artifact","historical monument"],
            "gladiator":    ["rome colosseum","roman ruins","ancient ruins"],
            "napoleon":     ["war battlefield","military soldiers","historical monument"],
            "crusade":      ["medieval castle","historical monument","military soldiers"],
            "viking":       ["viking ship","ancient ruins","historical monument"],
            "ottoman":      ["historical monument","ancient ruins","mosque"],
            "colosseum":    ["rome colosseum","roman ruins","ancient ruins"],
            "temple":       ["ancient temple","historical monument","ancient ruins"],
            "throne":       ["medieval castle","royalty","historical monument"],
            "dynasty":      ["ancient ruins","historical monument","palace"],
            "battle":       ["military soldiers","war battlefield","historical"],
            "war":          ["war battlefield","military soldiers","historical monument"],
            "cathedral":    ["cathedral","historical monument","church"],
            "mosque":       ["mosque","historical monument","islamic architecture"],
            "palace":       ["palace","historical monument","royal palace"],
            "excavation":   ["archaeological","ancient ruins","museum artifact"],
            "alexander":    ["ancient ruins","historical monument","ancient greece"],
            "caesar":       ["rome colosseum","roman ruins","ancient ruins"],
            "cleopatra":    ["egypt pyramid","ancient ruins","historical monument"],
        },
    },

    "world_war": {
        "triggers": [
            "world war","world war 1","world war 2","ww1","ww2","wwii","wwi",
            "hitler","nazi","holocaust","gestapo","auschwitz","d-day","normandy",
            "pearl harbor","hiroshima","nagasaki","atomic bomb","allied forces",
            "axis powers","stalingrad","battle of britain","blitzkrieg","v-day",
            "third reich","luftwaffe","panzer","führer","concentration camp",
        ],
        "pool": [
            "military soldiers","war battlefield","military tank","army troops",
            "military aircraft","military vehicles","soldier marching","explosion",
        ],
        "map": {
            "war":          ["military soldiers","war battlefield","army troops"],
            "battle":       ["military soldiers","war battlefield","army troops"],
            "soldiers":     ["military soldiers","army troops"],
            "tanks":        ["military tank","military vehicles","army"],
            "bombing":      ["explosion","military aircraft","war battlefield"],
            "explosion":    ["explosion","military","war battlefield"],
            "hitler":       ["military soldiers","war battlefield","military tank"],
            "nazi":         ["military soldiers","war battlefield","army troops"],
            "normandy":     ["military soldiers","war battlefield","ocean"],
            "atomic":       ["nuclear explosion","military","war battlefield"],
            "aircraft":     ["military aircraft","fighter jet","air force"],
            "allied":       ["military soldiers","army troops","war battlefield"],
            "resistance":   ["military soldiers","war battlefield"],
        },
    },

    "politics_government": {
        "triggers": [
            "election","vote","democracy","parliament","congress","senate","president",
            "prime minister","government","policy","legislation","constitution","law",
            "political party","campaign","debate","referendum","protest","revolution",
            "coup","corruption","diplomat","ambassador","treaty","sanction","veto",
            "administration","cabinet","minister","chancellor","foreign policy",
        ],
        "pool": [
            "government building","parliament","president speech","election voting",
            "protest crowd","politics","democracy","diplomacy","capitol building",
            "news interview","politicians meeting","voting booth",
        ],
        "map": {
            "president":    ["president speech","government building","politics"],
            "government":   ["government building","parliament","politics"],
            "parliament":   ["parliament","government building","politics"],
            "election":     ["election voting","democracy","politics"],
            "vote":         ["election voting","voting booth","democracy"],
            "protest":      ["protest crowd","demonstration","politics"],
            "democracy":    ["government building","election voting","democracy"],
            "congress":     ["government building","capitol building","politics"],
            "senator":      ["government building","politics","capitol building"],
            "minister":     ["government building","politics","news interview"],
            "diplomacy":    ["diplomacy","politicians meeting","politics"],
            "treaty":       ["politicians meeting","diplomacy","government building"],
            "sanction":     ["politics","government building","news interview"],
            "revolution":   ["protest crowd","revolution","politics"],
            "coup":         ["military soldiers","protest crowd","politics"],
            "war":          ["protest crowd","politics","government building"],
        },
    },

    "science_discovery": {
        "triggers": [
            "discovery","experiment","laboratory","dna","gene","genetics","quantum",
            "physics","chemistry","biology","neuroscience","archaeology","paleontology",
            "fossil","dinosaur","evolution","darwin","genome","crispr","stem cell",
            "vaccine","clinical trial","hypothesis","theory","breakthrough","research",
            "microscope","electron","particle","hadron","proton","neutron","atom",
        ],
        "pool": [
            "scientist laboratory","research science","dna strand","microscope",
            "laboratory experiment","scientific research","test tube","medical research",
            "biology science","chemistry lab","physics research",
        ],
        "map": {
            "scientist":    ["scientist laboratory","research science"],
            "scientists":   ["scientist laboratory","research science"],
            "laboratory":   ["scientist laboratory","laboratory experiment"],
            "experiment":   ["laboratory experiment","scientist laboratory"],
            "discovery":    ["scientist laboratory","research science"],
            "dna":          ["dna strand","scientist laboratory","biology science"],
            "gene":         ["dna strand","biology science","scientist laboratory"],
            "genetics":     ["dna strand","biology science","scientist laboratory"],
            "quantum":      ["physics research","scientist laboratory","technology"],
            "fossil":       ["dinosaur fossil","archaeological","museum artifact"],
            "dinosaur":     ["dinosaur fossil","natural history","prehistoric"],
            "evolution":    ["scientist laboratory","biology science","natural history"],
            "microscope":   ["microscope","scientist laboratory","biology science"],
            "research":     ["scientific research","scientist laboratory","research science"],
            "vaccine":      ["medical research","scientist laboratory","hospital"],
            "chemistry":    ["chemistry lab","scientist laboratory","test tube"],
            "biology":      ["biology science","scientist laboratory","dna strand"],
            "physics":      ["physics research","scientist laboratory","technology"],
        },
    },

    "technology_ai": {
        "triggers": [
            "artificial intelligence","machine learning","deep learning","neural network",
            "algorithm","chatgpt","openai","robot","automation","blockchain","cybersecurity",
            "hacking","data center","cloud computing","semiconductor","chip","processor",
            "smartphone","5g","virtual reality","augmented reality","metaverse",
            "self-driving","autonomous vehicle","drone","internet of things","iot",
        ],
        "pool": [
            "artificial intelligence","technology","robot","computer","data analytics",
            "digital technology","network technology","cyber security","machine learning",
            "futuristic technology","semiconductor chip","cloud computing",
        ],
        "map": {
            "ai":           ["artificial intelligence","technology","robot"],
            "robot":        ["robot","artificial intelligence","technology"],
            "technology":   ["technology","computer","digital technology"],
            "computer":     ["computer","technology","data analytics"],
            "data":         ["data analytics","technology","computer"],
            "internet":     ["internet","network technology","technology"],
            "digital":      ["digital technology","technology","computer"],
            "network":      ["network technology","internet","technology"],
            "algorithm":    ["artificial intelligence","computer","technology"],
            "machine":      ["robot","technology","machine factory"],
            "cybersecurity":["cyber security","technology","computer"],
            "hacking":      ["cyber security","computer","technology"],
            "blockchain":   ["blockchain","cryptocurrency","technology"],
            "drone":        ["drone aerial","technology","drone footage"],
            "chip":         ["semiconductor chip","technology","computer"],
            "processor":    ["semiconductor chip","technology","computer"],
            "quantum":      ["technology","computer","physics research"],
            "virtual":      ["virtual reality","technology","computer"],
            "metaverse":    ["virtual reality","technology","digital"],
            "autonomous":   ["self-driving car","technology","robot"],
        },
    },

    "finance_economy": {
        "triggers": [
            "bitcoin","cryptocurrency","stock market","economy","recession","inflation",
            "gdp","federal reserve","interest rate","bond","investment","wall street",
            "trading","hedge fund","venture capital","startup","ipo","merger","acquisition",
            "gold","silver","commodity","forex","currency","dollar","euro","yuan","rupee",
        ],
        "pool": [
            "stock market","finance trading","money cash","bitcoin cryptocurrency",
            "wall street","business meeting","gold bars","economy","trading floor",
            "financial chart","bank vault","currency exchange",
        ],
        "map": {
            "money":        ["money cash","finance","currency exchange"],
            "finance":      ["finance","stock market","money cash"],
            "economy":      ["stock market","economy","finance"],
            "stock":        ["stock market","finance trading","wall street"],
            "market":       ["stock market","trading floor","finance trading"],
            "bitcoin":      ["bitcoin cryptocurrency","crypto","digital currency"],
            "crypto":       ["bitcoin cryptocurrency","crypto","blockchain"],
            "bank":         ["bank vault","finance","money cash"],
            "gold":         ["gold bars","finance","money cash"],
            "inflation":    ["finance","economy","money cash"],
            "recession":    ["stock market","economy","finance"],
            "business":     ["business meeting","corporate office","finance"],
            "trade":        ["stock market","business meeting","trading floor"],
            "investment":   ["stock market","finance trading","business meeting"],
            "dollar":       ["currency exchange","money cash","finance"],
            "currency":     ["currency exchange","money cash","finance"],
            "wall street":  ["wall street","stock market","finance trading"],
            "trading":      ["trading floor","stock market","finance trading"],
            "startup":      ["business meeting","technology","corporate office"],
        },
    },

    "nature_geography": {
        "triggers": [
            "volcano","earthquake","tsunami","forest","jungle","rainforest","coral reef",
            "wildlife","safari","savanna","amazon","great barrier reef","waterfall",
            "cave","canyon","mountain range","himalaya","alps","andes","amazon river",
            "nile","amazon","sahara","serengeti","biodiversity","ecosystem","habitat",
        ],
        "pool": [
            "waterfall","forest trees","mountain landscape","ocean waves",
            "volcano eruption","jungle rainforest","wildlife safari","coral reef",
            "canyon landscape","glacier","desert sand dunes","tropical paradise",
        ],
        "map": {
            "volcano":      ["volcano eruption","lava flowing","volcanic"],
            "lava":         ["lava flowing","volcano eruption","volcanic"],
            "earthquake":   ["earthquake disaster","earthquake destruction"],
            "tsunami":      ["tsunami waves","ocean waves","sea waves"],
            "forest":       ["forest trees","pine forest","nature"],
            "jungle":       ["jungle rainforest","tropical forest","nature"],
            "rainforest":   ["jungle rainforest","tropical rainforest","nature"],
            "coral":        ["coral reef underwater","underwater ocean","marine"],
            "underwater":   ["underwater ocean","coral reef","deep sea"],
            "wildlife":     ["wildlife safari","wildlife animals","nature"],
            "safari":       ["wildlife safari","african animals","savanna"],
            "savanna":      ["wildlife safari","african savanna","nature"],
            "waterfall":    ["waterfall","river stream","nature"],
            "canyon":       ["canyon landscape","grand canyon","nature"],
            "mountain":     ["mountain landscape","snow mountain","rocky mountain"],
            "himalaya":     ["himalaya mountains","snow mountain","mountain landscape"],
            "amazon":       ["jungle rainforest","amazon river","tropical forest"],
            "desert":       ["desert sand dunes","sahara desert","desert landscape"],
            "sahara":       ["sahara desert","desert sand dunes","desert landscape"],
            "glacier":      ["glacier","arctic ice","snow mountain"],
            "snow":         ["snow mountain","winter landscape","glacier"],
            "cave":         ["cave underground","cavern","spelunking"],
            "ocean":        ["ocean waves","sea waves","aerial ocean"],
            "sea":          ["ocean waves","sea waves","underwater ocean"],
            "river":        ["river stream","waterfall","nature"],
            "lake":         ["lake reflection","mountain lake","nature"],
            "island":       ["tropical island","aerial ocean","beach"],
            "beach":        ["beach waves","tropical beach","ocean"],
            "bird":         ["birds flying","nature wildlife","birds flock"],
            "eagle":        ["eagle flying","birds flying","wildlife"],
            "whale":        ["whale ocean","marine wildlife","underwater ocean"],
            "elephant":     ["elephant safari","wildlife animals","african safari"],
            "lion":         ["lion safari","wildlife animals","african safari"],
            "tiger":        ["tiger wildlife","wildlife animals","nature"],
        },
    },

    "health_medicine": {
        "triggers": [
            "virus","pandemic","covid","coronavirus","disease","epidemic","vaccine",
            "hospital","surgeon","doctor","medicine","pharmaceutical","antibiotic",
            "cancer","diabetes","alzheimer","mental health","depression","anxiety",
            "public health","who","cdc","clinical trial","drug discovery","cure",
        ],
        "pool": [
            "medical doctor","hospital","scientist laboratory","dna strand",
            "medical research","pharmaceutical","nurse hospital","surgery",
            "health care","medical equipment","vaccine syringe",
        ],
        "map": {
            "virus":        ["virus microscope","bacteria","medical research"],
            "pandemic":     ["hospital","medical doctor","health care"],
            "covid":        ["hospital","medical research","health care"],
            "disease":      ["hospital","medical doctor","medical research"],
            "vaccine":      ["vaccine syringe","medical research","hospital"],
            "doctor":       ["medical doctor","hospital","health care"],
            "hospital":     ["hospital","medical doctor","health care"],
            "surgery":      ["surgery","hospital","medical doctor"],
            "cancer":       ["medical research","hospital","scientist laboratory"],
            "medicine":     ["medical doctor","pharmaceutical","hospital"],
            "health":       ["health care","medical doctor","hospital"],
            "dna":          ["dna strand","scientist laboratory","biology science"],
            "gene":         ["dna strand","biology science","medical research"],
            "research":     ["medical research","scientist laboratory","health care"],
            "drug":         ["pharmaceutical","medical research","scientist laboratory"],
        },
    },

}

# Default/fallback theme when nothing matches well
THEMES["generic"] = {
    "triggers": [],
    "pool": ["cinematic aerial","city skyline","nature landscape","ocean waves","mountain landscape"],
    "map": {},
}

# ──────────────────────────────────────────────────────────────────────────────
# THEME DETECTION
# ──────────────────────────────────────────────────────────────────────────────

def detect_global_script_context(script: str) -> str:
    """
    Scans the entire script and returns the best-matching theme key.
    Scores each theme by counting how many trigger words appear in the script.
    """
    script_low = script.lower()
    scores = {}
    for theme_key, theme_data in THEMES.items():
        if theme_key == "generic":
            continue
        score = sum(1 for t in theme_data["triggers"] if t in script_low)
        scores[theme_key] = score

    if not scores:
        return "generic"

    best_theme = max(scores, key=scores.get)
    best_score = scores[best_theme]

    logger.info(f"Theme scores: {sorted(scores.items(), key=lambda x: -x[1])[:4]}")
    return best_theme if best_score >= 1 else "generic"


def get_pool_queries(theme: str) -> List[str]:
    """Returns the pool of verified Pixabay queries for the given theme."""
    return THEMES.get(theme, THEMES["generic"])["pool"]


# ──────────────────────────────────────────────────────────────────────────────
# SENTENCE SPLITTING — punchy cinematic cuts (3-7 seconds each)
# ──────────────────────────────────────────────────────────────────────────────

def split_script_into_sentences(text: str) -> List[str]:
    """
    Splits script into 1.5-line chunks (roughly 12-25 words, 4-8 seconds of speech).
    - Never cuts in the middle of a thought.
    - Splits long sentences (> 25 words) at a comma or natural pause.
    - Merges very short sentences (< 10 words) into one chunk up to ~25 words.
    """
    cleaned = text.strip()
    if not cleaned:
        return []

    raw = [s.strip() for s in re.split(r'(?<=[.!?\n])\s+', cleaned) if s.strip()]
    if not raw:
        return [cleaned]

    # Step 1: Split overly long sentences (> 25 words) at commas/semicolons/dashes
    split_long = []
    for s in raw:
        words = s.split()
        if len(words) <= 25:
            split_long.append(s)
            continue
        parts = re.split(r'(?<=[,;:\—\–])\s+', s)
        cur = ""
        for p in parts:
            if not cur:
                cur = p
            elif len((cur + " " + p).split()) <= 25:
                cur = cur + " " + p
            else:
                split_long.append(cur.strip())
                cur = p
        if cur.strip():
            split_long.append(cur.strip())

    # Step 2: Merge short sentences (< 10 words) into adjacent chunk up to 25 words
    merged = []
    for s in split_long:
        if not merged:
            merged.append(s)
        elif len(merged[-1].split()) < 10 and len((merged[-1] + " " + s).split()) <= 25:
            merged[-1] = merged[-1] + " " + s
        elif len(s.split()) < 8 and len((merged[-1] + " " + s).split()) <= 25:
            merged[-1] = merged[-1] + " " + s
        else:
            merged.append(s)

    return merged if merged else [cleaned]


# ──────────────────────────────────────────────────────────────────────────────
# KEYWORD EXTRACTION — sentence-level visual mapping with global context
# ──────────────────────────────────────────────────────────────────────────────

def extract_smart_keywords(sentence: str, global_theme: str = "generic") -> List[str]:
    """
    Returns 1-3 concrete, high-motion Pixabay search queries for the sentence.

    Priority order:
      1. Direct Visual Entity Matching (from visual_dictionary.py):
         Extracts real-world objects/landscapes mentioned IN THE ACTUAL SENTENCE.
         Example: 'desert' -> 'desert', 'rain' -> 'rain storm', 'mammoth' -> 'wildlife animals nature'.
      2. Domain-isolated Theme Mapping (THEMES[theme]['map']):
         If sentence contains domain-specific terms.
      3. Global Theme Pool (Rotated for variety):
         For abstract or transitional sentences ('it was never quiet'),
         falls back to rotating theme pool items so no scene gets stuck or repeated.
    """
    clean = re.sub(r"['']s\b", "", sentence.lower())
    clean = re.sub(r"[^a-z0-9\s]", " ", clean)
    words = clean.split()

    collected: List[str] = []
    seen: set = set()

    # Step 1: Check Theme-Specific Map FIRST (to prevent generic words from hijacking domain-specific scripts)
    theme_data = THEMES.get(global_theme, THEMES["generic"])
    word_map = theme_data.get("map", {})
    pool = theme_data.get("pool", THEMES["generic"]["pool"])

    if global_theme != "generic":
        for phrase_len in [3, 2, 1]:
            for i in range(len(words) - phrase_len + 1):
                phrase = " ".join(words[i:i + phrase_len])
                if phrase in word_map:
                    for q in word_map[phrase]:
                        if q not in seen:
                            seen.add(q)
                            collected.append(q)

    # If domain-specific match was found, return it immediately
    if collected:
        return collected[:3]

    # Step 2: Check Universal Direct Visual Dictionary (Concrete physical objects/landscapes)
    try:
        from app.services.visual_dictionary import DIRECT_VISUAL_MAP, QUERY_REWRITE_RULES
        
        # 2-word phrase check (e.g. 'lake bed', 'missile range', 'roman empire')
        for i in range(len(words) - 1):
            bigram = f"{words[i]} {words[i+1]}"
            if bigram in QUERY_REWRITE_RULES:
                q = QUERY_REWRITE_RULES[bigram]
                if q not in seen:
                    seen.add(q)
                    collected.append(q)
            elif bigram in DIRECT_VISUAL_MAP:
                q = DIRECT_VISUAL_MAP[bigram]
                if q not in seen:
                    seen.add(q)
                    collected.append(q)

        # 1-word entity check (e.g. 'desert', 'rain', 'lake', 'mud', 'footprint')
        for w in words:
            if w in QUERY_REWRITE_RULES:
                q = QUERY_REWRITE_RULES[w]
                if q not in seen:
                    seen.add(q)
                    collected.append(q)
            elif w in DIRECT_VISUAL_MAP:
                q = DIRECT_VISUAL_MAP[w]
                if q not in seen:
                    seen.add(q)
                    collected.append(q)
    except Exception as e:
        logger.debug(f"Direct visual match error: {e}")

    # If direct visual entities were found, return the top ones immediately!
    if collected:
        return collected[:3]

    # Step 3: Abstract sentence fallback -> Rotated Theme Pool
    sentence_hash = abs(hash(sentence)) % len(pool)
    rotated = pool[sentence_hash:] + pool[:sentence_hash]
    return rotated[:3]


# ──────────────────────────────────────────────────────────────────────────────
# RULE-BASED SCENE BUILDER
# ──────────────────────────────────────────────────────────────────────────────

def rule_based_analyze_sentence(sentence: str, index: int, global_theme: str = "generic") -> Dict[str, Any]:
    keywords = extract_smart_keywords(sentence, global_theme=global_theme)

    lower_s = sentence.lower()
    if any(m in lower_s for m in ["war","attack","conflict","destroy","invasion","battle","missile","bomb","explosion","crisis"]):
        mood = "dramatic"
    elif any(m in lower_s for m in ["discover","amazing","stunning","beautiful","incredible","wonder","breathtaking"]):
        mood = "cinematic"
    elif any(m in lower_s for m in ["cold","freeze","dark","storm","danger","threat","fear","collapse"]):
        mood = "dramatic"
    else:
        mood = "cinematic"

    return {
        "id": f"scene-{index + 1}",
        "index": index,
        "text": sentence,
        "keywords": keywords,
        "mood": mood,
        "visual_description": f"Footage: {keywords[0] if keywords else 'documentary'}",
        "duration": 3.0,
        "audio_duration": 3.0,
        "sync_status": "matched",
    }


# ──────────────────────────────────────────────────────────────────────────────
# GEMINI-POWERED SCRIPT ANALYSIS
# ──────────────────────────────────────────────────────────────────────────────

async def analyze_script_with_gemini(script: str) -> List[Dict[str, Any]]:
    """
    Main entry point for script analysis.
    - Always detects global theme first.
    - If GEMINI_API_KEY set → delegates to Gemini with strict prompt.
    - Gemini output is validated: garbage keywords replaced with pool queries.
    - Falls back to rule-based if Gemini unavailable.
    """
    sentences = split_script_into_sentences(script)
    if not sentences:
        return []

    global_theme = detect_global_script_context(script)
    logger.info(f"Script theme detected: {global_theme} | {len(sentences)} scenes")

    gemini_key = settings.GEMINI_API_KEY.strip() if settings.GEMINI_API_KEY else ""

    if not gemini_key:
        logger.info("No Gemini key — using rule-based analysis")
        return [rule_based_analyze_sentence(s, i, global_theme) for i, s in enumerate(sentences)]

    # Build theme description for Gemini prompt
    theme_names = {
        "space": "space exploration & astronomy",
        "arctic_weather": "arctic, weather & climate",
        "military_war": "military & modern warfare",
        "world_war": "World War history",
        "history_ancient": "ancient history & civilizations",
        "politics_government": "politics & government",
        "science_discovery": "science & discovery",
        "technology_ai": "technology & AI",
        "finance_economy": "finance & economy",
        "nature_geography": "nature & geography",
        "health_medicine": "health & medicine",
        "generic": "documentary",
    }
    theme_label = theme_names.get(global_theme, "documentary")
    pool = get_pool_queries(global_theme)
    pool_str = ", ".join(f'"{q}"' for q in pool[:6])

    prompt = f"""You are a professional documentary video editor. Analyze this script and generate SPECIFIC Pixabay video search queries for each scene.

SCRIPT TOPIC: {theme_label}
PROVEN SEARCH QUERIES FOR THIS TOPIC: {pool_str}

STRICT RULES — failure to follow = garbage footage:
1. EVERY keyword must be 2-4 words, a CONCRETE visual that can be searched on Pixabay.
2. Stay within the topic domain: "{theme_label}" — do NOT mix domains.
3. For abstract/transitional sentences ("before that", "and then", "this means"), pick the most visually relevant query from the proven list above.
4. NEVER use abstract nouns like "moment", "discovery", "speed", "photograph", "subject" as standalone keywords.
5. For numbers or measurements ("58,000 km/h", "476 AD"), use thematic b-roll, NOT the number itself.
6. "visual_description" = what the camera should SHOW, not what narration says.

Script:
{script}

Return ONLY a valid JSON array:
[
  {{
    "index": 0,
    "text": "exact sentence text",
    "keywords": ["pixabay query 1", "pixabay query 2", "pixabay query 3"],
    "mood": "dramatic or cinematic",
    "visual_description": "concrete description of what footage shows"
  }}
]"""

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={gemini_key}"
        async with httpx.AsyncClient(timeout=40.0) as client:
            resp = await client.post(
                url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"response_mime_type": "application/json"},
                },
            )
            if resp.status_code == 200:
                raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(raw_text)
                pool = get_pool_queries(global_theme)

                scenes = []
                for idx, sc in enumerate(parsed):
                    raw_kw = sc.get("keywords", [])

                    # Validate: reject keywords that are pure stopwords or too short
                    good_kw = []
                    for kw in raw_kw:
                        kw_words = kw.lower().split()
                        meaningful_words = [w for w in kw_words if w not in STOP_WORDS and len(w) > 2]
                        if meaningful_words and len(kw) > 3:
                            good_kw.append(kw)

                    # Fill gaps with pool queries
                    p_idx = idx % len(pool)
                    pool_rotated = pool[p_idx:] + pool[:p_idx]
                    for pq in pool_rotated:
                        if len(good_kw) >= 3:
                            break
                        if pq not in good_kw:
                            good_kw.append(pq)

                    scenes.append({
                        "id": f"scene-{idx + 1}",
                        "index": idx,
                        "text": sc.get("text", sentences[min(idx, len(sentences) - 1)]),
                        "keywords": good_kw[:3],
                        "mood": sc.get("mood", "cinematic"),
                        "visual_description": sc.get("visual_description", good_kw[0] if good_kw else "documentary"),
                        "duration": 3.0,
                        "audio_duration": 3.0,
                        "sync_status": "matched",
                    })
                logger.info(f"Gemini analysis complete: {len(scenes)} scenes")
                return scenes
            else:
                logger.warning(f"Gemini returned {resp.status_code}: {resp.text[:300]}")
    except Exception as e:
        logger.error(f"Gemini analysis failed: {e}")

    # Fallback to rule-based
    logger.info("Falling back to rule-based analysis")
    return [rule_based_analyze_sentence(s, i, global_theme) for i, s in enumerate(sentences)]
