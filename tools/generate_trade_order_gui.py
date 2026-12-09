"""Builds in_game/gui/trade_order_lateral_view.gui: vanilla trade_order_lateral_view.gui plus a
Templates section that saves the editor's goods entries, focus, market groups, capacity
(percentage or absolute) and minimum profit to named slots in pin_collections.txt and loads them
back into the editor.

Each slot is its own pin collection (tot_slot_<n>). The save, load and delete workers exist
once and act on the selected slot, whose collection name the row buttons put in tot_col.

Names are typed into an editbox and tracked keystroke by keystroke (the GUI can't split a
string), then stored per position as n<position>_c<character code> pins. The first time the list
opens in a session, every slot's name is decoded into one GUI variable per slot, so the rows only
read a variable; Save and Delete decode their own slot again.

The section's text is in main_menu/localization/english/trade_order_templates_l_english.yml.

Usage: python3 tools/generate_trade_order_gui.py <vanilla trade_order_lateral_view.gui> in_game/gui/trade_order_lateral_view.gui

Rerun it against the new vanilla file after each game patch: the mod replaces the whole file.
"""
import re
import sys

SLOTS = 20
# The slot list scrolls inside a box this many pixels tall, about 10 rows.
SLOT_LIST_HEIGHT = 360
NAME_LEN = 20
ENTRY_POSITIONS = 32
# Load adds one entry position per step, so it has a version per LOAD_SIZE positions and the Load
# button picks the smallest one that covers the slot's entries.
LOAD_SIZE = 8
assert ENTRY_POSITIONS % LOAD_SIZE == 0
LOAD_SIZES = list(range(LOAD_SIZE, ENTRY_POSITIONS + 1, LOAD_SIZE))
# Load empties the editor with one RemoveGoodsEntry(0) call per entry it could hold: each goods
# once per direction plus the Any entries, 157 with the 75 vanilla goods, so 200 leaves room for
# goods from other mods. Each call removes the first entry; calls on an empty editor do nothing.
MAX_ENTRIES = 200
# Length in seconds of driver steps that only need to stay in order: about three frames at 60 fps.
ORDER_STEP = 0.05
# Seconds a driver chain waits before its first trigger fires, for the action's workers to be
# built once the action is set; also the time given to workers rebuilt after a step changes what
# they depend on. Tested in game: the delete clear and the save's bit workers.
WORKER_BUILD = 0.1
ANCHOR = '\t\t\t\tvisible = "[Not(TradeOrderLateralView.IsMarketPanelOpen)]"\n'
# button_regular's text size, and the smallest size a label shrinks to before the game cuts it.
BUTTON_FONTSIZE = 13
BUTTON_FONTSIZE_MIN = 10
# Vanilla fix: the editing card's tooltip takes the market from the edited order, which a new
# order doesn't have yet, so hovering the card of a new order floods error.log with "No context
# supplied" for TradeOrderItem.GetMarket and Market.GetMarketEntry. The editor's own market is the
# same market and always set; the tooltip's goods names already use it.
TOOLTIP_FIX = ('datacontext = "[TradeOrderItem.GetMarket]"',
               'datacontext = "[TradeOrderLateralView.GetMarket]"')

# Numbers are stored as round(|value| * SCALE) in NUM_BITS pins (<name>_b0 .. <name>_b23), so
# three decimals up to 16777.215. The GUI has no float-to-int conversion, so the save works the
# bits out from the top down, one line per bit in a single driver callback, comparing the value
# with the bits the lines before it set. Values past the maximum save as the maximum.
SCALE = 1000
NUM_BITS = 24
TV = "TradeOrderLateralView"
V = "GetVariableSystem"
NUMBERS = [
    ("cap", f"{TV}.GetAllocatedValue"),
    ("mp", f"Abs_float({TV}.GetMinProfit)"),
]

# Characters a name can hold. Pin keys can't hold most of them, so names store character codes.
ALPHABET = (
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789"
    " -_."
)

DIRECTIONS = [("imp", "Import"), ("exp", "Export")]
MARKET_GROUPS = [
    ("owned", "Owned"),
    ("domestic", "Domestic"),
    ("subject", "Subject"),
    ("colonial", "Colonial"),
    ("institution", "MissingInstitution"),
]
# Any-entry kinds: key suffix, editor condition on TradeOrderGoodsEntryItem, editor add function.
E = "TradeOrderGoodsEntryItem"
ANY_KINDS = [
    ("any_imp", f"And({E}.GetIsAny, And({E}.GetIsImport, EqualTo_int32({E}.GetNeedCategory, '(int32)0')))", "AddAnyImportGood"),
    ("any_exp", f"And({E}.GetIsAny, And(Not({E}.GetIsImport), EqualTo_int32({E}.GetNeedCategory, '(int32)0')))", "AddAnyExportGood"),
    ("need_1", f"And({E}.GetIsAny, EqualTo_int32({E}.GetNeedCategory, '(int32)1'))", "AddAnyGovernmentNeedGood"),
    ("need_2", f"And({E}.GetIsAny, EqualTo_int32({E}.GetNeedCategory, '(int32)2'))", "AddAnyBuildingNeedGood"),
    ("need_3", f"And({E}.GetIsAny, EqualTo_int32({E}.GetNeedCategory, '(int32)3'))", "AddAnyPopNeedGood"),
    ("food_imp", f"And({E}.GetIsAny, And({E}.GetIsImport, EqualTo_int32({E}.GetNeedCategory, '(int32)4')))", "AddAnyFoodImportGood"),
    ("food_exp", f"And({E}.GetIsAny, And(Not({E}.GetIsImport), EqualTo_int32({E}.GetNeedCategory, '(int32)4')))", "AddAnyFoodExportGood"),
]
SPECIFIC_KINDS = [
    ("imp", f"And(Not({E}.GetIsAny), {E}.GetIsImport)", "AddSpecificImportGood"),
    ("exp", f"And(Not({E}.GetIsAny), Not({E}.GetIsImport))", "AddSpecificExportGood"),
]


def lit(s):
    return f"'{s}'"


def gvar(name):
    return f"{V}.Get('{name}')"


def concat(parts):
    expr = parts[0]
    for part in parts[1:]:
        expr = f"Concatenate({expr}, {part})"
    return expr


