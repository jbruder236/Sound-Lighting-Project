"""One high-contrast cell per addressable block; wrap without sampling."""
from rich.text import Text
from textual.widgets import Static


def preview_color(color):
    """Boost display value while retaining RGB ratios; do not change LED commands."""
    rgb = [int(color[i:i+2], 16) for i in (1, 3, 5)]
    peak = max(rgb)
    return ('#' + ''.join(f'{round(c * 255 / peak):02x}' for c in rgb)) if peak else color


def strip_layout(status):
    blocks, strips = status.get('blocks_per_strip'), status.get('strip_count')
    if type(blocks) is int and 1 <= blocks <= 2000 and type(strips) is int and 1 <= strips <= 2:
        return blocks, strips, True
    return 100, 1, False


class LEDPreview(Static):
    DEFAULT_CSS = 'LEDPreview { height: auto; min-height: 1; background: #080b12; padding: 0 1; }'
    colors = ()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.colors = []
        self.blocks_per_strip = 100
        self.strip_count = 1
        self.empty_message = 'Output unavailable'
        self.tooltip = 'Each colored cell is one addressable LED block; × means off. Preview colors are boosted for readability without changing the lights. Read left to right, then the next numbered row.'

    def show_colors(self, colors, blocks, strips, empty_message='Output unavailable'):
        values = list(colors)
        if (values, blocks, strips, empty_message) == (self.colors, self.blocks_per_strip, self.strip_count, self.empty_message):
            return
        self.colors, self.blocks_per_strip, self.strip_count = values, blocks, strips
        self.empty_message = empty_message
        self.refresh(layout=True)

    def on_resize(self):
        self.refresh(layout=True)

    def render(self):
        text = Text(no_wrap=True)
        if len(self.colors) != self.blocks_per_strip * self.strip_count:
            return Text(self.empty_message, style='dim')
        per_row = max(1, (self.content_size.width - 6) // 3)
        if per_row >= 5:
            per_row = min(25, per_row // 5 * 5)
        for strip in range(self.strip_count):
            if strip:
                text.append('\n')
            text.append(f'Strip {strip + 1} · {self.blocks_per_strip} blocks\n', style='bold #dce4f2')
            colors = self.colors[strip * self.blocks_per_strip:(strip + 1) * self.blocks_per_strip]
            for start in range(0, len(colors), per_row):
                if start:
                    text.append('\n')
                text.append(f'{start+1:4}  ', style='#b7c4d9')
                for color in colors[start:start + per_row]:
                    text.append('× ' if color == '#000000' else '▆▆',
                                style='#dce4f2 on #293449' if color == '#000000' else preview_color(color))
                    text.append(' ', style='on #080b12')
        return text
