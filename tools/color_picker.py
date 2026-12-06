"""Single-color dialog shared by the dashboard and sequence editor."""
from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Static
from settings import Settings


class ColorPicker(ModalScreen[str | None]):
    """A separate window: editing never touches the running lights."""
    BINDINGS = [('escape', 'cancel', 'Cancel')]

    def __init__(self, color, context='Custom scene'):
        super().__init__()
        self.color = color
        self.context = context

    def compose(self) -> ComposeResult:
        with Vertical(id='picker'):
            yield Label('color', classes='eyebrow')
            yield Static(id='swatch')
            yield Label('Hex · #RRGGBB')
            yield Input(self.color, id='hex', max_length=7)
            with Horizontal(classes='row'):
                for name, color in [('Amber', 'ff9646'), ('Rose', 'ff2870'), ('Ice', '00dcca'), ('Violet', '8040ff')]:
                    yield Button(name, id='preset-' + color, compact=True)
            with Horizontal(classes='row'):
                for name, color in [('Gold', 'ffd040'), ('Mint', '46ffb0'), ('Coral', 'ff6046'), ('Blue', '3070ff')]:
                    yield Button(name, id='preset-' + color, compact=True)
            yield Static('', id='color-error')
            with Horizontal(classes='row'):
                yield Button('Cancel', compact=True, id='cancel')
                yield Button('Apply', compact=True, id='save-color', variant='primary')

    def on_mount(self):
        self.preview(self.color)
        self.query_one('#hex', Input).focus()

    def preview(self, value):
        try:
            color = Settings.parse({'color': value}).color
        except ValueError:
            self.query_one('#color-error', Static).update('Enter six hex digits, e.g. #ff9646')
            self.query_one('#save-color', Button).disabled = True
            return
        self.color = color
        self.query_one('#swatch', Static).styles.background = color
        self.query_one('#color-error', Static).update(f'{color.upper()} · {self.context}')
        self.query_one('#save-color', Button).disabled = False

    @on(Input.Changed, '#hex')
    def changed(self, event):
        self.preview(event.value)

    def on_button_pressed(self, event):
        event.stop()
        name = event.button.id
        if name.startswith('preset-'):
            self.query_one('#hex', Input).value = '#' + name.removeprefix('preset-')
        elif name == 'save-color':
            self.dismiss(self.color)
        elif name == 'cancel':
            self.action_cancel()

    def action_cancel(self):
        self.dismiss(None)