# The selected slot: its collection name and number, set by the row buttons.
COL = gvar("tot_col")
SLOT = f"Pin({COL})"
SLOT_NUM = gvar("tot_slot")
# The slot the name decoder is reading.
DEC_NUM = gvar("tot_dec")
DEC_PIN = f"Pin({gvar('tot_dcol')})"
IDLE = f"Not({V}.Exists('tot_action'))"
DECODED = f"{V}.Exists('tot_decoded')"
# The script goods list (tot_goods) backs every worker, so with it empty an action would do
# nothing. The game builds it on a new game and on every save load; in case it's still missing,
# Show templates asks the game to build it (the tot_fill_goods scripted GUI does nothing if it's
# there), and the list stays hidden until it exists.
GOODS_READY = "GreaterThan_int32(GetDataModelSize(GetGlobalList('tot_goods')), '(int32)0')"
FILL_GOODS = "GetScriptedGui('tot_fill_goods').Execute(GuiScope.SetRoot(GetPlayer.MakeScope).End)"
LIST_OPEN = f"And({V}.Exists('tot_list'), {GOODS_READY})"


def slot_pin(s):
    return f"Pin('tot_slot_{s}')"


def pinned(key_expr, pin=SLOT):
    return f"{pin}.IsPinnedDefaultNo({key_expr})"


def xor(a, b):
    return f"Or(And({a}, Not({b})), And(Not({a}), {b}))"


def flt(x):
    return f"'(float){x}'"


def fsum(terms):
    """Nested Add_float over the terms; 0 when there are none."""
    if not terms:
        return flt(0)
    expr = terms[-1]
    for t in reversed(terms[:-1]):
        expr = f"Add_float({t}, {expr})"
    return expr


def isum(terms):
    expr = terms[-1]
    for t in reversed(terms[:-1]):
        expr = f"Add_int32({t}, {expr})"
    return expr


def bit_key(name, k):
    return lit(f"{name}_b{k}")


def bit_value(name, k, pin=SLOT):
    return f"Select_float({pinned(bit_key(name, k), pin)}, {flt(2 ** k)}, {flt(0)})"


def saved_magnitude(name, pin=SLOT):
    """The stored number, decoded from its bit pins."""
    return f"Divide_float({fsum([bit_value(name, k, pin) for k in range(NUM_BITS)])}, {flt(SCALE)})"


def saved_min_profit(pin=SLOT):
    m = saved_magnitude("mp", pin)
    return f"Select_float({pinned(lit('mp_neg'), pin)}, Negate_float({m}), {m})"


def bit_var(name, k):
    """GUI variable holding 'y' while the save has worked out that bit k of the number is set."""
    return f"tot_b{name}{k}"


def bit_lines():
    """Driver lines that work out every bit of the numbers into bit_var variables, from the top
    down. The lines run in order within the callback, so each bit compares the rounded scaled
    value S with P, the bits set above it: the bit is set when S >= P + 2^k. The top bits have no
    upper bound, so values past the maximum set every bit."""
    lines = []
    for name, source in NUMBERS:
        s = f"Add_float(Multiply_float({source}, {flt(SCALE)}), {flt(0.5)})"
        for k in reversed(range(NUM_BITS)):
            p = fsum([f"Select_float({V}.HasValue('{bit_var(name, j)}', 'y'), {flt(2 ** j)}, {flt(0)})"
                      for j in range(k + 1, NUM_BITS)])
            cond = f"GreaterThanOrEqualTo_float({s}, Add_float({p}, {flt(2 ** k)}))"
            lines.append(f"{V}.Set('{bit_var(name, k)}', Select_CString({cond}, 'y', ''))")
    return lines


# Name tracking. Positions in variable names are unary strings ('x', 'xx', ...) so the next or
# previous position needs only Concatenate and a stored predecessor.
NEW = gvar("tot_nnew")
OLD = gvar("tot_nold")
LEN = gvar("tot_nlen")
NEXT = f"Concatenate({LEN}, 'x')"
REBUILT = concat([gvar("tot_nc" + "x" * p) for p in range(1, NAME_LEN + 1)])
TYPED = f"Not(StringIsEmpty({NEW}))"
MATCH = f"EqualTo_string({REBUILT}, {NEW})"
# MATCH, worked out once per keystroke at the end of the tracking.
NAME_OK = f"{V}.HasValue('tot_nok', 'y')"
CAN_SAVE = f"And({DECODED}, Or(Not({TYPED}), {NAME_OK}))"
TRACKING_VARS = ["tot_nnew", "tot_nold", "tot_nlen", "tot_nhit", "tot_nhitk",
                 "tot_ndel", "tot_nprev", "tot_nok"]
TRACKING_VARS += [f"tot_n{kind}" + "x" * p for p in range(1, NAME_LEN + 1) for kind in "ckp"]
CLEAR_TRACKING = [f"{V}.Clear('{name}')" for name in TRACKING_VARS]


def tvar(kind, pos_expr):
    """Tracking variable name (c = character, k = code, p = predecessor) at a unary position."""
    return f"Concatenate('tot_n{kind}', {pos_expr})"


def tracking_lines():
    """Keystroke tracking for the editbox's ontextedited, run in order on every edit.

    A typed character shows as new == old + c, a backspace as old == new + the tracked last
    character. The callback can't branch, so each write picks its target with Select_CString
    and sends the unwanted case to a junk variable.
    """
    hit_char, hit_code = "''", "''"
    for ch in reversed(ALPHABET):
        cond = f"EqualTo_string({NEW}, Concatenate({OLD}, {lit(ch)}))"
        hit_char = f"Select_CString({cond}, {lit(ch)}, {hit_char})"
        hit_code = f"Select_CString({cond}, '{ord(ch)}', {hit_code})"
    last = f"{V}.Get({tvar('c', LEN)})"
    del_cond = f"And(Not(StringIsEmpty({LEN})), EqualTo_string({OLD}, Concatenate({NEW}, {last})))"
    hit = gvar("tot_nhit")
    add = f"Not(StringIsEmpty({hit}))"
    dele = f"Not(StringIsEmpty({gvar('tot_ndel')}))"
    junk = "'tot_junk'"
    return [
        f"{V}.Set('tot_nnew', GetTextFromSelfOrAnyChildEditbox(PdxGuiWidget.Self))",
        f"{V}.Set('tot_nhit', {hit_char})",
        f"{V}.Set('tot_nhitk', {hit_code})",
        f"{V}.Set('tot_ndel', Select_CString({del_cond}, 'y', ''))",
        f"{V}.Set(Select_CString({add}, {tvar('c', NEXT)}, {junk}), {hit})",
        f"{V}.Set(Select_CString({add}, {tvar('k', NEXT)}, {junk}), {gvar('tot_nhitk')})",
        f"{V}.Set(Select_CString({add}, {tvar('p', NEXT)}, {junk}), {LEN})",
        f"{V}.Set('tot_nprev', Select_CString({dele}, {V}.Get({tvar('p', LEN)}), ''))",
        f"{V}.Clear(Select_CString({dele}, {tvar('c', LEN)}, {junk}))",
        f"{V}.Clear(Select_CString({dele}, {tvar('k', LEN)}, {junk}))",
        f"{V}.Clear(Select_CString({dele}, {tvar('p', LEN)}, {junk}))",
        f"{V}.Set('tot_nlen', Select_CString({add}, {NEXT}, Select_CString({dele}, {gvar('tot_nprev')}, {LEN})))",
        f"{V}.Set('tot_nold', Select_CString(Or({add}, {dele}), {NEW}, {OLD}))",
        f"{V}.Set('tot_nok', Select_CString({MATCH}, 'y', ''))",
    ]


