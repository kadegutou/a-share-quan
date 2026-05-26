"""Stock universe: fetch CSI 300 + CSI 500 constituents from AKShare, cached to JSON."""
import json
from pathlib import Path

_CACHE_PATH = Path(__file__).resolve().parent / "universe_cache.json"


def _fetch_index_stocks(code: str, label: str) -> list[dict]:
    """Fetch constituent stocks for a given index code."""
    import akshare as ak
    try:
        df = ak.index_stock_cons(symbol=code)
        stocks = []
        for _, row in df.iterrows():
            stocks.append({
                "code": str(row.iloc[0]).zfill(6),
                "name": str(row.iloc[1]),
            })
        print(f"[Universe] {label} ({code}): {len(stocks)} stocks")
        return stocks
    except Exception as e:
        print(f"[Universe] {label} ({code}) fetch failed: {e}")
        return []


def _guess_sector(code: str, name: str) -> str:
    """Guess industry sector from stock name keywords."""
    for kw, sector in [
        ("银行", "bank"), ("保险", "insurance"), ("证券", "broker"),
        ("酒", "consumer"), ("食品", "consumer"), ("饮料", "consumer"),
        ("乳", "consumer"), ("消费", "consumer"), ("旅游", "consumer"),
        ("电子", "tech"), ("通信", "tech"), ("软件", "tech"),
        ("计算机", "tech"), ("半导体", "tech"), ("芯片", "tech"),
        ("医药", "pharma"), ("生物", "pharma"), ("医疗", "pharma"),
        ("汽车", "auto"), ("地产", "realestate"),
        ("电力", "energy"), ("能源", "energy"), ("石油", "energy"),
        ("煤炭", "energy"), ("石化", "energy"), ("天然气", "energy"),
        ("家电", "appliance"), ("钢铁", "materials"), ("有色", "materials"),
        ("化工", "materials"), ("建材", "materials"), ("水泥", "materials"),
        ("军工", "defense"), ("航空", "defense"), ("船舶", "defense"),
        ("运输", "transport"), ("交通", "transport"), ("物流", "transport"),
        ("港口", "transport"), ("铁路", "transport"), ("高速", "transport"),
        ("传媒", "media"), ("影视", "media"), ("游戏", "media"), ("出版", "media"),
        ("环保", "env"), ("农业", "agriculture"), ("机械", "industrial"),
    ]:
        if kw in name:
            return sector
    return "other"


def build_universe(force: bool = False) -> tuple[list[str], dict[str, str], dict[str, str]]:
    """Build and cache stock universe. Pass force=True to rebuild from API."""
    if not force and _CACHE_PATH.exists():
        with open(_CACHE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        print(f"[Universe] Loaded {len(data['codes'])} stocks from cache")
        return data["codes"], data["names"], data["sectors"]

    all_stocks: dict[str, dict] = {}
    for idx_code, label in [("000300", "CSI 300"), ("000905", "CSI 500")]:
        for s in _fetch_index_stocks(idx_code, label):
            if s["code"] not in all_stocks:
                all_stocks[s["code"]] = s

    codes = sorted(all_stocks.keys())
    names = {c: all_stocks[c]["name"] for c in codes}
    sectors = {c: _guess_sector(c, names[c]) for c in codes}

    _CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump({"codes": codes, "names": names, "sectors": sectors}, f, ensure_ascii=False, indent=1)

    # Show sector distribution
    from collections import Counter
    dist = Counter(sectors.values())
    print(f"[Universe] {len(codes)} stocks cached. Sectors: {dict(dist.most_common(8))}")

    return codes, names, sectors


def get_universe() -> list[str]:
    codes, _, _ = build_universe()
    return codes


def get_name_map() -> dict[str, str]:
    _, names, _ = build_universe()
    return names


def get_sector_map() -> dict[str, str]:
    _, _, sectors = build_universe()
    return sectors


if __name__ == "__main__":
    build_universe(force=True)
