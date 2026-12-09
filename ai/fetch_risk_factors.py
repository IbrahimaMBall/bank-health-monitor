"""
Download each bank's 10-K, extract the Risk Factors section, and split it into paragraphs.
Most banks label it 'Item 1A'. Citigroup, Morgan Stanley and Wells Fargo use an annual-report
layout, so they get a fallback: a plain 'Risk Factors' heading up to a bank-specific end heading.
"""
import hashlib
import re
import time
import warnings
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

HEADERS = {"User-Agent": "Ibrahima Ball ball.ibrah@gmail.com"}
BANKS = {19617: "JPMorgan", 70858: "Bank of America", 831001: "Citigroup",
         72971: "Wells Fargo", 886982: "Goldman Sachs", 895421: "Morgan Stanley",
         927628: "Capital One"}
OUT, RAW = Path("filings"), Path("raw")
OUT.mkdir(exist_ok=True)
RAW.mkdir(exist_ok=True)

SEP = r"[\s.:\-\u2013\u2014]*"
ITEM_1A = re.compile(rf"item\s*1a\.?{SEP}risk\s+factors", re.I)
ITEM_END = re.compile(rf"item\s*1b\.?{SEP}unresolved\s+staff\s+comments|item\s*2\.?{SEP}properties", re.I)
HEADING_RF = re.compile(r"\n\n\s*risk factors\s*\n\n", re.I)
FALLBACK_END = {
    "Citigroup": re.compile(r"\n\n\s*managing global risk\s*\n\n", re.I),
    "Wells Fargo": re.compile(r"\n\n\s*controls and procedures\s*\n\n", re.I),
    "Morgan Stanley": re.compile(r"\n\n\s*(cybersecurity|introduction)\s*\n\n", re.I),
}


def get(url):
    cached = RAW / (hashlib.md5(url.encode()).hexdigest() + ".html")
    if cached.exists():
        return cached.read_text()
    r = requests.get(url, headers=HEADERS, timeout=120)
    r.raise_for_status()
    time.sleep(0.3)
    cached.write_text(r.text)
    return r.text


def find_documents(cik, adsh):
    folder = adsh.replace("-", "")
    soup = BeautifulSoup(get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/{adsh}-index.htm"), "lxml")
    docs = []
    for row in soup.select("table.tableFile tr")[1:]:
        c = row.find_all("td")
        if len(c) >= 4 and c[2].find("a"):
            doc_type = c[3].get_text(strip=True)
            href = c[2].find("a")["href"].replace("/ix?doc=", "")
            if doc_type.startswith(("10-K", "EX-13")) and href.endswith((".htm", ".html")):
                docs.append("https://www.sec.gov" + href)
    return docs


def html_to_text(html):
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style"]):
        tag.decompose()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for tag in soup.find_all(["p", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6"]):
        tag.insert_after("\n\n")
    text = soup.get_text(" ").replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\s*\n\s*\n\s*", "\n\n", text)


def longest_between(text, start_re, end_re):
    best = ""
    for m in start_re.finditer(text):
        e = end_re.search(text, m.end())
        if e and len(text[m.end():e.start()]) > len(best):
            best = text[m.end():e.start()]
    return best


def last_full_section(text, start_re, end_re, min_len=20_000):
    """Latest start heading whose span to the next end heading is a full-length section."""
    best = ""
    for m in start_re.finditer(text):
        e = end_re.search(text, m.end())
        if e and len(text[m.end():e.start()]) >= min_len:
            best = text[m.end():e.start()]
    return best


def extract_risk_factors(text, bank):
    section = last_full_section(text, ITEM_1A, ITEM_END)
    method = "item 1A"
    if len(section) < 20_000 and bank in FALLBACK_END:
        section = last_full_section(text, HEADING_RF, FALLBACK_END[bank])
        method = "fallback heading"
    return section, method


JUNK = re.compile(r"^(table of contents|.*form 10-k\s*\d*|\d+|.*annual report\s*\d*|page \d+|the goldman sachs group, inc\. and subsidiaries|capital one financial corporation.*|wells fargo & company|part i+|risk factors \(continued\)|for (additional )?information.*see.*|[\u2022\u25aa\u25cf\s]+)$", re.I)
ENDS = tuple('.;:)"\u201d')


def split_paragraphs(section):
    rows, heading, pending = [], "", None
    for block in section.split("\n\n"):
        block = re.sub(r"\s+", " ", block).strip()
        if not block or (len(block) < 200 and JUNK.match(block)):
            continue
        if pending is not None:                      # finish a paragraph cut by a page break
            pending += " " + block
            if pending.endswith(ENDS):
                rows.append((heading, pending))
                pending = None
            continue
        if block[0] in "\u2022\u25aa\u25cf\u2013-" and rows:   # bullet: attach to paragraph above
            rows[-1] = (rows[-1][0], rows[-1][1] + " " + block)
            continue
        if len(block) < 200:
            heading = block
        elif block.endswith(ENDS):
            rows.append((heading, block))
        else:
            pending = block
    if pending:
        rows.append((heading, pending))
    return rows


if __name__ == "__main__":
    sub = pd.read_csv("../data/sub_banks_all.csv", dtype=str)
    tenk = sub[sub["form"] == "10-K"].sort_values(["cik", "fy"])
    records = []
    for _, f in tenk.iterrows():
        cik, adsh, fy = int(f["cik"]), f["adsh"], f["fy"]
        bank = BANKS[cik]
        try:
            text = "\n\n".join(html_to_text(get(u)) for u in find_documents(cik, adsh))
            section, method = extract_risk_factors(text, bank)
        except Exception as e:
            print(f"{bank:16} FY{fy}: ERROR {e}")
            continue
        (OUT / f"{bank.replace(' ', '_')}_{fy}.txt").write_text(section)
        paras = split_paragraphs(section)
        for i, (heading, body) in enumerate(paras, 1):
            records.append({"bank": bank, "cik": cik, "fiscal_year": fy, "adsh": adsh,
                            "para_num": i, "heading": heading, "text": body,
                            "n_words": len(body.split()), "method": method})
        flag = "  <-- CHECK" if len(paras) < 40 else ""
        print(f"{bank:16} FY{fy}: {len(section):>8,} chars, {len(paras):>4} paragraphs ({method}){flag}")
    pd.DataFrame(records).to_csv("paragraphs.csv", index=False)
    print(f"\nDone: {len(records):,} paragraphs")
