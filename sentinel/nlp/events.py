"""Rule-based event tagger. Event TYPE comes from regex; direction comes from
FinBERT. Replace with a trained classifier once you've labelled headlines."""
import re

RULES = {
    # automated 13F / fund-holding blurbs: not real news about the company
    "noise": r"marketbeat|\b(position|holdings?|stake|shares)\b.{0,20}\b(increased|decreased|cut|reduced|raised|boosted|trimmed|lifted|lowered|sold|acquired|purchased)\b|\bacquires? new (stake|position)\b|\bsells? [\d,]+ shares\b|\bbuys? [\d,]+ shares\b",
    "deal_ma": r"\b(acquir\w+|acquisition|merger|takeover|buyout|to buy|bid for)\b",
    "contract_partnership": r"\b(contract|partnership|collaborat\w+|agreement|awarded|order from|wins?)\b",
    "guidance": r"\b(guidance|outlook|forecast|raises?|cuts?|lowers?)\b",
    "buyback_dividend": r"\b(buyback|repurchase|dividend)\b",
    "regulatory_legal": r"\b(lawsuit|sued|probe|investigation|fine[sd]?|antitrust|sec charges|recall|ban)\b",
    "management_change": r"\b(ceo|cfo|chair(man)?|director|steps? down|resign\w*|appoint\w*|board)\b",
    "product": r"\b(launch\w*|unveil\w*|approval|fda|new product)\b",
    "dilution": r"\b(offering|share sale|convertible|dilut\w+)\b",
    "layoffs": r"\b(layoffs?|job cuts|restructuring|redundanc\w+)\b",
    "earnings": r"\b(earnings|results|quarterly|eps|revenue)\b",
    "analyst": r"\b(upgrade[sd]?|downgrade[sd]?|price target|initiates?|overweight|underweight)\b",
}
_C = {k: re.compile(v, re.I) for k, v in RULES.items()}


def classify(text: str) -> list:
    return [k for k, rx in _C.items() if rx.search(text)]

BOARD_RED_FLAGS = re.compile(
    r"disagree\w*|resign\w*|terminat\w+|removed|for cause|investigation|misconduct", re.I)