def code_var(slot_expr, p):
    """Decoded character code at position p of a slot's name: tot_k<slot>_<p>."""
    return f"Concatenate(Concatenate('tot_k', {slot_expr}), '_{p}')"


def name_var(slot_expr):
    """Decoded name of a slot: tot_name_<slot>."""
    return f"Concatenate('tot_name_', {slot_expr})"


def decoder_lines():
    """Reads the name pins of the slot in tot_dcol: each position's character code into
    tot_k<dec>_<p>, for the save and delete to clear, and the name into tot_name_<dec>. A table
    of tot_ch<code> variables turns codes back into characters."""
    t = gvar("tot_t")
    name = gvar("tot_nm")
    lines = [f"{V}.Set('tot_ch{ord(ch)}', {lit(ch)})" for ch in ALPHABET]
    lines.append(f"{V}.Clear('tot_nm')")
    for p in range(1, NAME_LEN + 1):
        code = "''"
        for ch in reversed(ALPHABET):
            code = f"Select_CString({DEC_PIN}.IsPinnedDefaultNo('n{p}_c{ord(ch)}'), '{ord(ch)}', {code})"
        lines.append(f"{V}.Set('tot_t', {code})")
        lines.append(f"{V}.Set({code_var(DEC_NUM, p)}, {t})")
        lines.append(f"{V}.Set('tot_nm', Concatenate({name}, {V}.Get(Concatenate('tot_ch', {t}))))")
    lines.append(f"{V}.Set({name_var(DEC_NUM)}, {name})")
    return lines


def slot_name(s):
    return gvar(f"tot_name_{s}")


def last_name():
    """The last used slot's name, or Unnamed as in its row (that slot is always saved: deleting it
    clears tot_last)."""
    name = f"{V}.Get({name_var(gvar('tot_last'))})"
    return f"Select_CString(StringIsEmpty({name}), {loc('TOT_UNNAMED')}, {name})"


def loc(key):
    return f"Localize('{key}')"


def action_is(action):
    return f"{V}.HasValue('tot_action', '{action}')"


SAVING = action_is("save")
LOADING = action_is("load")
DELETING = action_is("delete")


def gate_for(state):
    if state == "tot_clear":
        return f"Or({SAVING}, {DELETING})"
    if state == "tot_write":
        return SAVING
    return LOADING


def worker(indent, cond, state, action):
    """A zero-size worker that runs one action when its state animation is triggered.

    The worker exists only while its condition holds, instead of being hidden otherwise: a
    one-item datamodel (DataModelFirst with a count of 1 or 0) builds it fresh when the condition
    turns true and destroys it when it turns false. Visibility gating isn't enough, because
    PdxGuiTriggerAllAnimations leaves the animation waiting on a hidden widget and plays it once
    the widget becomes visible, and triggering another state doesn't cancel it.
    Each worker also exists only during its own action (save, delete or load).
    One line per worker keeps the file smaller.
    """
    gate = gate_for(state)
    full = gate if cond is None else f"And({gate}, {cond})"
    count = f"Select_int32({full}, '(int32)1', '(int32)0')"
    t = "\t" * indent
    return (f"{t}widget = {{ size = {{ 0 0 }} datamodel = \"[DataModelFirst(GetGlobalList('tot_goods'), {count})]\" "
            f"item = {{ widget = {{ size = {{ 0 0 }} state = {{ name = {state} on_finish = \"[{action}]\" }} }} }} }}\n")


def trigger(name):
    return f"PdxGuiTriggerAllAnimations('{name}')"


def state_lines(name, duration, start=(), finish=(), nxt=None):
    """One driver state."""
    lines = ["state = {", f"\tname = {name}", f"\tduration = {duration}"]
    lines += [f"\ton_start = \"[{line}]\"" for line in start]
    lines += [f"\ton_finish = \"[{line}]\"" for line in finish]
    if nxt:
        lines.append(f"\tnext = {nxt}")
    lines.append("}")
    return lines


def chain(steps, done_name, done_start=(), show=WORKER_BUILD, done=0.1):
    """Driver states for (name, duration, on_start lines, on_finish lines) steps, then a done
    state that clears the action after `done` seconds. The game doesn't play a state reached by
    next that has no on_start or on_finish ("Animation triggered has no valid state properties")
    and the chain stops there, so every step needs a line. The first step waits `show` seconds,
    long enough for the action's workers to be built."""
    lines = state_lines("_show", show, nxt=steps[0][0])
    for n, (name, duration, start, finish) in enumerate(steps):
        if not start and not finish:
            raise ValueError(f"driver step {name} has no on_start or on_finish line")
        nxt = steps[n + 1][0] if n + 1 < len(steps) else done_name
        lines += state_lines(name, duration, start, finish, nxt)
    lines += state_lines(done_name, done, done_start, [f"{V}.Clear('tot_action')"])
    return lines


def fire(name, pass_name, duration=0.1):
    return (name, duration, [], [trigger(pass_name)])


