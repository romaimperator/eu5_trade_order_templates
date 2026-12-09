"""Offline check of the Templates section: evaluates the GUI expressions that
generate_trade_order_gui.py builds, without the game.

It parses the generated workers, driver chains, name decoder, buttons and row texts, and runs
them against a simulated editor, pin collections and GUI variables, using float32 arithmetic
like the game. It covers names (typing, backspace, paste), the slots, Save / Overwrite? /
Load / Delete?, the row summaries and header, and capacity / min profit round trips. Texts come
from the English localization file, and every key the section uses must be in it. Every game
starts without the script goods list (tot_goods), which Show templates asks the game to build.

It doesn't cover goods entries or markets: their workers need the editor's entry list and
market data, so they are skipped (listed at the end). Those were verified in-game.

Usage: python3 tools/simulate_templates.py
Exits with status 1 if any check fails.
"""
import os
import random
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generate_trade_order_gui as g  # noqa: E402


def f32(x):
    return struct.unpack("f", struct.pack("f", float(x)))[0]


# ---- expression parser and evaluator

def tokenize(s):
    return re.findall(r"'[^']*'|[A-Za-z_][A-Za-z_0-9]*|[().,]", s)


class Parser:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self, want=None):
        tok = self.t[self.i]
        self.i += 1
        if want and tok != want:
            raise SyntaxError(f"{want} expected, got {tok}")
        return tok

    def expr(self):
        tok = self.take()
        node = ("lit", tok[1:-1]) if tok.startswith("'") else ("name", None, tok)
        if node[0] == "name" and self.peek() == "(":
            node = ("call", None, tok, self.args())
        while self.peek() == ".":
            self.take(".")
            member = self.take()
            node = ("call", node, member, self.args() if self.peek() == "(" else [])
        return node

    def args(self):
        self.take("(")
        out = []
        while self.peek() != ")":
            out.append(self.expr())
            if self.peek() == ",":
                self.take(",")
        self.take(")")
        return out


_parsed = {}


def parse(expr):
    if expr not in _parsed:
        p = Parser(tokenize(expr))
        node = p.expr()
        assert p.peek() is None, expr[:200]
        _parsed[expr] = node
    return _parsed[expr]


class Unsupported(Exception):
    pass


LOC_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "main_menu",
                        "localization", "english", "trade_order_templates_l_english.yml")


