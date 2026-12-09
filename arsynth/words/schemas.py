"""Word-problem computation schemas.

A schema is the *math* of a word problem: typed number slots with level-dependent ranges, derived slots,
and an ordered list of steps (python expressions over Fractions). Wording lives in templates (seed templates
here; LLM-drafted ones in templates/*.json). The LLM never sees or produces numbers.

Step expressions may use + - * / and ceil_div(a, b) / floor_div(a, b) / rem(a, b).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Slot:
    kind: str  # int | money | pct | frac | derived
    ranges: dict = field(default_factory=dict)  # level -> (lo, hi) or (lo, hi, step) or list of choices
    expr: str = ""  # for derived slots
    help: str = ""


def I(help: str, **lv) -> Slot:  # noqa: E743
    return Slot("int", {int(k[1:]): v for k, v in lv.items()}, help=help)


def M(help: str, **lv) -> Slot:
    return Slot("money", {int(k[1:]): v for k, v in lv.items()}, help=help)


def P(help: str, **lv) -> Slot:
    return Slot("pct", {int(k[1:]): v for k, v in lv.items()}, help=help)


def FR(help: str, choices) -> Slot:
    return Slot("frac", {1: choices}, help=help)


def D(expr: str, help: str = "") -> Slot:
    return Slot("derived", expr=expr, help=help)


@dataclass(frozen=True)
class Schema:
    id: str
    describe: str
    slots: dict
    steps: list  # (var, expr, label)
    answer: str
    unit: str  # items | money | word:<plural> | plain
    levels: tuple
    shown: tuple  # number slots the wording must contain
    entities: tuple  # entity placeholders the wording may use
    seeds: list
    kinds: dict = field(default_factory=dict)  # var -> count | money | measure (default count)
    asks: str = ""  # what the final question asks for, for the LLM prompt and judge
    literals: tuple = ()  # fixed constants the wording may state literally, e.g. "100" in "per 100 km"
    note: str = ""  # rule added before every question of this type, where wording alone left it open


NICE_PCT = [10, 20, 25, 50, 5, 15, 30, 40, 75]

SCHEMAS: list[Schema] = [
    # ------------------------------------------------------------------------------------- one/two-step
    Schema(
        "combine", "Someone has some items and gets more of the same items.",
        {"a": I("how many they start with", L1=(2, 60)), "b": I("how many more they get", L1=(2, 39))},
        [("total", "a + b", "Total {items}")], "total", "items", (1,), ("a", "b"), ("name", "items"),
        ["{name} has {a} {items}. {name} gets {b} more {items}. How many {items} does {name} have now?",
         "There are {a} {items} in a basket and {name} puts in {b} more. How many {items} are in the basket?"],
        asks="the total number of items now"),
    Schema(
        "take_away", "Someone has some items and gives away, uses, or loses some of them.",
        {"b": I("how many are given away / used", L1=(2, 40)), "left": I("(hidden)", L1=(1, 59)),
         "a": D("b + left", "how many they start with")},
        [("rest", "a - b", "{items} left")], "rest", "items", (1,), ("a", "b"), ("name", "items"),
        ["{name} had {a} {items} and gave {b} of them to a friend. How many {items} does {name} have left?",
         "A {place} had {a} {items}. It sold {b} of them. How many {items} are left?"],
        asks="how many items remain"),
    Schema(
        "groups", "There are several equal groups (containers) with the same number of items in each.",
        {"n": I("number of containers", L1=(2, 9)), "k": I("items in each container", L1=(2, 11))},
        [("total", "n * k", "Total {items}")], "total", "items", (1,), ("n", "k"), ("name", "items", "containers"),
        ["{name} has {n} {containers} with {k} {items} in each. How many {items} is that altogether?",
         "There are {n} {containers}, and each one holds {k} {items}. How many {items} are there in total?"],
        asks="the total number of items"),
    Schema(
        "share", "Items are shared equally among some people (or put equally into containers).",
        {"n": I("number of people", L1=(2, 9)), "each": I("(hidden)", L1=(2, 11)), "total": D("n * each", "items to share")},
        [("per", "total / n", "{items} each")], "per", "items", (1,), ("total", "n"), ("name", "items"),
        ["{name} shares {total} {items} equally among {n} friends. How many {items} does each friend get?",
         "{total} {items} are packed equally into {n} boxes. How many {items} go in each box?"],
        asks="how many items each person (or container) gets"),
    Schema(
        "compare", "Two people have different numbers of the same item; how many more does one have?",
        {"b": I("the smaller amount", L1=(2, 50)), "gap": I("(hidden)", L1=(1, 45)), "a": D("b + gap", "the larger amount")},
        [("diff", "a - b", "Difference")], "diff", "items", (1,), ("a", "b"), ("name", "name2", "items"),
        ["{name} has {a} {items} and {name2} has {b} {items}. How many more {items} does {name} have than {name2}?",
         "{name} collected {a} {items}. {name2} collected {b}. How many fewer {items} did {name2} collect?"],
        asks="how many more items the first person has"),
    Schema(
        "buy_cost", "Someone buys several of the same item at a fixed price each.",
        {"q": I("how many items bought", L1=(2, 9)), "p": M("price of one item", L1=(1, 9, 1))},
        [("cost", "q * p", "Cost")], "cost", "money", (1,), ("q", "p"), ("name", "item", "items"),
        ["{name} buys {q} {items} that cost {p} each. How much does {name} spend?",
         "One {item} costs {p}. How much do {q} {items} cost?"],
        kinds={"cost": "money"}, asks="the total cost"),
    Schema(
        "groups_plus", "Several equal containers of items, plus some extra loose items.",
        {"n": I("number of containers", L1=(2, 9), L2=(3, 40)), "k": I("items per container", L1=(2, 9), L2=(5, 25)),
         "extra": I("extra loose items", L1=(1, 20), L2=(5, 99))},
        [("packed", "n * k", "{items} in the {containers}"), ("total", "packed + extra", "Total {items}")],
        "total", "items", (1, 2), ("n", "k", "extra"), ("name", "items", "containers"),
        ["{name} has {n} {containers} with {k} {items} each and {extra} loose {items}. How many {items} does {name} have in all?",
         "A {place} received {n} {containers} of {items}, each holding {k}, plus {extra} extra {items}. How many {items} did it receive?"],
        asks="the total number of items"),
    Schema(
        "change_due", "Someone buys several of one item and pays with a larger amount; how much change?",
        {"q": I("number of items", L1=(2, 5), L2=(2, 12)), "p": M("price each", L1=(1, 9, 1), L2=("0.25", "15", "0.25")),
         "paid": M("amount handed over", L1=(50, 99, 1), L2=(100, 200, 50))},
        [("cost", "q * p", "Cost of the {items}"), ("change", "paid - cost", "Change")],
        "change", "money", (1, 2), ("q", "p", "paid"), ("name", "items"),
        ["{name} buys {q} {items} at {p} each and pays with {paid}. How much change does {name} get?",
         "{q} {items} cost {p} each. {name} hands the cashier {paid}. How much change should {name} receive?"],
        kinds={"cost": "money", "change": "money"}, asks="the change received"),
    Schema(
        "combine_share_left", "Two piles of items are combined and shared equally; how many are left over?",
        {"a": I("first pile", L1=(5, 50), L2=(20, 400)), "b": I("second pile", L1=(5, 49), L2=(20, 400)),
         "n": I("number of people sharing", L1=(2, 9), L2=(3, 25))},
        [("total", "a + b", "Total {items}"), ("left", "rem(total, n)", "Shared among {n}")],
        "left", "items", (1, 2), ("a", "b", "n"), ("name", "name2", "items"),
        ["{name} has {a} {items} and {name2} has {b}. They put them together and share them equally among {n} people. "
         "How many {items} are left over?",
         "A class collects {a} {items} on Monday and {b} on Tuesday. The {items} are split equally into {n} groups. "
         "How many {items} are left over?"],
        asks="the number of items left over after equal sharing"),
    Schema(
        "sold_restock", "A shop has some stock, sells some, then receives a delivery.",
        {"b": I("number sold", L1=(2, 40), L2=(20, 400)), "c": I("number delivered", L1=(2, 40), L2=(20, 500)),
         "left": I("(hidden)", L1=(1, 30), L2=(10, 400)), "a": D("b + left", "starting stock")},
        [("after", "a - b", "After selling"), ("now", "after + c", "After the delivery")],
        "now", "items", (1, 2), ("a", "b", "c"), ("place", "items"),
        ["A {place} had {a} {items}. It sold {b} and then received {c} more. How many {items} does it have now?",
         "There were {a} {items} on a shelf. Customers took {b}, and then {c} more were added. How many {items} are on the shelf?"],
        asks="the number of items now"),
    Schema(
        "distance_two_legs", "A trip in two parts at two different speeds; total distance.",
        {"s1": I("speed in km/h for part 1", L2=(20, 90), L3=(40, 120)), "t1": I("hours for part 1", L2=(1, 5), L3=(2, 9)),
         "s2": I("speed in km/h for part 2", L2=(10, 90), L3=(30, 110)), "t2": I("hours for part 2", L2=(1, 5), L3=(2, 9))},
        [("d1", "s1 * t1", "First part, in km"), ("d2", "s2 * t2", "Second part, in km"), ("total", "d1 + d2", "Total distance, in km")],
        "total", "word:kilometers", (2, 3), ("s1", "t1", "s2", "t2"), ("name",),
        ["{name} drives at {s1} km/h for {t1} hours and then at {s2} km/h for {t2} hours. How many kilometers does {name} drive in total?",
         "A bus travels for {t1} hours at {s1} km per hour, then {t2} hours at {s2} km per hour. What total distance, in kilometers, does it cover?"],
        asks="the total distance in kilometers"),
    # ---------------------------------------------------------------------------------- three/four-step
    Schema(
        "two_items_change", "Someone buys two kinds of items and pays with one amount; how much change?",
        {"q1": I("count of first item", L2=(2, 6), L3=(2, 12)), "p1": M("price of first item", L2=(1, 9, 1), L3=("0.5", "20", "0.25")),
         "q2": I("count of second item", L2=(2, 6), L3=(2, 12)), "p2": M("price of second item", L2=(1, 9, 1), L3=("0.5", "20", "0.25")),
         "paid": M("amount paid", L2=(100, 100, 1), L3=(200, 500, 50))},
        [("c1", "q1 * p1", "{items}"), ("c2", "q2 * p2", "{items2}"), ("cost", "c1 + c2", "Total cost"),
         ("change", "paid - cost", "Change")],
        "change", "money", (2, 3), ("q1", "p1", "q2", "p2", "paid"), ("name", "items", "items2"),
        ["{name} buys {q1} {items} for {p1} each and {q2} {items2} for {p2} each, paying with {paid}. How much change does {name} get?",
         "At the {place}, {q1} {items} cost {p1} each and {q2} {items2} cost {p2} each. {name} buys them all and pays {paid}. What is the change?"],
        kinds={"c1": "money", "c2": "money", "cost": "money", "change": "money"}, asks="the change"),
    Schema(
        "discount_qty", "An item has a price, there is a percent discount, and someone buys several.",
        {"p": M("original price of one item", L2=(20, 90, 10), L3=(20, 200, 1)), "pct": P("percent off", L2=NICE_PCT[:4], L3=NICE_PCT),
         "q": I("how many are bought", L2=(2, 6), L3=(2, 15))},
        [("off", "p * pct / 100", "Discount on one {item}"), ("sale", "p - off", "Sale price of one {item}"),
         ("cost", "sale * q", "Cost of {q} {items}")],
        "cost", "money", (2, 3), ("p", "pct", "q"), ("name", "item", "items"),
        ["A {item} costs {p}, but today everything is {pct} off. {name} buys {q} {items}. How much does {name} pay?",
         "The {place} sells {items} for {p} each. With a {pct} discount, how much do {q} {items} cost?"],
        kinds={"off": "money", "sale": "money", "cost": "money"}, asks="the total amount paid after the discount"),
    Schema(
        "wage_week", "Someone earns an hourly wage, works some hours a day for some days, then spends some money.",
        {"r": M("pay per hour", L2=(5, 20, 1), L3=("8", "35", "0.5")), "h": I("hours per day", L2=(2, 8), L3=(3, 10)),
         "d": I("days worked", L2=(2, 5), L3=(3, 7)), "s": M("amount spent", L2=(10, 90, 5), L3=(20, 400, 5))},
        [("day_pay", "r * h", "Pay per day"), ("week_pay", "day_pay * d", "Pay for {d} days"), ("left", "week_pay - s", "Money left")],
        "left", "money", (2, 3), ("r", "h", "d", "s"), ("name",),
        ["{name} earns {r} an hour and works {h} hours a day for {d} days. Then {name} spends {s} on groceries. How much money is left?",
         "{name} gets paid {r} per hour, working {h} hours each day for {d} days. After paying {s} in bills, how much does {name} have left?"],
        kinds={"day_pay": "money", "week_pay": "money", "left": "money"}, asks="the money left after spending"),
    Schema(
        "percent_sold_remaining", "A shop has containers of items, sells a percentage of all the items; how many remain?",
        {"n": I("number of containers", L2=(2, 20), L3=(5, 80)), "k": I("items per container", L2=(4, 40), L3=(10, 120)),
         "pct": P("percent sold", L2=NICE_PCT[:4], L3=NICE_PCT + [35, 45, 60, 80])},
        [("total", "n * k", "Total {items}"), ("sold", "total * pct / 100", "{items} sold"), ("left", "total - sold", "{items} left")],
        "left", "items", (2, 3), ("n", "k", "pct"), ("place", "items", "containers"),
        ["A {place} has {n} {containers} of {items} with {k} in each. It sells {pct} of the {items}. How many {items} are left?",
         "There are {n} {containers} holding {k} {items} each. If {pct} of all the {items} are sold, how many remain?"],
        asks="how many items remain"),
    Schema(
        "fraction_spent", "Someone has money, spends a fraction of it, then a fraction of what remains; how much is left?",
        {"f1": FR("first fraction spent", [(1, 2), (1, 3), (1, 4), (1, 5), (2, 5), (3, 4), (2, 3), (1, 6), (3, 8), (1, 8)]),
         "f2": FR("fraction of the remainder spent", [(1, 2), (1, 3), (1, 4), (1, 5), (2, 5), (3, 4), (2, 3)]),
         "unit": I("(hidden)", L3=(1, 250), L4=(10, 400)), "m": D("unit * f1_den * f2_den * 2", "starting money")},
        [("s1", "m * f1", "First spending"), ("r1", "m - s1", "Left after that"), ("s2", "r1 * f2", "Second spending"),
         ("r2", "r1 - s2", "Money left")],
        "r2", "money", (3,), ("m", "f1", "f2"), ("name", "items"),
        ["{name} has {m}. {name} spends {f1} of it on {items} and then {f2} of what is left on lunch. How much money is left?",
         "{name} starts with {m}, uses {f1} of the money for rent, and then spends {f2} of the remaining money on food. How much remains?"],
        kinds={"m": "money", "s1": "money", "r1": "money", "s2": "money", "r2": "money"}, asks="the money left at the end"),
    Schema(
        "ages", "Ages of three people: one is some years older than another, a third is a multiple of the first; total age.",
        {"b": I("the youngest person's age", L2=(2, 15), L3=(3, 45)), "x": I("years older", L2=(1, 9), L3=(2, 30)),
         "k": I("multiplier", L2=(2, 3), L3=(2, 5))},
        [("a", "b + x", "{name}'s age"), ("c", "a * k", "{name2}'s age"), ("total", "a + b + c", "Sum of the three ages")],
        "total", "word:years", (2, 3), ("b", "x", "k"), ("name", "name2", "name3"),
        ["{name} is {x} years older than {name3}, who is {b}. {name2} is {k} times as old as {name}. What is the total of their three ages?",
         "{name3} is {b} years old. {name} is {x} years older than {name3}, and {name2}'s age is {k} times {name}'s age. What do their three ages add up to?"],
        asks="the sum of the three ages"),
    Schema(
        "recipe_packs", "A recipe for some servings needs an amount of an ingredient; scale it and buy whole packs.",
        {"s": I("servings the recipe makes", L2=(2, 6), L3=(2, 8)), "g_per": I("(hidden) grams per serving", L2=(10, 60), L3=(15, 120)),
         "g": D("s * g_per", "grams needed for the recipe"), "t": I("servings wanted", L2=(5, 30), L3=(10, 90)),
         "pack": I("grams per pack", L2=(100, 500), L3=(200, 1000))},
        [("per", "g / s", "Grams per serving"), ("need", "per * t", "Grams for {t} servings"), ("packs", "ceil_div(need, pack)", "Packs")],
        "packs", "word:packs", (2, 3), ("s", "g", "t", "pack"), ("name",),
        ["A recipe for {s} servings uses {g} grams of flour. {name} wants to make {t} servings, and flour comes in {pack}-gram packs. "
         "How many packs must {name} buy?",
         "{name}'s soup recipe needs {g} g of lentils for {s} servings. Lentils are sold in packs of {pack} g. How many packs are needed for {t} servings?"],
        asks="the number of whole packs to buy"),
    Schema(
        "five_people_share", "Three people have amounts related to each other; they pool them and share equally among the three.",
        {"a": I("first person's amount", L3=(5, 250), L4=(50, 900)), "k": I("second has k times the first", L3=(2, 5), L4=(2, 6)),
         "f": I("third has this many fewer than the second", L3=(1, 120), L4=(10, 300))},
        [("b", "a * k", "{name2} has"), ("c", "b - f", "{name3} has"), ("ab", "a + b", "{name} and {name2} together"),
         ("total", "ab + c", "All three together"), ("each", "total / 3", "Each share")],
        "each", "items", (3, 4), ("a", "k", "f"), ("name", "name2", "name3", "items"),
        ["{name} has {a} {items}. {name2} has {k} times as many, and {name3} has {f} fewer than {name2}. They put the {items} "
         "together and share them equally. How many {items} does each person get?",
         "{name} collects {a} {items}, {name2} collects {k} times as many as {name}, and {name3} collects {f} fewer than {name2}. "
         "If the three of them split all the {items} equally, how many does each get?"],
        asks="the number of items each of the three gets"),
    # ------------------------------------------------------------------------------------ five/six-step
    Schema(
        "fuel_trip", "A car trip: fuel used per 100 km, fuel price, tolls, and the cost split among friends.",
        {"dist": I("trip distance in km", L3=(100, 900), L4=(200, 2000)), "use": I("liters per 100 km", L3=(5, 9), L4=(5, 12)),
         "price": M("price per liter", L3=("1", "3", "0.25"), L4=("1.1", "2.9", "0.1")), "toll": M("toll costs", L3=(5, 40, 5), L4=(5, 90, 1)),
         "ppl": I("number of people splitting", L3=(2, 5), L4=(2, 6))},
        [("hund", "dist / 100", "Hundreds of km"), ("liters", "hund * use", "Liters of fuel"), ("fuel", "liters * price", "Fuel cost"),
         ("total", "fuel + toll", "Total cost"), ("each", "total / ppl", "Cost per person")],
        "each", "money", (3, 4), ("dist", "use", "price", "toll", "ppl"), ("name",),
        ["{name} and some friends drive {dist} km. The car uses {use} liters of fuel per 100 km, fuel costs {price} per liter, and tolls "
         "cost {toll}. If {ppl} people split the total cost equally, how much does each pay?",
         "A road trip is {dist} km long. The van burns {use} L per 100 km and fuel is {price} a liter. Tolls add {toll}. "
         "{ppl} friends share the cost evenly. What is each person's share?"],
        kinds={"hund": "measure", "liters": "measure", "fuel": "money", "total": "money", "each": "money"},
        asks="each person's share of the cost", literals=("100",)),
    Schema(
        "savings_weeks", "Someone wants an item with sales tax, already has some money, and saves a fixed amount each week.",
        {"price": M("price before tax", L3=(20, 900, 5), L4=(100, 2000, 10)), "tax": P("sales tax percent", L3=[5, 8, 10, 15, 20], L4=[5, 8, 10, 15, 20]),
         "have": M("money already saved", L3=(5, 200, 1), L4=(10, 500, 10)), "save": M("saved each week", L3=(5, 60, 1), L4=(10, 80, 5))},
        [("t", "price * tax / 100", "Tax"), ("total", "price + t", "Price with tax"), ("need", "total - have", "Still needed"),
         ("weeks", "ceil_div(need, save)", "Weeks of saving")],
        "weeks", "word:weeks", (3,), ("price", "tax", "have", "save"), ("name", "item"),
        ["{name} wants a {item} that costs {price} plus {tax} sales tax. {name} has saved {have} and saves {save} every week. "
         "How many weeks will it take until {name} can buy it?",
         "A {item} is priced at {price}, and {tax} tax is added at the till. {name} already has {have} and puts away {save} each week. "
         "How many weeks must {name} keep saving?"],
        kinds={"t": "money", "total": "money", "need": "money"}, asks="the number of weeks needed"),
    Schema(
        "bus_trip", "A school trip: students and adults ride buses with a fixed capacity, each bus has a fee, and everyone pays entry.",
        {"st": I("number of students", L3=(20, 300), L4=(100, 900)), "ad": I("number of adults", L3=(2, 20), L4=(5, 60)),
         "cap": I("seats per bus", L3=(20, 50), L4=(30, 60)), "bus": M("cost per bus", L3=(50, 300, 10), L4=(100, 900, 10)),
         "entry": M("entry ticket per person", L3=(2, 15, 1), L4=("2.5", "25", "0.5"))},
        [("ppl", "st + ad", "People going"), ("buses", "ceil_div(ppl, cap)", "Buses needed"), ("bus_cost", "buses * bus", "Bus cost"),
         ("tickets", "ppl * entry", "Entry tickets"), ("total", "bus_cost + tickets", "Total cost of the trip")],
        "total", "money", (3, 4), ("st", "ad", "cap", "bus", "entry"), ("place",),
        ["A school takes {st} students and {ad} adults to a museum. Each bus holds {cap} people and costs {bus} to hire. Entry is {entry} per person. "
         "What is the total cost of the trip?",
         "{st} students and {ad} teachers go on a trip. Buses seat {cap} people each and cost {bus} per bus; every person needs a ticket costing {entry}. "
         "How much does the whole trip cost?"],
        kinds={"bus_cost": "money", "tickets": "money", "total": "money"}, asks="the total cost of the trip"),
    Schema(
        "factory_boxes", "A machine makes items per hour for some hours a day over several days; a percent are faulty; good items are boxed.",
        {"rate": I("items per hour", L4=(20, 400), L5=(100, 2000)), "hrs": I("hours per day", L4=(4, 12), L5=(6, 16)),
         "days": I("days", L4=(2, 7), L5=(5, 30)), "bad": P("percent faulty", L4=[2, 4, 5, 10], L5=[1, 2, 3, 4, 5, 6, 8]),
         "box": I("items per box", L4=(6, 48), L5=(12, 144))},
        [("per_day", "rate * hrs", "{items} per day"), ("made", "per_day * days", "{items} made"),
         ("faulty", "made * bad / 100", "Faulty {items}"), ("good", "made - faulty", "Good {items}"),
         ("boxes", "floor_div(good, box)", "Full boxes")],
        "boxes", "word:boxes", (4,), ("rate", "hrs", "days", "bad", "box"), ("items",),
        ["A machine makes {rate} {items} an hour and runs {hrs} hours a day for {days} days. {bad} of the {items} are faulty and thrown away. "
         "The good {items} are packed {box} to a box. How many full boxes are packed?",
         "A workshop produces {rate} {items} per hour, {hrs} hours a day, for {days} days. If {bad} are rejected as faulty and the rest "
         "are packed in boxes of {box}, how many boxes can be completely filled?"],
        asks="the number of completely filled boxes"),
    # ------------------------------------------------------------------------------------ seven+ steps
    Schema(
        "inventory_month", "A shop's stock over a month: deliveries, a percent sold, returns, then shelving.",
        {"start": I("starting stock", L4=(50, 900), L5=(500, 9000)), "k": I("number of deliveries", L4=(2, 6), L5=(3, 12)),
         "n": I("items per delivery", L4=(20, 300), L5=(100, 2000)), "pct": P("percent of stock sold", L4=[20, 25, 40, 50, 60, 75], L5=[15, 20, 35, 45, 55, 65, 80]),
         "ret": I("items returned by customers", L4=(1, 40), L5=(5, 300)), "shelf": I("items per shelf", L4=(10, 60), L5=(20, 150))},
        [("deliv", "k * n", "Delivered"), ("stock", "start + deliv", "Stock after deliveries"), ("sold", "stock * pct / 100", "Sold"),
         ("after", "stock - sold", "Left after sales"), ("final", "after + ret", "After returns"),
         ("shelves", "ceil_div(final, shelf)", "Shelves needed")],
        "shelves", "word:shelves", (4,), ("start", "k", "n", "pct", "ret", "shelf"), ("place", "items"),
        ["A {place} starts the month with {start} {items}. It gets {k} deliveries of {n} {items} each, then sells {pct} of all its stock. "
         "Customers return {ret} {items}. Each shelf holds {shelf} {items}. How many shelves are needed for the {items} that are left?",
         "At the start of the month a {place} has {start} {items}. {k} deliveries arrive, each with {n} {items}. It sells {pct} of the "
         "{items} it has, and {ret} are brought back. If a shelf fits {shelf} {items}, how many shelves does the shop need?"],
        asks="the number of shelves needed"),
    Schema(
        "overtime_pay", "Weekly pay with overtime at time-and-a-half, a percent deduction, and a percent of the rest saved.",
        {"r": M("hourly rate", L4=("10", "40", "0.5"), L5=("12", "60", "0.5")), "reg": I("regular hours", L4=(20, 40), L5=(30, 40)),
         "ot": I("overtime hours", L4=(2, 12), L5=(2, 16)), "ded": P("percent deducted", L4=[10, 20, 25], L5=[10, 15, 20, 25, 30]),
         "sv": P("percent of take-home pay saved", L4=[10, 20, 25, 50], L5=[10, 15, 20, 25, 40])},
        [("base", "r * reg", "Regular pay"), ("ot_rate", "r * 3 / 2", "Overtime rate"), ("ot_pay", "ot_rate * ot", "Overtime pay"),
         ("gross", "base + ot_pay", "Total before deductions"), ("cut", "gross * ded / 100", "Deductions"),
         ("net", "gross - cut", "Take-home pay"), ("saved", "net * sv / 100", "Amount saved")],
        "saved", "money", (4,), ("r", "reg", "ot", "ded", "sv"), ("name",),
        ["{name} earns {r} an hour for the first {reg} hours of the week and time-and-a-half for {ot} extra hours. {ded} of the pay is "
         "deducted, and {name} saves {sv} of what is left. How much does {name} save that week?",
         "{name} works {reg} regular hours at {r} per hour plus {ot} overtime hours paid at 1.5 times the normal rate. After {ded} is taken "
         "for tax, {name} puts {sv} of the take-home pay into savings. How much is saved?"],
        kinds={"base": "money", "ot_rate": "money", "ot_pay": "money", "gross": "money", "cut": "money", "net": "money", "saved": "money"},
        asks="the amount saved", literals=("1.5", "time-and-a-half")),
    Schema(
        "garden_plants", "A rectangular garden with a path; the rest is planted; plants per square meter cost money with a discount.",
        {"l": I("garden length in m", L4=(6, 40), L5=(10, 90)), "w": I("garden width in m", L4=(4, 30), L5=(8, 70)),
         "pw": I("path width in m along the length", L4=(1, 3), L5=(1, 4)), "dens": I("plants per square meter", L4=(2, 6), L5=(2, 9)),
         "price": M("price per plant", L4=("0.5", "4", "0.5"), L5=("0.25", "6", "0.25")), "disc": P("bulk discount percent", L4=[10, 20, 25], L5=[5, 10, 15, 20, 25])},
        [("area", "l * w", "Garden area"), ("path", "l * pw", "Path area"), ("bed", "area - path", "Planting area"),
         ("plants", "bed * dens", "Plants needed"), ("cost", "plants * price", "Cost before discount"),
         ("off", "cost * disc / 100", "Discount"), ("pay", "cost - off", "Amount to pay")],
        "pay", "money", (5,), ("l", "w", "pw", "dens", "price", "disc"), ("name",),
        ["{name}'s garden is {l} m long and {w} m wide. A path {pw} m wide runs along its whole length. The rest is planted with {dens} "
         "plants per square meter, and each plant costs {price}. With a {disc} bulk discount, how much does {name} pay for the plants?",
         "A rectangular plot measures {l} m by {w} m. A {pw}-meter-wide path runs the full {l} m length. {name} plants the remaining area "
         "at {dens} plants per square meter. Plants cost {price} each, minus a {disc} discount. What is the total bill?"],
        kinds={"cost": "money", "off": "money", "pay": "money"}, asks="the amount paid for the plants"),
    Schema(
        "bill_split", "A group orders three kinds of items, adds a percent tip, and splits the bill equally.",
        {"q1": I("count of first item", L4=(2, 6), L5=(2, 12)), "p1": M("price of first item", L4=("5", "20", "0.5"), L5=("4.5", "30", "0.25")),
         "q2": I("count of second item", L4=(1, 6), L5=(2, 12)), "p2": M("price of second item", L4=("5", "20", "0.5"), L5=("4.5", "30", "0.25")),
         "q3": I("count of third item", L4=(1, 6), L5=(2, 12)), "p3": M("price of third item", L4=("1", "10", "0.5"), L5=("1", "15", "0.25")),
         "tip": P("tip percent", L4=[10, 20], L5=[10, 15, 20, 25]), "ppl": I("people splitting", L4=(2, 5), L5=(2, 8))},
        [("c1", "q1 * p1", "{items}"), ("c2", "q2 * p2", "{items2}"), ("c3", "q3 * p3", "Drinks"),
         ("s12", "c1 + c2", "First two items"), ("sub", "s12 + c3", "Food and drinks"), ("tp", "sub * tip / 100", "Tip"),
         ("total", "sub + tp", "Bill with tip"), ("each", "total / ppl", "Each person pays")],
        "each", "money", (5,), ("q1", "p1", "q2", "p2", "q3", "p3", "tip", "ppl"), ("items", "items2", "place"),
        ["A group orders {q1} {items} at {p1} each, {q2} {items2} at {p2} each, and {q3} drinks at {p3} each. They add a {tip} tip and "
         "split the bill equally among {ppl} people. How much does each person pay?",
         "At a {place}, friends buy {q1} {items} for {p1} each, {q2} {items2} for {p2} each and {q3} drinks for {p3} each. A {tip} tip is "
         "added to the total. If {ppl} friends share the bill evenly, what is each share?"],
        kinds={"c1": "money", "c2": "money", "c3": "money", "s12": "money", "sub": "money", "tp": "money", "total": "money", "each": "money"},
        asks="what each person pays"),
    Schema(
        "trip_budget", "A group trip: hotel nights, daily meals per person, travel tickets per person, compared with a budget.",
        {"nights": I("hotel nights", L5=(2, 14)), "room": M("hotel cost per night", L5=(40, 400, 5)),
         "ppl": I("people in the group", L5=(2, 8)), "meal": M("meal cost per person per day", L5=("8", "60", "0.5")),
         "ticket": M("travel ticket per person", L5=(15, 300, 5)), "budget": M("total budget", L5=(3000, 20000, 500))},
        [("hotel", "nights * room", "Hotel"), ("meal_day", "meal * ppl", "Meals per day for the group"),
         ("meals", "meal_day * nights", "Meals for the trip"), ("travel", "ticket * ppl", "Travel tickets"),
         ("stay", "hotel + meals", "Hotel and meals"), ("total", "stay + travel", "Total cost"), ("left", "budget - total", "Left in the budget")],
        "left", "money", (5,), ("nights", "room", "ppl", "meal", "ticket", "budget"), ("name",),
        ["{name} plans a {nights}-night trip for {ppl} people with a budget of {budget}. The hotel costs {room} per night, meals cost "
         "{meal} per person per day for each of the {nights} days, and travel tickets are {ticket} per person. How much of the budget is left?",
         "A family of {ppl} has {budget} for a holiday. They stay {nights} nights at {room} a night, spend {meal} per person per day on food "
         "for {nights} days, and pay {ticket} each for train tickets. How much money remains from the budget?"],
        kinds={k: "money" for k in ("hotel", "meal_day", "meals", "travel", "stay", "total", "left")},
        asks="the money left from the budget",
        note="The nightly lodging price covers the whole group, and meals are bought for as many days as there are nights."),
    Schema(
        "bakery_profit", "A bakery bakes batches, sells a percent in the morning and a fraction of the rest later; profit after costs.",
        {"b": I("batches baked", L5=(3, 40)), "k": I("items per batch", L5=(12, 60)), "pct": P("percent sold in the morning", L5=[20, 25, 40, 50, 60]),
         "f": FR("fraction of the remaining items sold in the afternoon", [(1, 2), (1, 3), (2, 3), (1, 4), (3, 4)]),
         "price": M("selling price per item", L5=("0.5", "6", "0.25")), "cost": M("cost to make one item", L5=("0.1", "2", "0.05"))},
        [("made", "b * k", "{items} baked"), ("am", "made * pct / 100", "Sold in the morning"), ("rest", "made - am", "Left after the morning"),
         ("pm", "rest * f", "Sold in the afternoon"), ("sold", "am + pm", "Sold in total"), ("revenue", "sold * price", "Money taken"),
         ("spent", "made * cost", "Cost of baking everything"), ("profit", "revenue - spent", "Profit")],
        "profit", "money", (5,), ("b", "k", "pct", "f", "price", "cost"), ("place", "items"),
        ["A {place} bakes {b} batches of {k} {items}. It sells {pct} of them in the morning and {f} of the rest in the afternoon. "
         "Each one sells for {price} and costs {cost} to make. What is the profit for the day?",
         "In one day a baker makes {b} batches with {k} {items} in each batch. {pct} are sold before noon, then {f} of the remaining "
         "{items} sell in the afternoon. They sell at {price} each and cost {cost} each to bake. How much profit does the baker make?"],
        kinds={k: "money" for k in ("revenue", "spent", "profit")}, note="Unsold items are thrown away, but the cost of baking every item still counts.", asks="the profit for the day"),
    Schema(
        "phone_plans", "Compare two monthly plans with a fee and a per-gigabyte charge (plus a one-off setup fee) over several months.",
        {"fa": M("plan A monthly fee", L5=(5, 40, 1)), "ga": M("plan A price per GB", L5=("0.5", "5", "0.5")),
         "fb": M("plan B monthly fee", L5=(10, 60, 1)), "gb": M("plan B price per GB", L5=("0.1", "3", "0.1")),
         "use": I("GB used per month", L5=(2, 40)), "mo": I("number of months", L5=(3, 24)), "setup": M("plan B one-off setup fee", L5=(10, 90, 5))},
        [("ua", "ga * use", "Plan A data charge per month"), ("ma", "fa + ua", "Plan A per month"), ("ub", "gb * use", "Plan B data charge per month"),
         ("mb", "fb + ub", "Plan B per month"), ("ta", "ma * mo", "Plan A for {mo} months"), ("tb0", "mb * mo", "Plan B for {mo} months"),
         ("tb", "tb0 + setup", "Plan B with setup fee"), ("diff", "ta - tb", "Plan A minus plan B")],
        "diff", "money", (5,), ("fa", "ga", "fb", "gb", "use", "mo", "setup"), ("name",),
        ["Plan A costs {fa} a month plus {ga} per GB. Plan B costs {fb} a month plus {gb} per GB, with a {setup} setup fee. {name} uses "
         "{use} GB a month for {mo} months. How much more does plan A cost than plan B over that time?",
         "{name} compares two phone plans for {mo} months, using {use} GB each month. Plan A: {fa} per month and {ga} per GB. Plan B: {fb} per "
         "month, {gb} per GB, and a one-time {setup} fee. By how much does plan A's total exceed plan B's?"],
        kinds={k: "money" for k in ("ua", "ma", "ub", "mb", "ta", "tb0", "tb", "diff")}, asks="how much more plan A costs than plan B"),
]

BY_ID = {s.id: s for s in SCHEMAS}
