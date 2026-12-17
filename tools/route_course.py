"""离线路线抽样与有序到点计分。仅接收已核验的可达关系和进入事件。"""
from dataclasses import dataclass
from itertools import combinations, permutations, pairwise
from math import comb, dist, isfinite
from random import Random


def _number(v):
    return type(v) in (int, float) and isfinite(v)


def draw_orders(points, links, starts, *, seed, span, count=None):
    """一次抽取同一组点的不同顺序。links 有方向，starts 为从出生区可达的首点。"""
    if type(seed) is not int or not _number(span) or span <= 0:
        raise ValueError("需提供种子和地图水平跨度")
    if any(not isinstance(k, str) or not k.strip() or len(p) != 3
           or not all(map(_number, p)) for k, p in points.items()):
        raise ValueError("检查点无效")
    if len({tuple(p) for p in points.values()}) != len(points):
        raise ValueError("不同检查点不能使用同一坐标")
    ids = sorted(points)
    rng = Random(seed)
    if count is not None and (type(count) is not int or count not in (4, 5)):
        raise ValueError("需四或五个不同检查点")
    links, starts = set(links), set(starts)
    sizes = rng.sample((4, 5), 2) if count is None else [count]
    for size in sizes:
        if size <= len(ids):
            orders = _search(points, ids, links, starts, span, size, rng)
            if orders:
                return orders
    raise ValueError("搜索范围内没有满足长短段、可达性和换序条件的点组")


def _search(points, ids, links, starts, span, count, rng):
    # 小点池遍历组合，大点池限制每轮搜索成本。不能用近距离路线静默替代。
    if comb(len(ids), count) <= 512:
        sets = list(combinations(ids, count))
        rng.shuffle(sets)
    else:
        sets = (tuple(sorted(rng.sample(ids, count))) for _ in range(512))
    for group in sets:
        lengths = {(a, b): dist(points[a][:2], points[b][:2])
                   for a, b in permutations(group, 2) if (a, b) in links}
        orders = []
        for order in permutations(group):
            if order[0] not in starts:
                continue
            legs = [lengths.get(edge, 0) for edge in pairwise(order)]
            if 0 < min(legs) <= .30 * span and max(legs) >= .70 * span:
                orders.append(order)
        if len(orders) >= 2:
            rng.shuffle(orders)
            return orders
    return []


@dataclass(frozen=True)
class Result:
    completed: int
    total: int
    splits_s: tuple[float, ...]
    outcome: str
    charged_s: float

    @property
    def progress(self):
        return self.completed / self.total


def evaluate(order, entries, *, limit_s, end="timeout", extended=False):
    """一次连续尝试。entries 仅含裁判确认的入区事件 (相对秒, 点名)，终止即截断。"""
    order = tuple(order)
    if (not 4 <= len(order) <= (16 if extended else 5) or len(set(order)) != len(order)
            or any(not isinstance(p, str) or not p.strip() for p in order)):
        raise ValueError("检查点数量或名称无效")
    if not _number(limit_s) or limit_s <= 0 or end not in ("timeout", "death", "reset"):
        raise ValueError("时限或终止原因无效")
    splits = []
    last_event = 0.
    for t, point in entries:
        if not _number(t) or t <= last_event:
            raise ValueError("进入事件必须在出发后严格递增")
        if t > limit_s:
            break
        last_event = t
        if point != order[len(splits)]:
            continue
        splits.append(t)
        if len(splits) == len(order):
            return Result(len(order), len(order), tuple(splits), "finish", t)
    return Result(len(splits), len(order), tuple(splits), end, limit_s)