def read_loc(path):
    with open(path, encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    assert lines[0] == "l_english:", lines[0]
    loc = {}
    for line in lines[1:]:
        if line.strip() and not line.lstrip().startswith("#"):
            m = re.fullmatch(r' (\w+):\d* "(.*)"', line)
            assert m, f"bad localization line: {line!r}"
            loc[m.group(1)] = m.group(2)
    return loc


LOC = read_loc(LOC_FILE)


def localize(key):
    return LOC.get(key, f"<missing {key}>")


def literal(v):
    m = re.match(r"\((float|int32|bool)\)(.*)", v)
    if not m:
        # The game reads any literal starting with '(' as a cast and fails on unknown types.
        if v.startswith("("):
            raise SyntaxError(f"literal read as an unknown cast: {v}")
        return v
    kind, x = m.groups()
    return f32(float(x)) if kind == "float" else int(x) if kind == "int32" else x == "yes"


S = {}  # simulated world: pins, GUI variables, name editbox text, editor view, goods list size
GOODS = 75  # vanilla goods types
FILLS = []  # goods list sizes after each tot_fill_goods run


def reset_world():
    S.clear()
    S.update(pins={}, vars={}, editbox="", goods=0, view=dict(
        GetAllocatedValue=f32(0), GetIsPercentage=False, GetMinProfit=f32(0), GetUseMinProfit=False,
        GetMode=0, entries=0))


def do(fn):
    return ("do", fn)


def fill_goods():
    """The tot_fill_goods scripted GUI: builds the goods list unless it has entries. The game runs
    it as a command, in a later frame; nothing here depends on how much later, since the list
    stays hidden until it's built."""
    if not S["goods"]:
        S["goods"] = GOODS
    FILLS.append(S["goods"])


def get_global_list(name):
    assert name == "tot_goods", name
    return ("model", S["goods"])


def scripted_gui(name):
    assert name == "tot_fill_goods", name
    return ("sgui", name)


GLOBALS = {
    "Add_float": lambda x, y: f32(x + y), "Multiply_float": lambda x, y: f32(x * y),
    "Divide_float": lambda x, y: f32(x / y), "Negate_float": lambda x: f32(-x),
    "Abs_float": lambda x: f32(abs(x)), "Select_float": lambda c, x, y: x if c else y,
    "GreaterThanOrEqualTo_float": lambda x, y: x >= y, "LessThan_float": lambda x, y: x < y,
    "And": lambda x, y: x and y, "Or": lambda x, y: x or y, "Not": lambda x: not x,
    "EqualTo_int32": lambda x, y: x == y, "Select_int32": lambda c, x, y: x if c else y,
    "GreaterThan_int32": lambda x, y: x > y, "GetDataModelSize": lambda m: m[1],
    "Add_int32": lambda x, y: x + y,
    "Select_CString": lambda c, x, y: x if c else y, "Concatenate": lambda x, y: x + y,
    "Localize": localize, "SelectLocalization": lambda c, x, y: localize(x if c else y),
    "EqualTo_string": lambda x, y: x == y, "StringIsEmpty": lambda x: x == "",
    "Pin": lambda c: ("pin", c),
    "GetGlobalList": get_global_list, "GetScriptedGui": scripted_gui,
    "GetTextFromSelfOrAnyChildEditbox": lambda w: S["editbox"],
    "PdxClearEditBoxText": lambda w: do(clear_editbox),
    "PdxGuiTriggerAllAnimations": lambda name: do(lambda: trigger(name)),
}


def ev(n):
    if n[0] == "lit":
        return literal(n[1])
    if n[0] == "name":
        if n[2] in ("TradeOrderLateralView", "GetVariableSystem", "PdxGuiWidget", "GuiScope", "GetPlayer"):
            return (n[2],)
        raise Unsupported(n[2])
    _, obj, name, args = n
    if obj is None:
        if name not in GLOBALS:
            raise Unsupported(name)
        return GLOBALS[name](*[ev(x) for x in args])
    o = ev(obj)
    a = [ev(x) for x in args]
    if o == ("PdxGuiWidget",) or o == ("widget",):
        return ("widget",)
    if o == ("GetPlayer",) and name == "MakeScope":
        return ("player",)
    if o in (("GuiScope",), ("guiscope",)) and name in ("SetRoot", "End"):
        assert name == "End" or a == [("player",)], a
        return ("guiscope",)
    if o == ("sgui", "tot_fill_goods") and name == "Execute":
        assert a == [("guiscope",)], a
        return do(fill_goods)
    if o == ("GetVariableSystem",):
        vs = S["vars"]
        if name == "Get":
            return vs.get(a[0], "")
        if name == "Exists":
            return a[0] in vs
        if name == "HasValue":
            return vs.get(a[0]) == a[1]
        if name == "Set":
            return do(lambda: vs.__setitem__(a[0], a[1]))
        if name == "Clear":
            return do(lambda: vs.pop(a[0], None))
        raise Unsupported(name)
    if isinstance(o, tuple) and o[0] == "pin":
        pins = S["pins"].setdefault(o[1], {})
        if name == "IsPinnedDefaultNo":
            return pins.get(a[0], False)
        if name == "Pin":
            return do(lambda: pins.__setitem__(a[0], True))
        if name == "Unpin":
            return do(lambda: pins.__setitem__(a[0], False))
        raise Unsupported(name)
    if o == ("TradeOrderLateralView",):
        v = S["view"]
        actions = {
            "TogglePercentage": lambda: v.__setitem__("GetIsPercentage", not v["GetIsPercentage"]),
            "ToggleUseMinProfit": lambda: v.__setitem__("GetUseMinProfit", not v["GetUseMinProfit"]),
            "SetAllocatedValue": lambda: v.__setitem__("GetAllocatedValue", a[0]),
            "SetMinProfit": lambda: v.__setitem__("GetMinProfit", a[0]),
            "SetMode": lambda: v.__setitem__("GetMode", a[0]),
            "RemoveGoodsEntry": lambda: v.__setitem__("entries", v["entries"] - (a[0] < v["entries"])),
        }
        if name in actions:
            return do(actions[name])
        if name in v:
            return v[name]
        if name == "GetGoodsEntries":
            return ("model", v["entries"])
        if name.startswith(("Add", "Set", "Toggle")):  # entry and market setters: not modelled
            return do(lambda: None)
        raise Unsupported(name)
    raise Unsupported(name)


def run_line(line):
    r = ev(parse(line))
    if isinstance(r, tuple) and r[0] == "do":
        r[1]()


# ---- generated pieces

BLOCK = g.build_block()
WORKER = re.compile(
    r"datamodel = \"\[DataModelFirst\(GetGlobalList\('tot_goods'\), Select_int32\((.*?), '\(int32\)1', '\(int32\)0'\)\)\]\" "
    r"item = \{ widget = \{ size = \{ 0 0 \} state = \{ name = (\w+) on_finish = \"\[(.*?)\]\" \} \} \} \}\n")
# A wrapper: a one-item datamodel on its own line whose item holds workers, which exist only
# while the wrapper's gate holds too.
WRAPPER = re.compile(
    r"^\t*datamodel = \"\[DataModelFirst\(GetGlobalList\('tot_goods'\), Select_int32\((.*), '\(int32\)1', '\(int32\)0'\)\)\]\"$")


def parse_workers():
    """(condition, state, action) per worker, its condition including the gates of the wrappers
    around it, and the wrapper gates in file order."""
    workers, wrappers, gates, depth = [], [], [], 0
    for line in BLOCK.splitlines(keepends=True):
        m = WORKER.search(line)
        if m:
            cond = m.group(1)
            for gate, _ in reversed(gates):
                cond = f"And({gate}, {cond})"
            workers.append((cond, m.group(2), m.group(3)))
        m = WRAPPER.match(line.rstrip("\n"))
        if m:
            gates.append((m.group(1), depth))
            wrappers.append(m.group(1))
        depth += line.count("{") - line.count("}")
        while gates and depth < gates[-1][1]:
            gates.pop()
    return workers, wrappers


WORKERS, WRAPPERS = parse_workers()
assert len(WORKERS) + len(WRAPPERS) == BLOCK.count("DataModelFirst(GetGlobalList('tot_goods')"), "unparsed workers"
SKIPPED = set()


def parse_drivers():
    """(visible condition, states) per driver chain. The chain plays while its condition holds."""
    drivers = []
    for visible, body in re.findall(r"\t{5}widget = \{\n\t{6}size = \{ 0 0 \}\n\t{6}visible = \"\[([^\n]*)\]\"\n"
                                    r"(\t{6}state = .*?)\n\t{5}\}\n", BLOCK, re.S):
        states = {}
        for sbody in re.findall(r"state = \{\n(.*?)\n\t*\}", body, re.S):
            name = re.search(r"name = (\w+)", sbody).group(1)
            nxt = re.search(r"next = (\w+)", sbody)
            states[name] = dict(duration=float(re.search(r"duration = (\S+)", sbody).group(1)),
                                start=re.findall(r'on_start = "\[(.*)\]"', sbody),
                                finish=re.findall(r'on_finish = "\[(.*)\]"', sbody),
                                next=nxt.group(1) if nxt else None)
        drivers.append((visible, states))
    return drivers


DRIVERS = parse_drivers()
assert len(DRIVERS) == 3 + len(g.LOAD_SIZES), f"{len(DRIVERS)} driver chains"
CHAINS = []  # the states each action's chain went through


def chain_length(states):
    name, total = "_show", 0
    while name:
        total += states[name]["duration"]
        name = states[name]["next"]
    return total


# States the drivers trigger that run a list of lines in order: the name decoder and the load's
# editor emptying.
TRIGGERED = {name: re.findall(r'on_finish = "\[(.*)\]"', lines)
             for name, lines in re.findall(r"name = (tot_\w+)\n((?:\t*on_finish = .*\n)+)", BLOCK)}
assert set(TRIGGERED) == {"tot_decode", "tot_remove"}, sorted(TRIGGERED)
DECODER = TRIGGERED["tot_decode"]
assert len(DECODER) == len(g.ALPHABET) + 3 * g.NAME_LEN + 2


PENDING = []
DECODES = []  # slots the name decoder read, in order


def trigger(name):
    """PdxGuiTriggerAllAnimations: the game runs the triggered state on a later frame, not
    during the call."""
    PENDING.append(name)


def run_pending():
    """Runs the states triggered since the last frame. The name decoder comes before the workers
    in the file and runs first, so a step that reads pins right after another step changed them
    sees the old pins, as in the game."""
    names = sorted(PENDING, key=lambda n: n != "tot_decode")
    PENDING.clear()
    for name in names:
        run_trigger(name)


def run_trigger(name):
    """Runs every worker of a triggered state whose condition holds, like the game: all
    conditions are taken before any action runs."""
    if name in TRIGGERED:
        if name == "tot_decode":
            DECODES.append(S["vars"].get("tot_dec"))
        for line in TRIGGERED[name]:
            run_line(line)
        return
    todo = []
    for cond, state, action in WORKERS:
        if state != name:
            continue
        entry_marker = re.fullmatch(r".*\.Pin\('e(\d+)_set'\)", action)
        try:
            ok = ev(parse(cond))
        except Unsupported as e:
            SKIPPED.add(str(e))
            continue
        if entry_marker:  # lives inside the editor's entry list: exists only for real entries
            ok = ok and int(entry_marker.group(1)) <= S["view"]["entries"]
        ok = ok and S["goods"] > 0  # a one-item datamodel over the goods list
        if ok:
            todo.append(action)
    for action in todo:
        try:
            run_line(action)
        except Unsupported as e:
            SKIPPED.add(str(e))


def run_action_chain():
    action = S["vars"].get("tot_action")
    if not action:
        return
    live = [states for visible, states in DRIVERS if ev(parse(visible))]
    assert len(live) == 1, f"{len(live)} driver chains play for action {action}"
    states, name = live[0], "_show"
    CHAINS.append([])
    while name:
        CHAINS[-1].append(name)
        st = states[name]
        # The game doesn't play a state reached by next without on_start or on_finish lines.
        assert name == "_show" or st["start"] or st["finish"], f"{action} chain stalls at empty state {name}"
        for line in st["start"]:
            run_line(line)
        if st["duration"] > 0:  # later frames: what on_start and the previous on_finish triggered runs
            run_pending()
        for line in st["finish"]:
            run_line(line)
        name = st["next"]  # the next state starts in the same frame
    run_pending()
    assert "tot_action" not in S["vars"], "chain did not clear the action"


def sync_binding():
    """The name editbox's text is bound to the tracked name."""
    S["editbox"] = S["vars"].get("tot_nnew", "")


TRACK = g.tracking_lines()


def edit(new_text):
    S["editbox"] = new_text
    for line in TRACK:
        run_line(line)
    sync_binding()


def clear_editbox():
    S["editbox"] = ""
    for line in TRACK:  # assume clearing also fires ontextedited
        run_line(line)


def type_text(text):
    for ch in text:
        edit(S["editbox"] + ch)


def backspace():
    edit(S["editbox"][:-1])


# ---- UI: buttons and texts

BUTTON = re.compile(r'(\t+)button_regular = \{\n\1\tsize = \{ \d+ 28 \}\n\1\ttext = "([^"]*)"\n'
                    r'(?:\1\tblockoverride "\w+" \{\n(?:\1\t\t.*\n)*\1\t\}\n)?'
                    r'(?:\1\ttooltip = "\w+"\n)?((?:\1\t(?:visible|enabled|onclick) = "\[.*\]"\n)*)\1\}')


def buttons(text):
    out = []
    for m in BUTTON.finditer(text):
        props = re.findall(r'\t(visible|enabled|onclick) = "\[(.*)\]"', m.group(3))
        out.append(dict(label=localize(m.group(2)), **{k: [v for p, v in props if p == k]
                                             for k in ("visible", "enabled", "onclick")}))
    return out


_ui = []
g.build_ui(_ui)
UI = "".join(_ui)
ROWS = {}
for _s in range(1, g.SLOTS + 1):
    _row = []
    g.slot_row(_row, _s)
    ROWS[_s] = "".join(_row)
HEADER = UI.split(ROWS[1])[0]


def holds(exprs):
    return all(ev(parse(e)) for e in exprs)


def visible_button(label, slot):
    found = [b for b in buttons(ROWS[slot] if slot else HEADER) if b["label"] == label and holds(b["visible"])]
    assert len(found) <= 1, f"{label} slot {slot}: {len(found)} visible"
    return found[0] if found else None


def click(label, slot=None):
    b = visible_button(label, slot)
    assert b, f"{label} slot {slot} not visible"
    assert not slot or ev(parse(g.LIST_OPEN)), f"{label} slot {slot}: list not shown"
    assert holds(b["enabled"]), f"{label} slot {slot} disabled"
    for line in b["onclick"]:
        run_line(line)
    sync_binding()
    run_action_chain()
    sync_binding()


def enabled(label, slot):
    b = visible_button(label, slot)
    return bool(b) and holds(b["enabled"])


def render(raw):
    def segment(m):
        expr, _, fmt = m.group(1).partition("|")
        v = ev(parse(expr))
        return f"{v:.{int(fmt)}f}" if fmt else str(v)
    return re.sub(r"\[(.*?)\]", segment, raw)


def row_text(s):
    parts = []
    for _, body in re.findall(r"(\t+)text_(?:single|multi) = \{\n((?:\1\t.*\n)*?)\1\}", ROWS[s]):
        vis = re.findall(r'visible = "\[(.*)\]"', body)
        if vis and not holds(vis):
            continue
        parts.append(render(re.search(r'raw_text = "(.*)"', body).group(1)))
    saved = S["pins"].get(f"tot_slot_{s}", {}).get("saved", False)
    return parts[0] + (("  |  " + "".join(parts[1:])) if saved else "")


HEADER_TEXTS = re.findall(r'raw_text = "(.*)"', HEADER)  # status, help line


def header_text():
    return render(HEADER_TEXTS[0])


def help_text():
    return render(HEADER_TEXTS[1])


def gated_texts(text):
    """(visible expressions of the enclosing blocks, body) for each text_single or text_multi in text."""
    out, stack = [], []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line, stripped = lines[i], lines[i].strip()
        if stripped in ("text_single = {", "text_multi = {"):
            end = line[:len(line) - len(line.lstrip("\t"))] + "}"
            j = lines.index(end, i + 1)
            out.append(([e for block in stack for e in block], "\n".join(lines[i + 1:j]) + "\n"))
            i = j + 1
            continue
        if stripped.startswith("#"):
            pass
        elif stripped.endswith("{"):
            stack.append([])
        elif stripped.startswith("}"):
            stack.pop()
        elif stack and (m := re.fullmatch(r'visible = "\[(.*)\]"', stripped)):
            stack[-1].append(m.group(1))
        i += 1
    return out


def header_lines():
    """The header's visible text lines: status, help and the too-many-entries warning, counting
    the visibility of the blocks they sit in (the list part shows only while the list is open)."""
    lines = []
    for gates, body in gated_texts(HEADER):
        if not holds(gates + re.findall(r'visible = "\[(.*)\]"', body)):
            continue
        key = re.search(r'\btext = "(\w+)"', body)
        lines.append(localize(key.group(1)) if key else render(re.search(r'raw_text = "(.*)"', body).group(1)))
    return lines


def yes_keys(s):
    return sorted(k for k, v in S["pins"].get(f"tot_slot_{s}", {}).items() if v)


# ---- checks

FAILS = 0


def check(cond, msg):
    global FAILS
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        FAILS += 1


def localization():
    used = set(re.findall(r'(?:text|tooltip) = "(\w+)"', BLOCK)) | set(re.findall(r"'(TOT_\w+)'", BLOCK))
    check(used <= set(LOC), f"localization has every key: missing {sorted(used - set(LOC))}")
    check(set(LOC) <= used, f"every localization key is used: unused {sorted(set(LOC) - used)}")
    check(str(g.ENTRY_POSITIONS) in localize("TOT_HELP_TOO_MANY"),
          f"the too-many-entries help names the limit, {g.ENTRY_POSITIONS}: {localize('TOT_HELP_TOO_MANY')}")


def wrappers_built():
    """Entry positions whose clear-and-load wrapper exists in the current state."""
    return [n for n, gate in enumerate(WRAPPERS, 1) if S["goods"] and ev(parse(gate))]


def scenario():
    reset_world()
    # A slot saved before names and entry markers existed.
    old = {k: True for k in ["cap_pct", "e1_need_1", "e2_imp_fish", "e3_imp_fruit", "e4_exp_goods_gold",
                             "e5_imp_millet", "exp_groups", "exp_subject", "imp_domestic", "imp_groups",
                             "mode_1", "mp_neg", "mp_use", "saved"]}
    for name, units in (("cap", 118769), ("mp", 10500)):
        old.update({f"{name}_b{k}": True for k in range(g.NUM_BITS) if units >> k & 1})
    S["pins"]["tot_slot_1"] = old
    v = S["view"]

    check(not enabled("Save", 1), "Save disabled before names are read")
    # The list left open in another game, and this game has no goods list yet.
    S["vars"]["tot_list"] = "yes"
    check(not ev(parse(g.LIST_OPEN)) and visible_button("Show templates", None)
          and not visible_button("Hide templates", None),
          "list hidden, Show templates offered, while the game has no goods list")
    click("Show templates")
    check(S["goods"] == GOODS and FILLS == [GOODS] and ev(parse(g.LIST_OPEN)),
          f"Show templates builds the goods list and shows the list: {S['goods']} goods")
    check(S["vars"].get("tot_decoded") == "yes" and DECODES == [str(n) for n in range(1, g.SLOTS + 1)],
          f"names read after Show templates: slots {DECODES}")
    check(row_text(1) == "1. Unnamed  |  Food focus, 0 entries, 118.8%, min profit -10.50",
          "slot without a name shows its summary: " + row_text(1))
    check(row_text(2) == "2. Empty", "unused slot shows Empty")

    type_text("Food Nort")
    type_text("hh")
    backspace()
    check(S["vars"]["tot_nnew"] == "Food North" and ev(parse(g.MATCH)) and ev(parse(g.NAME_OK)),
          "typed name tracked with backspace")
    check(help_text() == "Save will store this name.", "help line: " + help_text())
    v.update(GetMode=1, entries=3, GetIsPercentage=True, GetAllocatedValue=f32(37.5),
             GetUseMinProfit=True, GetMinProfit=f32(-1.25))
    check(wrappers_built() == [], "no goods lists before an action")
    click("Save", 2)
    check(row_text(2) == "2. Food North  |  Food focus, 3 entries, 37.5%, min profit -1.25",
          "saved with name and summary: " + row_text(2))
    check(wrappers_built() == [], f"no goods lists while idle: {wrappers_built()}")
    S["vars"]["tot_action"] = "load"
    check(wrappers_built() == [1, 2, 3], f"loading a 3-entry slot builds goods lists 1-3: {wrappers_built()}")
    del S["vars"]["tot_action"]
    check(S["editbox"] == "" and "tot_nlen" not in S["vars"], "name box cleared after save")
    check(header_text() == "Last used: 2. Food North", "header: " + header_text())

    type_text("Ab")
    backspace()
    type_text("x")
    click("Save", 2)
    check(S["vars"].get("tot_confirm") == "save2" and row_text(2).startswith("2. Food North"),
          "saving over a saved slot asks first")
    click("Overwrite?", 2)
    check(row_text(2).startswith("2. Ax  |"), "renamed: " + row_text(2))
    names = [k for k in yes_keys(2) if re.fullmatch(r"n\d+_c\d+", k)]
    check(names == ["n1_c65", "n2_c120"], f"only the new name keys are pinned: {names}")

    # The game's save also pins each entry's kind, which isn't modelled here: add the keys an
    # Any entry at position 1 and a specific goods at position 3 would leave.
    S["pins"]["tot_slot_2"].update(e1_need_2=True, e3_any_exp=True)
    v.update(GetMode=2, entries=1, GetIsPercentage=False, GetAllocatedValue=f32(12.35), GetUseMinProfit=False)
    click("Save", 2)
    click("Overwrite?", 2)
    entry_keys = [k for k in yes_keys(2) if re.match(r"e\d+_", k)]
    check(entry_keys == ["e1_set"], f"saving over a slot clears its old entries: {entry_keys}")
    check(row_text(2) in ("2. Ax  |  Shortage focus, 1 entry, 12.3 capacity",
                          "2. Ax  |  Shortage focus, 1 entry, 12.4 capacity"),
          "saving with an empty name box keeps the name: " + row_text(2))

    v.update(GetMode=0, GetIsPercentage=True, GetAllocatedValue=f32(50), GetUseMinProfit=True, GetMinProfit=f32(3),
             entries=40)
    click("Load", 2)
    check(v["entries"] == 0, f"load empties an editor with 40 entries: {v['entries']} left")
    check(v["GetMode"] == 2 and not v["GetIsPercentage"] and abs(v["GetAllocatedValue"] - 12.35) < 1e-4
          and not v["GetUseMinProfit"], f"load restores the editor: {v}")
    check("tot_list" not in S["vars"], "list closes on Load")
    check(header_text() == "Last used: 2. Ax", "header after load: " + header_text())

    DECODES.clear()
    click("Show templates")
    check(DECODES == [], f"reopening the list doesn't read the names again: slots {DECODES}")
    click("Load", 1)
    check(v["GetMode"] == 1 and v["GetIsPercentage"] and abs(v["GetAllocatedValue"] - 118.769) < 1e-3
          and v["GetUseMinProfit"] and abs(v["GetMinProfit"] + 10.5) < 1e-4, "slot without a name loads")
    check(header_text() == "Last used: 1. Unnamed", "header after loading a slot without a name: " + header_text())

    # The last slot, so the slots added after the first ten are covered too.
    last = g.SLOTS
    click("Show templates")
    type_text("Zz 9-_.")
    click("Save", last)
    check(row_text(last).startswith(f"{last}. Zz 9-_."), "special characters: " + row_text(last))

    S["pins"]["tot_slot_2"]["e1_need_1"] = True  # the kind of the entry saved above
    click("Delete", 2)
    check(row_text(2).startswith("2. Ax"), "first Delete click only asks")
    click("Delete?", 2)
    check(row_text(2) == "2. Empty" and yes_keys(2) == [],
          f"named slot deleted: {row_text(2)}, keys left yes: {yes_keys(2)}")
    check(header_text() == f"Last used: {last}. Zz 9-_.", "header keeps the last used slot: " + header_text())
    click("Delete", last)
    click("Delete?", last)
    check(header_text() == "" and row_text(last) == f"{last}. Empty",
          f"deleting the last used slot clears the header: {header_text()!r}, {row_text(last)}")
    check(row_text(1).startswith("1. Unnamed"), "other slots untouched")

    edit("pasted text")
    check(not ev(parse(g.CAN_SAVE)) and not enabled("Save", 3), "pasted name blocks Save: " + help_text())
    click("Clear")
    check(S["editbox"] == "" and ev(parse(g.CAN_SAVE)), "Clear resets the name box")

    # A name changed outside the list, as after editing pin_collections.txt and reload_pin_collections.
    S["pins"]["tot_slot_1"].update(n1_c90=True, n2_c101=True, n3_c100=True)
    click("Hide templates")
    click("Show templates")
    check(row_text(1).startswith("1. Unnamed"), "names are kept for the session: " + row_text(1))
    click("Reset")
    check("tot_list" not in S["vars"] and not ev(parse(g.DECODED)), "Reset closes the list and forgets the names")
    click("Show templates")
    check(row_text(1).startswith("1. Zed  |"), "reopening after Reset reads the names again: " + row_text(1))


def without_goods_list():
    """What the list's goods gate prevents: with no goods list no worker exists, so a save runs
    its chain and writes nothing."""
    reset_world()
    S["vars"].update(tot_decoded="yes", tot_col="tot_slot_3", tot_slot="3", tot_action="save")
    S["view"].update(entries=2, GetUseMinProfit=True)
    run_action_chain()
    check(yes_keys(3) == [] and CHAINS[-1][-1] == "tot_save_done",
          f"a save without the goods list writes nothing: keys {yes_keys(3)}")
    DECODES.clear()


def number_round_trips(count=150):
    """Saves capacity / min profit values to one slot (overwriting each time) and loads them back
    into an editor set to different values."""
    reset_world()
    click("Show templates")
    rng = random.Random(1)
    top = (2 ** g.NUM_BITS - 1) / g.SCALE
    cases = [(0, False, 0, False), (37.5, True, -1.25, True), (12.34, False, 0.5, True),
             (99.9, True, 3.14159, False), (top, False, -0.001, True), (20000, False, -20000, True),
             (0.1, True, 0.07, True), (118.769, True, -10.5, True)]
    cases += [(round(rng.uniform(0, 5000), 3), rng.random() < .5, round(rng.uniform(-50, 50), 3), rng.random() < .5)
              for _ in range(count)]
    bad = 0
    v = S["view"]
    for cap, pct, mp, use in cases:
        v.update(GetAllocatedValue=f32(cap), GetIsPercentage=pct, GetMinProfit=f32(mp), GetUseMinProfit=use)
        if "tot_list" not in S["vars"]:
            click("Show templates")
        click("Save", 3)
        if visible_button("Overwrite?", 3):
            click("Overwrite?", 3)
        v.update(GetAllocatedValue=f32(55.5), GetIsPercentage=not pct, GetMinProfit=f32(9), GetUseMinProfit=not use)
        click("Load", 3)
        want_cap = min(round(cap * g.SCALE), 2 ** g.NUM_BITS - 1) / g.SCALE
        want_mp = (-1 if mp < 0 else 1) * min(round(abs(mp) * g.SCALE), 2 ** g.NUM_BITS - 1) / g.SCALE
        ok = (abs(v["GetAllocatedValue"] - want_cap) <= 1e-6 * max(1, want_cap) + 1e-4
              and abs(v["GetMinProfit"] - want_mp) <= 1e-6 * max(1, abs(want_mp)) + 1e-4
              and v["GetIsPercentage"] == pct and v["GetUseMinProfit"] == use)
        if not ok:
            bad += 1
            if bad <= 5:
                print(f"     saved {cap} pct={pct} mp={mp} use={use}, loaded {v}")
    check(bad == 0, f"capacity / min profit round trips: {len(cases) - bad}/{len(cases)}")


def entry_limits():
    """A template keeps up to ENTRY_POSITIONS entries, the help says so when the editor has more,
    and Load runs the smallest load version that covers the template's entries."""
    reset_world()
    v = S["view"]
    too_many = localize("TOT_HELP_TOO_MANY")
    for n in (0, 1, 3, 8, 9, 20, 31, 32, 40):
        v["entries"] = n
        # The warning sits outside the list, so it shows with the list closed too.
        for state in ("closed", "open"):
            if state == "open" and "tot_list" not in S["vars"]:
                click("Show templates")
            check((too_many in header_lines()) == (n > g.ENTRY_POSITIONS),
                  f"too-many warning shown with {n} entries, list {state}: {n > g.ENTRY_POSITIONS}")
        click("Save", 4)
        if visible_button("Overwrite?", 4):
            click("Overwrite?", 4)
        kept = min(n, g.ENTRY_POSITIONS)
        markers = sorted(int(k[1:-4]) for k in yes_keys(4) if re.fullmatch(r"e\d+_set", k))
        shown = f", {kept} {'entry' if kept == 1 else 'entries'},"
        check(markers == list(range(1, kept + 1)) and shown in row_text(4),
              f"an editor with {n} entries saves {kept}: {row_text(4)}")
        click("Load", 4)
        adds = [st for st in CHAINS[-1] if st.startswith("tot_load_add_")]
        size = next(sz for sz in g.LOAD_SIZES if sz >= kept)
        version = next(st for vis, st in DRIVERS if f"'tot_lsize', '{size}'" in vis)
        check(adds == [f"tot_load_add_{i}" for i in range(1, size + 1)],
              f"loading {kept} entries runs the {size}-position load: {len(adds)} add steps, "
              f"{chain_length(version):.2f} s")


if __name__ == "__main__":
    localization()
    without_goods_list()
    scenario()
    number_round_trips()
    entry_limits()
    print(f"\n{FAILS} failed. Not simulated (entries and markets): {', '.join(sorted(SKIPPED))}")
    sys.exit(1 if FAILS else 0)