def decode_step(name, slot_expr, col_expr, duration):
    """Points the decoder at a slot and runs it. The next step sets other values only after
    this step's duration, so the decoder reads the slot it was pointed at."""
    return (name, duration, [f"{V}.Set('tot_dec', {slot_expr})",
                             f"{V}.Set('tot_dcol', {col_expr})",
                             trigger("tot_decode")], [])


def block(out, indent, lines):
    t = "\t" * indent
    for line in lines:
        out.append(f"{t}{line}\n")


def text_line(out, indent, raw, fontsize=None, visible=None, expand=True, key=None, wrap=False):
    """A one-line text: raw_text, or with key, a localization key's text (which can hold icons and colours).
    An expanding text_single that doesn't fit shrinks down to 8 px, then gets cut; one that doesn't
    expand keeps its full width and widens the panel. With wrap, the text instead wraps onto more
    lines at the width the layout gives it, like vanilla's hints panel footer, and keeps
    text_single's colour and mouse transparency (text_multi's are #medium and opaque)."""
    t = "\t" * indent
    if wrap:
        out.append(f"{t}text_multi = {{\n")
        out.append(f"{t}\tlayoutpolicy_horizontal = expanding\n")
        out.append(f"{t}\tautoresize = yes\n")
        out.append(f"{t}\tdefault_format = \"#high\"\n")
        out.append(f"{t}\talwaystransparent = yes\n")
    else:
        out.append(f"{t}text_single = {{\n")
    if expand and not wrap:
        out.append(f"{t}\tlayoutpolicy_horizontal = expanding\n")
    if visible:
        out.append(f"{t}\tvisible = \"[{visible}]\"\n")
    if fontsize:
        out.append(f"{t}\tfontsize = {fontsize}\n")
    if key:
        out.append(f"{t}\ttext = \"{key}\"\n")
    else:
        out.append(f"{t}\traw_text = \"{raw}\"\n")
    out.append(f"{t}}}\n")


def button(out, indent, key, width, enabled=None, visible=None, onclicks=(), tooltip=None):
    """A button labelled with the localization key's text. Since 1.4.10 button_regular cuts text
    that doesn't fit with "...", so the label first shrinks to fit, down to BUTTON_FONTSIZE_MIN, as
    vanilla's tab buttons do (button_main_tab in shared/buttons.gui). Some translations are wider
    than their buttons."""
    t = "\t" * indent
    out.append(f"{t}button_regular = {{\n")
    out.append(f"{t}\tsize = {{ {width} 28 }}\n")
    out.append(f"{t}\ttext = \"{key}\"\n")
    out.append(f"{t}\tblockoverride \"button_text_properties\" {{\n")
    out.append(f"{t}\t\tdefault_format = \"#color_white\"\n")
    out.append(f"{t}\t\tfontsize = {BUTTON_FONTSIZE}\n")
    out.append(f"{t}\t\tfontsize_min = {BUTTON_FONTSIZE_MIN}\n")
    out.append(f"{t}\t}}\n")
    if tooltip:
        out.append(f"{t}\ttooltip = \"{tooltip}\"\n")
    if visible:
        out.append(f"{t}\tvisible = \"[{visible}]\"\n")
    if enabled:
        out.append(f"{t}\tenabled = \"[{enabled}]\"\n")
    for line in onclicks:
        out.append(f"{t}\tonclick = \"[{line}]\"\n")
    out.append(f"{t}}}\n")


def load_size(pin):
    """The smallest load version that covers the slot's entries. Entries fill the positions from
    1, so the marker of the first position past a version tells whether that version is enough."""
    expr = lit(LOAD_SIZES[0])
    for prev, size in zip(LOAD_SIZES, LOAD_SIZES[1:]):
        expr = f"Select_CString({pinned(lit(f'e{prev + 1}_set'), pin)}, {lit(size)}, {expr})"
    return expr


def select_slot(s):
    return [f"{V}.Set('tot_col', 'tot_slot_{s}')", f"{V}.Set('tot_slot', '{s}')",
            f"{V}.Clear('tot_confirm')"]


def slot_row(out, s):
    """One list row: name, summary, and Load / Save / Delete buttons for slot s."""
    pin = slot_pin(s)
    saved = pinned(lit("saved"), pin)
    name = slot_name(s)
    title = (f"{s}. [Select_CString(StringIsEmpty({name}), "
             f"SelectLocalization({saved}, 'TOT_UNNAMED', 'TOT_EMPTY'), {name})]")
    count = isum([f"Select_int32({pinned(lit(f'e{i}_set'), pin)}, '(int32)1', '(int32)0')"
                  for i in range(1, ENTRY_POSITIONS + 1)])
    focus = (f"Localize(Select_CString({pinned(lit('mode_1'), pin)}, 'TOT_FOCUS_FOOD', "
             f"Select_CString({pinned(lit('mode_2'), pin)}, 'TOT_FOCUS_SHORTAGE', 'TOT_FOCUS_PROFIT')))")
    pct = pinned(lit("cap_pct"), pin)
    cap = saved_magnitude("cap", pin)

    out.append("\t\t\t\t\t\thbox = {\n")
    out.append("\t\t\t\t\t\t\tlayoutpolicy_horizontal = expanding\n")
    out.append("\t\t\t\t\t\t\tspacing = 4\n")
    out.append("\t\t\t\t\t\t\tvbox = {\n")
    out.append("\t\t\t\t\t\t\t\tlayoutpolicy_horizontal = expanding\n")
    out.append("\t\t\t\t\t\t\t\tignoreinvisible = yes\n")
    text_line(out, 8, title)
    # The summary is one wrapping text, so a long translation takes another line instead of
    # widening the panel past the buttons. The GUI can't turn a number into text, so the minimum
    # profit can't be an optional part of one string: there are two texts, with and without it.
    # Entries fill the positions from 1, so one entry means position 1 is used and 2 isn't.
    one = f"And({pinned(lit('e1_set'), pin)}, Not({pinned(lit('e2_set'), pin)}))"
    entries = f"SelectLocalization({one}, 'TOT_ENTRY', 'TOT_ENTRIES')"
    # The sign and unit are separate selects around each decoded number.
    summary = (f"[{focus}], [{count}] [{entries}], "
               f"[{cap}|1][Select_CString({pct}, '%', Concatenate(' ', {loc('TOT_CAPACITY')}))]")
    min_profit = (f", [{loc('TOT_MIN_PROFIT')}] [Select_CString({pinned(lit('mp_neg'), pin)}, '-', '')]"
                  f"[{saved_magnitude('mp', pin)}|2]")
    mp_use = pinned(lit("mp_use"), pin)
    text_line(out, 8, summary + min_profit, fontsize=12, visible=f"And({saved}, {mp_use})", wrap=True)
    text_line(out, 8, summary, fontsize=12, visible=f"And({saved}, Not({mp_use}))", wrap=True)
    out.append("\t\t\t\t\t\t\t}\n")

    clear_last = f"{V}.Clear(Select_CString({V}.HasValue('tot_last', '{s}'), 'tot_last', 'tot_junk'))"
    confirm_save = f"{V}.HasValue('tot_confirm', 'save{s}')"
    confirm_delete = f"{V}.HasValue('tot_confirm', 'delete{s}')"
    button(out, 7, "TOT_LOAD", 60, enabled=f"And({IDLE}, {saved})",
           onclicks=select_slot(s) + [f"{V}.Set('tot_last', '{s}')", f"{V}.Clear('tot_list')",
                                      f"{V}.Set('tot_lsize', {load_size(pin)})",
                                      f"{V}.Set('tot_action', 'load')"])
    save_now = select_slot(s) + [f"{V}.Set('tot_last', '{s}')", f"{V}.Set('tot_action', 'save')"]
    # Saving over a saved slot asks once more.
    button(out, 7, "TOT_SAVE", 90, enabled=f"And({IDLE}, {CAN_SAVE})", visible=f"Not({saved})", onclicks=save_now)
    button(out, 7, "TOT_SAVE", 90, enabled=f"And({IDLE}, {CAN_SAVE})", visible=f"And({saved}, Not({confirm_save}))",
           onclicks=[f"{V}.Set('tot_confirm', 'save{s}')"])
    button(out, 7, "TOT_OVERWRITE", 90, enabled=f"And({IDLE}, {CAN_SAVE})", visible=f"And({saved}, {confirm_save})",
           onclicks=save_now)
    button(out, 7, "TOT_DELETE", 70, enabled=f"And({IDLE}, And({saved}, {DECODED}))", visible=f"Not({confirm_delete})",
           onclicks=[f"{V}.Set('tot_confirm', 'delete{s}')"])
    button(out, 7, "TOT_DELETE_CONFIRM", 70, enabled=f"And({IDLE}, And({saved}, {DECODED}))", visible=confirm_delete,
           onclicks=select_slot(s) + [clear_last, f"{V}.Set('tot_action', 'delete')"])
    out.append("\t\t\t\t\t\t}\n")


