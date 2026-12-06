"""Draft color combos with a full-resolution preview; only Apply saves."""
from dataclasses import asdict
from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Static

from color_picker import ColorPicker
from led_preview import LEDPreview
from sequences import ColorCombo, ColorRun, MAX_COLORS, MAX_BLOCKS, hex_color, sequence_colors

NEW_COLORS = ('#ff2870', '#00dcca', '#8040ff', '#ffd040', '#46ffb0', '#3070ff')


class SequenceEditor(ModalScreen[ColorCombo | None]):
    BINDINGS = [('escape', 'cancel', 'Cancel')]

    def __init__(self, combo, blocks=100, strips=1, known=True, existing_names=()):
        super().__init__()
        self.combo = combo
        self.blocks, self.strips, self.known = blocks, strips, known
        self.existing_names = {name.casefold() for name in existing_names if combo is None or name != combo.name}
        self.draft = [asdict(run) for run in combo.colors] if combo else [
            asdict(ColorRun(color, 10)) for color in NEW_COLORS[:2]]
        self.count = len(self.draft)
        self.valid_combo = None
        self.rebuilding = False

    def rows(self):
        for i, run in enumerate(self.draft[:self.count]):
            yield Horizontal(
                Label(str(i + 1), classes='sequence-index'),
                Input(run['color'], id=f'run-color-{i}', max_length=7, compact=True),
                Button('●', id=f'run-pick-{i}', compact=True, tooltip='Choose this color'),
                Button('−', id=f'run-less-{i}', compact=True, tooltip='One fewer LED block in this color'),
                Input(str(run['leds']), id=f'run-leds-{i}', classes='run-leds', type='integer', compact=True,
                      tooltip='Consecutive addressable LED blocks in this color (1–2000)'),
                Button('+', id=f'run-more-{i}', compact=True, tooltip='One more LED block in this color'),
                Button('↑', id=f'run-up-{i}', compact=True, disabled=i == 0, tooltip='Move earlier'),
                Button('↓', id=f'run-down-{i}', compact=True, disabled=i == self.count - 1, tooltip='Move later'),
                Button('×', id=f'run-remove-{i}', compact=True, disabled=self.count == 1, tooltip='Remove color'),
                classes='sequence-row')

    def compose(self) -> ComposeResult:
        with Vertical(id='sequence-editor'):
            yield Label('color combo', classes='eyebrow')
            yield Input(self.combo.name if self.combo else '', placeholder='Name your combo',
                        id='combo-name', max_length=40, compact=True)
            with Horizontal(id='sequence-count-row'):
                yield Label('Number of colors')
                yield Input(str(self.count), id='color-count', type='integer', max_length=2, compact=True)
                yield Button('−', id='fewer-colors', compact=True)
                yield Button('+', id='more-colors', compact=True)
            with VerticalScroll(id='sequence-scroll'):
                with Horizontal(id='all-blocks-row'):
                    yield Label('All block sizes')
                    yield Input('10', id='all-block-size', type='integer', compact=True)
                    yield Button('Set all', id='set-all-blocks', compact=True)
                yield Static(' # Color / hex   Block size   Order', classes='muted')
                with Vertical(id='sequence-rows'):
                    yield from self.rows()
                yield Static('Block size = consecutive LED groups per color. Type a number or use − / +.', classes='muted')
                yield Static('Pattern repeats from block 1 on each strip. The last repeat stops at the strip end.', classes='muted')
                yield Static('', id='sequence-summary', markup=False)
                yield Static('Color preview · boosted · one cell = one LED block', classes='muted')
                yield LEDPreview(id='sequence-preview')
            yield Static('', id='sequence-error', markup=False)
            with Horizontal(classes='row'):
                yield Button('Cancel', id='cancel-sequence', compact=True)
                yield Button('Apply combo', id='apply-sequence', compact=True, variant='primary')

    def on_mount(self):
        self.update_preview()
        self.query_one('#combo-name', Input).focus()

    def capture_rows(self):
        for i in range(self.count):
            colors, leds = self.query(f'#run-color-{i}'), self.query(f'#run-leds-{i}')
            if colors and leds:
                self.draft[i] = {'color': colors.first().value, 'leds': leds.first().value}

    async def rebuild_rows(self):
        self.rebuilding = True
        rows = self.query_one('#sequence-rows')
        await rows.remove_children()
        await rows.mount(*self.rows())
        self.rebuilding = False
        self.update_preview()

    def update_preview(self):
        if not self.is_mounted:
            return
        self.valid_combo = None
        self.query_one('#apply-sequence', Button).disabled = True
        try:
            count = int(self.query_one('#color-count', Input).value)
            if not 1 <= count <= MAX_COLORS:
                raise ValueError(f'Choose 1–{MAX_COLORS} colors')
            if count != self.count:
                return
            colors = []
            for i, run in enumerate(self.draft[:self.count]):
                color = hex_color(run['color'])
                self.query_one(f'#run-pick-{i}', Button).styles.color = color
                try:
                    leds = int(run['leds'])
                except (ValueError, TypeError):
                    raise ValueError(f'Color {i+1}: enter an LED block count (1–2000)') from None
                colors.append({'color': color, 'leds': leds})
            # Validate colors separately so an unnamed new draft still previews.
            combo = ColorCombo.parse({'name': 'Draft', 'colors': colors})
            preview = self.query_one('#sequence-preview', LEDPreview)
            preview.show_colors(sequence_colors(combo, self.blocks, self.strips), self.blocks, self.strips)
            total = sum(run.leds for run in combo.colors)
            repeats, remainder = divmod(self.blocks, total)
            summary = (f'{total} blocks per cycle · {repeats} full repeats + {remainder} blocks per strip'
                       if total <= self.blocks else f'{total} blocks per cycle · only the first {self.blocks} fit on each strip')
            if not self.known:
                summary += '\nStrip size unavailable · assuming 1 × 100 blocks'
            self.query_one('#sequence-summary', Static).update(summary)
            name = self.query_one('#combo-name', Input).value.strip()
            combo = ColorCombo.parse({'name': name, 'colors': colors})
            if name.casefold() in self.existing_names:
                raise ValueError('That combo name is already in use')
            self.valid_combo = combo
        except ValueError as error:
            message = str(error)
            if message.startswith('invalid literal'):
                message = f'Choose 1–{MAX_COLORS} colors'
            self.query_one('#sequence-error', Static).update(message)
            # Do not leave a plausible but outdated preview for invalid runs.
            if self.valid_combo is None and not message.startswith(('Combo name', 'That combo')):
                self.query_one('#sequence-preview', LEDPreview).show_colors([], self.blocks, self.strips, 'Fix the color/count above to preview')
                self.query_one('#sequence-summary', Static).update('')
        else:
            self.query_one('#sequence-error', Static).update('Draft · Apply saves and selects this combo in Standby')
            self.query_one('#apply-sequence', Button).disabled = False

    @on(Input.Changed)
    async def input_changed(self, event):
        event.stop()
        if self.rebuilding or not event.input.is_mounted or event.value != event.input.value:
            return
        if self.query_one('#' + event.input.id) is not event.input:
            return
        if event.input.id == 'color-count':
            try:
                count = int(event.value)
            except ValueError:
                count = 0
            if 1 <= count <= MAX_COLORS and count != self.count:
                self.capture_rows()
                while len(self.draft) < count:
                    self.draft.append({'color': NEW_COLORS[len(self.draft) % len(NEW_COLORS)], 'leds': 10})
                self.count = count
                await self.rebuild_rows()
        elif event.input.id.startswith('run-'):
            _, field, index = event.input.id.split('-')
            self.draft[int(index)]['color' if field == 'color' else 'leds'] = event.value
        self.update_preview()

    async def on_button_pressed(self, event):
        event.stop()
        name = event.button.id or ''
        if name == 'cancel-sequence':
            self.action_cancel()
        elif name == 'apply-sequence':
            self.capture_rows()
            self.update_preview()
            if self.valid_combo:
                self.dismiss(self.valid_combo)
        elif name in ('more-colors', 'fewer-colors'):
            self.query_one('#color-count', Input).value = str(max(1, min(MAX_COLORS,
                self.count + (1 if name == 'more-colors' else -1))))
        elif name == 'set-all-blocks':
            self.set_all_blocks()
        elif name.startswith('run-'):
            _, action, index = name.split('-')
            i = int(index)
            self.capture_rows()
            if action in ('less', 'more'):
                field = self.query_one(f'#run-leds-{i}', Input)
                try:
                    value = int(field.value)
                except ValueError:
                    value = 1
                field.value = str(max(1, min(MAX_BLOCKS, value + (1 if action == 'more' else -1))))
            elif action == 'pick':
                try:
                    color = hex_color(self.draft[i]['color'])
                except ValueError:
                    color = NEW_COLORS[i % len(NEW_COLORS)]
                def chosen(value):
                    if value is not None:
                        self.query_one(f'#run-color-{i}', Input).value = value
                self.app.push_screen(ColorPicker(color, 'Sequence color'), chosen)
            elif action == 'remove' and self.count > 1:
                self.draft.pop(i)
                self.count -= 1
                self.query_one('#color-count', Input).value = str(self.count)
                await self.rebuild_rows()
            elif action in ('up', 'down'):
                j = i + (-1 if action == 'up' else 1)
                if 0 <= j < self.count:
                    self.draft[i], self.draft[j] = self.draft[j], self.draft[i]
                    await self.rebuild_rows()

    @on(Input.Submitted, '#all-block-size')
    def set_all_submitted(self, event):
        event.stop()
        self.set_all_blocks()

    def set_all_blocks(self):
        try:
            value = int(self.query_one('#all-block-size', Input).value)
            if not 1 <= value <= MAX_BLOCKS:
                raise ValueError
        except ValueError:
            self.query_one('#sequence-error', Static).update(f'All block sizes: enter 1–{MAX_BLOCKS}')
            return
        self.capture_rows()
        for i in range(self.count):
            self.draft[i]['leds'] = str(value)
            field = self.query_one(f'#run-leds-{i}', Input)
            with field.prevent(Input.Changed):
                field.value = str(value)
        self.update_preview()

    def action_cancel(self):
        self.dismiss(None)
