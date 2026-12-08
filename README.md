# Trade Order Templates

Adds a Templates section to the trade order editor. Save the order you're editing to one of 20
named slots, then load it into any trade order editor later, in this game or another one.

A template stores:

- goods entries in order (specific goods and the Any entries: any import/export, construction,
  building and pop needs, food import/export), up to 32; with more, Save keeps the first 32 and a
  red warning under the Show templates button says so, even with the list closed
- focus (profit, food, shortage)
- import and export markets: Any Market, market groups (owned, domestic, subject, colonial,
  missing institution) or a custom selection (the selected markets themselves aren't stored)
- capacity, as a percentage or an amount
- minimum profit, and whether it's on

## Using it

Open the trade order editor and click **Show templates**. Each row shows a slot's name and a
summary with Load, Save and Delete buttons; the list scrolls to show them all.

- **Save** stores the editor's current order in that slot. Type a name first to name or rename
  the slot; with the name box empty, Save keeps the slot's name. Saving over a saved slot asks
  for a second click (**Overwrite?**).
- **Load** fills the editor from the slot. Apply the order as usual.
- **Delete** empties the slot after a second click (**Delete?**).

Names can use letters, digits, space, `-`, `_` and `.`, up to 20 characters. Type them; pasting
or editing in the middle of a name can't be tracked, and the panel asks you to clear and retype.

## Where templates live

Templates are stored in `pin_collections.txt` in the game's user folder (next to `mod/` and
`save games/`), one block per slot: `tot_slot_1={ ... }` to `tot_slot_20={ ... }`. They don't
depend on any save, so they carry over to new games. Deleting a slot sets its keys to `no`; the
game has no way to remove a key, so used keys stay in the file.

The list reads the names once per game session. If you edit the file while the game runs and
reload it with `reload_pin_collections`, click **Reset** and open the list again to read them anew.

## Maintenance

The mod replaces the whole vanilla `in_game/gui/trade_order_lateral_view.gui`, because the editor's
data context only exists inside that file. After each game patch, regenerate it from the new
vanilla file:

```
python3 tools/generate_trade_order_gui.py "<game>/game/in_game/gui/trade_order_lateral_view.gui" in_game/gui/trade_order_lateral_view.gui
```

Edit the generator, not the generated file. Any other mod that overrides the same file conflicts
with this one.

After changing the generator, run `python3 tools/simulate_templates.py`. It checks the generated
section without the game (the goods list, names, slots, Save/Load/Delete, row texts, localization
keys, and capacity and min profit round trips) and exits with status 1 if a check fails. Goods
entries and markets still need a check in game.

The generator also fixes one vanilla line: the editing card's tooltip took its market from the
edited order, which a new order doesn't have, and flooded `error.log` on hover. It now uses the
editor's market. If a patch changes that line, the generator stops and says so.

The section's text is in `main_menu/localization/english/trade_order_templates_l_english.yml`.

The goods list the editor uses (`tot_goods`) is built without any other mod:

- on a new game, from the game's `on_game_started_after_lobby`
- on every save load, including saves started without the mod, by the `tot_goods_loader` scripted
  widget (`in_game/gui/tot_goods_loader.gui`). Once the player has a country and the lobby is
  closed, it runs the `tot_refresh_goods` scripted GUI, on the host only.
- if it's still missing, by Show templates (the `tot_fill_goods` scripted GUI). The template list
  stays hidden until the goods list exists, since every save, load and delete step reads it.

## How it works

Trade orders have no script support, so everything happens in the GUI:

- **Storage:** the GUI's pin collections (`Pin('<collection>')`) are the only data a mod can keep
  outside a save. They hold yes/no keys only, written to disk on every change. Keys must be
  lowercase `[a-z0-9_]`; other characters can break the file.
- **Numbers:** the GUI can't turn a float into an integer, so capacity and min profit are stored
  as round(value x 1000) in 24 bit keys. Save works the bits out from the top down in one
  callback, whose lines run in order, each comparing against the bits the lines before it set.
- **Names:** the GUI can't split a string, so the name box tracks keystrokes (new text = old text
  plus one character, or a backspace) and stores each position's character code as a key
  (`n3_c97`). The first time the list opens in a session, it decodes every slot's name into GUI
  variables; Save and Delete decode their own slot again.
- **Entries:** each position stores its entry as a key (`e3_imp_fish`, `e3_need_1`) plus a
  marker (`e3_set`). A position's clear and load workers, including a list of every goods, are
  built only during an action and only for positions in use. Load adds one position per step
  and has a version per 8 positions, so a short template doesn't wait for all 32 steps.
- **Actions:** buttons set a GUI variable that starts a chain of animation states; each step
  triggers worker widgets that read the editor or the slot and call one function.

Engine rules this depends on (EU5 1.4.9):

- `PdxGuiTriggerAllAnimations` on a hidden widget doesn't skip it: the animation waits and plays
  when the widget becomes visible, and triggering another state doesn't cancel it. Workers
  therefore exist only while their condition holds (a one-item `DataModelFirst` with a count of
  1 or 0) instead of being hidden.
- A widget gets no `_show` when its gated parent becomes visible in the same frame, so the
  driver chains sit in an ungated container.
- A string literal starting with `(` is read as a type cast (`'(float)1'`); anything else in
  that position fails the whole expression and the text shows `default`.
- An `ontextedited`, `onclick` or state can hold several lines; they run in order.
- States triggered in the same frame don't run in trigger or file order (seen: the first, then
  the rest in reverse), so anything order-sensitive, such as adding entries, takes one step each.