def build_ui(out):
    w = out.append
    w("\t\t\t\t# Trade Order Templates: slots tot_slot_1 .. tot_slot_N in pin_collections.txt.\n")
    # The header stays shown with the list closed: the Show/Hide row, then the too-many-entries
    # warning, which takes no space while hidden.
    w("\t\t\t\tvbox = {\n")
    w("\t\t\t\t\tlayoutpolicy_horizontal = expanding\n")
    w("\t\t\t\t\tspacing = 4\n")
    w("\t\t\t\t\tignoreinvisible = yes\n")
    w("\t\t\t\t\thbox = {\n")
    w("\t\t\t\t\t\tlayoutpolicy_horizontal = expanding\n")
    w("\t\t\t\t\t\tspacing = 6\n")
    list_open = LIST_OPEN
    # Opening the list also builds the goods list if the game lacks it, and reads every slot's
    # name, once per session and unless another action is running. The names stay in GUI
    # variables, and Save and Delete read their slot again.
    button(out, 6, "TOT_SHOW_TEMPLATES", 150, visible=f"Not({list_open})",
           onclicks=[FILL_GOODS, f"{V}.Set('tot_list', 'yes')", f"{V}.Clear('tot_confirm')",
                     f"{V}.Set(Select_CString(And({IDLE}, Not({DECODED})), 'tot_action', 'tot_junk'), 'decode')"])
    button(out, 6, "TOT_HIDE_TEMPLATES", 150, visible=list_open,
           onclicks=[f"{V}.Clear('tot_list')", f"{V}.Clear('tot_confirm')"])
    last = gvar("tot_last")
    working = (f"Select_CString({SAVING}, 'TOT_WORKING_SAVE', Select_CString({LOADING}, 'TOT_WORKING_LOAD', "
               f"Select_CString({DELETING}, 'TOT_WORKING_DELETE', 'TOT_WORKING_DECODE')))")
    status = (f"Select_CString({IDLE}, Select_CString(StringIsEmpty({last}), '', "
              f"Concatenate(Concatenate(Concatenate(Concatenate({loc('TOT_LAST_USED')}, ' '), {last}), '. '), "
              f"{last_name()})), Localize({working}))")
    text_line(out, 6, f"[{status}]")
    # Escape hatch if a chain ever stalls: the action variable otherwise lasts until restart. It
    # also closes the list and forgets the names, so reopening reads them again, for instance
    # after pin_collections.txt was edited and reloaded with reload_pin_collections.
    button(out, 6, "TOT_RESET", 70, tooltip="TOT_RESET_TT",
           onclicks=[f"{V}.Clear('tot_action')", f"{V}.Clear('tot_decoded')",
                     f"{V}.Clear('tot_list')", f"{V}.Clear('tot_confirm')"])
    w("\t\t\t\t\t}\n")
    # Save keeps the first ENTRY_POSITIONS entries; say so when the editor has more.
    too_many = f"GreaterThan_int32(GetDataModelSize({TV}.GetGoodsEntries), '(int32){ENTRY_POSITIONS}')"
    text_line(out, 5, None, fontsize=14, visible=too_many, key="TOT_HELP_TOO_MANY", wrap=True)
    w("\t\t\t\t}\n")

    w("\t\t\t\tvbox = {\n")
    w("\t\t\t\t\tlayoutpolicy_horizontal = expanding\n")
    w("\t\t\t\t\tspacing = 4\n")
    w("\t\t\t\t\tignoreinvisible = yes\n")
    w(f"\t\t\t\t\tvisible = \"[{list_open}]\"\n")
    # Name editbox. Its text follows the tracked name, so clearing the tracking clears the box
    # and a reopened view shows what the tracking holds.
    w("\t\t\t\t\thbox = {\n")
    w("\t\t\t\t\t\tlayoutpolicy_horizontal = expanding\n")
    w("\t\t\t\t\t\tspacing = 6\n")
    w("\t\t\t\t\t\teditbox_single_alt = {\n")
    w("\t\t\t\t\t\t\tname = \"tot_name_editbox\"\n")
    w(f"\t\t\t\t\t\t\tmaxcharacters = {NAME_LEN}\n")
    w(f"\t\t\t\t\t\t\ttext = \"[{NEW}]\"\n")
    for line in tracking_lines():
        w(f"\t\t\t\t\t\t\tontextedited = \"[{line}]\"\n")
    w("\t\t\t\t\t\t\tblockoverride \"editbox_label\" { text = \"TOT_NAME_LABEL\" }\n")
    w("\t\t\t\t\t\t}\n")
    button(out, 6, "TOT_CLEAR", 70,
           onclicks=["PdxClearEditBoxText(PdxGuiWidget.AccessParent.FindChild('tot_name_editbox'))"] + CLEAR_TRACKING)
    w("\t\t\t\t\t}\n")
    help_text = (f"Localize(Select_CString({TYPED}, Select_CString({NAME_OK}, 'TOT_HELP_NAME_OK', "
                 f"'TOT_HELP_NAME_LOST'), 'TOT_HELP'))")
    text_line(out, 5, f"[{help_text}]", fontsize=12, wrap=True)
    # The rows scroll in a box SLOT_LIST_HEIGHT tall, so more slots don't push the editor down.
    # The scrollbar overlays the right edge, so the rows keep a margin clear of it.
    w("\t\t\t\t\tscrollvbox = {\n")
    w("\t\t\t\t\t\tname = \"tot_slot_list\"\n")
    w("\t\t\t\t\t\tlayoutpolicy_horizontal = expanding\n")
    w("\t\t\t\t\t\tset_parent_dimension_to_minimum = height\n")
    w(f"\t\t\t\t\t\tmaximumsize = {{ -1 {SLOT_LIST_HEIGHT} }}\n")
    w("\t\t\t\t\t\talwaystransparent = no\n")
    w("\t\t\t\t\t\tmargin_right = 16\n")
    w("\t\t\t\t\t\tspacing = 4\n")
    w("\t\t\t\t\t\tscrollbar_vertical = {\n")
    w("\t\t\t\t\t\t\tScrollbarVertical = {\n")
    w("\t\t\t\t\t\t\t\tparentanchor = right\n")
    w("\t\t\t\t\t\t\t}\n")
    w("\t\t\t\t\t\t}\n")
    for s in range(1, SLOTS + 1):
        slot_row(out, s)
    w("\t\t\t\t\t}\n")
    w("\t\t\t\t}\n")


def build_block():
    out = []
    w = out.append
    tv = TV
    build_ui(out)

    # Drivers and the name decoder sit in an ungated container: a driver whose parent turns
    # visible in the same frame doesn't get its _show.
    w("\t\t\t\twidget = {\n")
    w("\t\t\t\t\tsize = { 0 0 }\n")

    def driver(visible, lines):
        w("\t\t\t\t\twidget = {\n")
        w("\t\t\t\t\t\tsize = { 0 0 }\n")
        w(f"\t\t\t\t\t\tvisible = \"[{visible}]\"\n")
        block(out, 6, lines)
        w("\t\t\t\t\t}\n")

    names_step = decode_step("tot_names", SLOT_NUM, COL, ORDER_STEP)
    # Save: work out the number bits into GUI variables, clear the slot, write the editor's state,
    # the typed name and the bits, then read the slot's name back for the list and empty the
    # name box. Triggered states run on a later frame, and two fired in the same frame can run in
    # either order (the decoder first), so the clear and the write fire as their steps start and
    # each step's duration separates them from the next. The bit workers exist only for set
    # bits, so the clear step lasts WORKER_BUILD to let them be built before the write; the
    # other steps only need to stay in order.
    save_steps = [("tot_save_numbers", ORDER_STEP, [], bit_lines()),
                  ("tot_save_clear", WORKER_BUILD, [trigger("tot_clear")], []),
                  ("tot_save_write", ORDER_STEP, [trigger("tot_write")], []),
                  names_step]
    driver(SAVING, chain(save_steps, "tot_save_done", CLEAR_TRACKING, done=ORDER_STEP))

    # Delete: clear the slot, then read its name back. Triggered states run on a later frame, so
    # the clear fires as its step starts and the step's duration lets the clear workers unpin the
    # name before the decoder reads it. The steps only need to stay in order, so they take
    # ORDER_STEP.
    driver(DELETING, chain([("tot_delete_clear", ORDER_STEP, [trigger("tot_clear")], []),
                            decode_step("tot_names", SLOT_NUM, COL, ORDER_STEP)],
                           "tot_delete_done", done=ORDER_STEP))

    # Reading the names uses no workers, so it needs no wait for them to be built.
    driver(action_is("decode"), chain([decode_step(f"tot_decode_{s}", lit(s), lit(f"tot_slot_{s}"), 0.05)
                            for s in range(1, SLOTS + 1)],
                           "tot_decode_done", [f"{V}.Set('tot_decoded', 'yes')"], show=0.05))

    # Load: reset the editor, set focus and markets, add entries one position at a time, then
    # capacity and min profit. The mode switches come before the values, so a switch that
    # converts or resets a value can't undo it; setting the min profit is followed by a second
    # use check in case it switches min profit on.
    # A step's trigger runs on a later frame, during the next step. Most load steps only need the
    # previous step's action to have run, so they take ORDER_STEP.
    # The min profit recheck worker exists only while the use flag differs from the slot, so it
    # must be rebuilt after the min profit is set: that step lasts WORKER_BUILD.
    # The entries take one step per position (states triggered in the same frame don't run in
    # trigger or file order), so each load version adds only the positions it covers.
    for size in LOAD_SIZES:
        steps = [fire("tot_load_reset", "tot_reset", ORDER_STEP)]
        steps += [fire("tot_load_remove", "tot_remove", ORDER_STEP)]
        steps += [fire("tot_load_markets", "tot_markets", ORDER_STEP),
                  fire("tot_load_markets_final", "tot_markets_final", ORDER_STEP)]
        steps += [fire(f"tot_load_add_{i}", f"tot_add_{i}", ORDER_STEP) for i in range(1, size + 1)]
        steps += [fire("tot_load_capacity_mode", "tot_cap_mode", ORDER_STEP),
                  fire("tot_load_capacity", "tot_cap_value", ORDER_STEP),
                  fire("tot_load_min_profit_use", "tot_mp_use", ORDER_STEP),
                  fire("tot_load_min_profit", "tot_mp_value", ORDER_STEP),
                  fire("tot_load_min_profit_recheck", "tot_mp_use", WORKER_BUILD)]
        driver(f"And({LOADING}, {V}.HasValue('tot_lsize', {lit(size)}))",
               chain(steps, "tot_load_done", done=ORDER_STEP))

    # Empties the editor for the load versions, which trigger it: one RemoveGoodsEntry(0) per entry
    # the editor could hold, run in order within the callback.
    w("\t\t\t\t\twidget = {\n")
    w("\t\t\t\t\t\tsize = { 0 0 }\n")
    w("\t\t\t\t\t\tstate = {\n")
    w("\t\t\t\t\t\t\tname = tot_remove\n")
    for _ in range(MAX_ENTRIES):
        w(f"\t\t\t\t\t\t\ton_finish = \"[{tv}.RemoveGoodsEntry('(int32)0')]\"\n")
    w("\t\t\t\t\t\t}\n")
    w("\t\t\t\t\t}\n")

    # Name decoder, run once per slot by the decode steps.
    w("\t\t\t\t\twidget = {\n")
    w("\t\t\t\t\t\tsize = { 0 0 }\n")
    w("\t\t\t\t\t\tstate = {\n")
    w("\t\t\t\t\t\t\tname = tot_decode\n")
    for line in decoder_lines():
        w(f"\t\t\t\t\t\t\ton_finish = \"[{line}]\"\n")
    w("\t\t\t\t\t\t}\n")
    w("\t\t\t\t\t}\n")
    w("\t\t\t\t}\n")

    # Workers exist only while a save, delete or load runs, so the per-goods widgets don't sit
    # in the view. They only act on animations the drivers fire at least 0.3s later.
    w("\t\t\t\twidget = {\n")
    w("\t\t\t\t\tsize = { 0 0 }\n")
    w(f"\t\t\t\t\tvisible = \"[Or({SAVING}, Or({LOADING}, {DELETING}))]\"\n")

    # Fixed keys: focus, market mode (any/groups/custom), group flags, capacity mode, min profit
    # use and sign, number bits, entry markers, saved marker.
    fixed_keys = ["saved", "mode_1", "mode_2", "cap_pct", "mp_use", "mp_neg"]
    for d, _ in DIRECTIONS:
        fixed_keys += [f"{d}_any", f"{d}_groups", f"{d}_custom"] + [f"{d}_{g}" for g, _ in MARKET_GROUPS]
    for name, _ in NUMBERS:
        fixed_keys += [f"{name}_b{k}" for k in range(NUM_BITS)]
    fixed_keys += [f"e{i}_set" for i in range(1, ENTRY_POSITIONS + 1)]
    for key in fixed_keys:
        out.append(worker(5, pinned(lit(key)), "tot_clear", f"{SLOT}.Unpin({lit(key)})"))

    # Name: a delete always clears the stored name; a save replaces it only when a name is typed.
    for p in range(1, NAME_LEN + 1):
        code = f"{V}.Get({code_var(SLOT_NUM, p)})"
        out.append(worker(5, f"And(Or({DELETING}, {TYPED}), Not(StringIsEmpty({code})))", "tot_clear",
                          f"{SLOT}.Unpin(Concatenate('n{p}_c', {code}))"))
        typed = gvar("tot_nk" + "x" * p)
        out.append(worker(5, f"And({TYPED}, {V}.Exists('tot_nk{'x' * p}'))", "tot_write",
                          f"{SLOT}.Pin(Concatenate('n{p}_c', {typed}))"))

    out.append(worker(5, SAVING, "tot_write", f"{SLOT}.Pin('saved')"))
    out.append(worker(5, "EqualTo_int32(TradeOrderLateralView.GetMode, '(int32)1')", "tot_write", f"{SLOT}.Pin('mode_1')"))
    out.append(worker(5, "EqualTo_int32(TradeOrderLateralView.GetMode, '(int32)2')", "tot_write", f"{SLOT}.Pin('mode_2')"))
    for d, dn in DIRECTIONS:
        out.append(worker(5, f"{tv}.GetAny{dn}Market", "tot_write", f"{SLOT}.Pin('{d}_any')"))
        out.append(worker(5, f"{tv}.Get{dn}MarketGroupsActive", "tot_write", f"{SLOT}.Pin('{d}_groups')"))
        out.append(worker(5, f"{tv}.Get{dn}CustomMarketSelection", "tot_write", f"{SLOT}.Pin('{d}_custom')"))
        for g, gn in MARKET_GROUPS:
            out.append(worker(5, f"{tv}.Get{dn}MarketGroup{gn}", "tot_write", f"{SLOT}.Pin('{d}_{g}')"))
    out.append(worker(5, f"{tv}.GetIsPercentage", "tot_write", f"{SLOT}.Pin('cap_pct')"))
    out.append(worker(5, f"{tv}.GetUseMinProfit", "tot_write", f"{SLOT}.Pin('mp_use')"))
    out.append(worker(5, f"LessThan_float({tv}.GetMinProfit, {flt(0)})", "tot_write", f"{SLOT}.Pin('mp_neg')"))
    for name, _ in NUMBERS:
        for k in range(NUM_BITS):
            out.append(worker(5, f"{V}.HasValue('{bit_var(name, k)}', 'y')", "tot_write",
                              f"{SLOT}.Pin({bit_key(name, k)})"))

    # Load: capacity mode and min profit use toggle only when they differ from the slot.
    out.append(worker(5, xor(f"{tv}.GetIsPercentage", pinned(lit('cap_pct'))), "tot_cap_mode", f"{tv}.TogglePercentage"))
    out.append(worker(5, None, "tot_cap_value", f"{tv}.SetAllocatedValue({saved_magnitude('cap')})"))
    out.append(worker(5, xor(f"{tv}.GetUseMinProfit", pinned(lit('mp_use'))), "tot_mp_use", f"{tv}.ToggleUseMinProfit"))
    out.append(worker(5, None, "tot_mp_value", f"{tv}.SetMinProfit({saved_min_profit()})"))

    # Load: focus in one call; Any Market as the baseline, then toggle each group that differs.
    mode = (f"Select_int32({pinned(lit('mode_1'))}, '(int32)1', "
            f"Select_int32({pinned(lit('mode_2'))}, '(int32)2', '(int32)0'))")
    out.append(worker(5, None, "tot_reset", f"{tv}.SetMode({mode})"))
    for d, dn in DIRECTIONS:
        out.append(worker(5, None, "tot_reset", f"{tv}.SetAny{dn}Market('(bool)yes')"))
        for g, gn in MARKET_GROUPS:
            out.append(worker(5, xor(f"{tv}.Get{dn}MarketGroup{gn}", pinned(lit(f'{d}_{g}'))),
                              "tot_markets", f"{tv}.Toggle{dn}MarketGroup{gn}"))
        out.append(worker(5, pinned(lit(f"{d}_custom")), "tot_markets_final", f"{tv}.Set{dn}CustomMarketSelection"))
        out.append(worker(5, pinned(lit(f"{d}_any")), "tot_markets_final", f"{tv}.SetAny{dn}Market('(bool)yes')"))

    for i in range(1, ENTRY_POSITIONS + 1):
        p = f"e{i}_"
        # Clear and load for this position, in a wrapper that exists only during save, delete or
        # load and only while the slot has an entry here, so the goods list below isn't kept
        # while idle. A clear unpins the e<i>_set marker along with the rest, but the trigger's
        # states run before the wrapper is rebuilt.
        gate = f"And(Or({SAVING}, Or({DELETING}, {LOADING})), {pinned(lit(p + 'set'))})"
        w("\t\t\t\t\twidget = {\n")
        w("\t\t\t\t\t\tsize = { 0 0 }\n")
        w(f"\t\t\t\t\t\tdatamodel = \"[DataModelFirst(GetGlobalList('tot_goods'), "
          f"Select_int32({gate}, '(int32)1', '(int32)0'))]\"\n")
        w("\t\t\t\t\t\titem = {\n")
        w("\t\t\t\t\t\t\twidget = {\n")
        w("\t\t\t\t\t\t\t\tsize = { 0 0 }\n")
        # Fixed any-entry keys at this position.
        for key, _, add in ANY_KINDS:
            out.append(worker(8, pinned(lit(p + key)), "tot_clear", f"{SLOT}.Unpin({lit(p + key)})"))
            out.append(worker(8, pinned(lit(p + key)), f"tot_add_{i}", f"{tv}.{add}"))
        # Specific goods at this position, from the script goods list.
        w("\t\t\t\t\t\t\t\twidget = {\n")
        w("\t\t\t\t\t\t\t\t\tsize = { 0 0 }\n")
        w("\t\t\t\t\t\t\t\t\tdatamodel = \"[GetGlobalList('tot_goods')]\"\n")
        w("\t\t\t\t\t\t\t\t\titem = {\n")
        w("\t\t\t\t\t\t\t\t\t\twidget = {\n")
        w("\t\t\t\t\t\t\t\t\t\t\tsize = { 0 0 }\n")
        w("\t\t\t\t\t\t\t\t\t\t\tdatacontext = \"[Scope.GetGoods]\"\n")
        for key, _, add in SPECIFIC_KINDS:
            k = f"Concatenate('{p}{key}_', Goods.GetKey)"
            out.append(worker(11, pinned(k), "tot_clear", f"{SLOT}.Unpin({k})"))
            out.append(worker(11, pinned(k), f"tot_add_{i}", f"{tv}.{add}(Goods.Self)"))
        w("\t\t\t\t\t\t\t\t\t\t}\n")
        w("\t\t\t\t\t\t\t\t\t}\n")
        w("\t\t\t\t\t\t\t\t}\n")
        w("\t\t\t\t\t\t\t}\n")
        w("\t\t\t\t\t\t}\n")
        w("\t\t\t\t\t}\n")
        # Write: the editor's entry at this position, plus a marker for the list's entry count.
        # The entry's workers are built only while saving.
        w("\t\t\t\t\twidget = {\n")
        w("\t\t\t\t\t\tsize = { 0 0 }\n")
        w(f"\t\t\t\t\t\tdatamodel = \"[DataModelSubSpan({tv}.GetGoodsEntries, '(int32){i - 1}', "
          f"Select_int32({SAVING}, '(int32)1', '(int32)0'))]\"\n")
        w("\t\t\t\t\t\titem = {\n")
        w("\t\t\t\t\t\t\twidget = {\n")
        w("\t\t\t\t\t\t\t\tsize = { 0 0 }\n")
        out.append(worker(8, None, "tot_write", f"{SLOT}.Pin('{p}set')"))
        for key, cond, _ in ANY_KINDS:
            out.append(worker(8, cond, "tot_write", f"{SLOT}.Pin({lit(p + key)})"))
        for key, cond, _ in SPECIFIC_KINDS:
            out.append(worker(8, cond, "tot_write", f"{SLOT}.Pin(Concatenate('{p}{key}_', {E}.GetGoods.GetKey))"))
        w("\t\t\t\t\t\t\t}\n")
        w("\t\t\t\t\t\t}\n")
        w("\t\t\t\t\t}\n")

    w("\t\t\t\t}\n")
    return "".join(out)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, encoding="utf-8-sig") as f:
        text = f.read()
    if text.count(ANCHOR) != 1:
        sys.exit(f"anchor found {text.count(ANCHOR)} times, expected 1")
    old, new = TOOLTIP_FIX
    if text.count(old) != 1:
        sys.exit(f"tooltip fix: {old} found {text.count(old)} times, expected 1; check whether the "
                 "game patch changed or fixed the editing card tooltip")
    text = text.replace(old, new, 1)
    block = build_block()
    # A string literal starting with '(' is read as a type cast ('(float)1'), and any other
    # type name fails the whole expression, so only real casts may start with it.
    bad = sorted(set(re.findall(r"'\((?!float\)|int32\)|bool\))[^']*'", block)))
    if bad:
        sys.exit(f"string literals that would be read as casts: {bad}")
    text = text.replace(ANCHOR, ANCHOR + "\n" + block, 1)
    header = ("# Vanilla trade_order_lateral_view.gui plus the Trade Order Templates section.\n"
              "# Generated by tools/generate_trade_order_gui.py; edit the generator, not this file.\n")
    with open(dst, "w", encoding="utf-8-sig", newline="\n") as f:
        f.write(header + text)


if __name__ == "__main__":
    main()
