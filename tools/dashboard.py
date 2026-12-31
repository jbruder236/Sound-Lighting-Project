#!/usr/bin/env python3
"""A terminal remote for the single running Sound Lighting service."""
import argparse
from collections import deque
import math
import re
from pathlib import Path
import tomllib
import time

from rich.text import Text
from rich.table import Table
from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.theme import Theme
from textual.widgets import Button, Collapsible, Footer, Input, Label, Select, Sparkline, Static

from dashboard_data import Backend
from settings import SCENES, VERSION, Settings
from slider import Slider
from palette_preview import scene_label
from spectrum_pane import SpectrumPane
from connection_health import health_lines, link_summary, music_fault
from sound_history import SoundHistory
from timing_stats import TimingStats
from sections import MIN_HZ, MAX_HZ
from color_picker import ColorPicker
from sequence_editor import SequenceEditor
from led_preview import LEDPreview, strip_layout
from dataclasses import asdict


class Dashboard(App):
    TITLE = 'Sound Lighting'
    CSS_PATH = 'dashboard.tcss'
    BINDINGS = [('q', 'quit', 'Quit'), ('c', 'color', 'Color'),
                ('s', 'idle', 'Standby'),
                ('r', 'sound', 'Sound'), ('f', 'frequency', 'Flow')]

    def __init__(self, backend=None):
        super().__init__()
        self.backend = backend or Backend()
        self.displayed = None
        self.slider_pending = {}
        self.slider_saving = False
        self.slider_timer = None
        self.load_omarchy_theme()
        self.history_at = 0
        self.history = deque(maxlen=100)
        self.data = {}
        self.graph = {}
        self.timings = TimingStats()
        try:
            self.initial = self.backend.settings()
        except (OSError, ValueError):
            self.initial = Settings()

    def load_omarchy_theme(self):
        directory = Path.home() / '.local/state/omarchy/current/theme'
        colors = dict(accent='#7aa2f7', cyan='#449dab', background='#1a1b26',
                      foreground='#a9b1d6', lighter_background='#292e42',
                      yellow='#e0af68', green='#9ece6a', red='#f7768e', magenta='#ad8ee6')
        try:
            colors.update(tomllib.loads((directory / 'colors.toml').read_text()))
        except (OSError, ValueError):
            pass
        try:
            btop = dict(re.findall(r'theme\[([a-z_]+)\]="(#[0-9a-fA-F]{6})"',
                                   (directory / 'btop.theme').read_text()))
        except OSError:
            btop = {}
        self.music_colors = [colors[k] for k in ('red', 'yellow', 'green', 'cyan', 'accent', 'magenta')]
        self.register_theme(Theme(name='omarchy', primary=btop.get('hi_fg', colors['accent']),
            secondary=colors['cyan'], accent=colors['magenta'],
            background=btop.get('main_bg', colors['background']),
            foreground=btop.get('main_fg', colors['foreground']),
            surface=btop.get('selected_bg', colors['lighter_background']),
            panel=colors['background'], warning=colors['yellow'], success=colors['green'],
            error=colors['red'], dark=colors.get('mode') != 'light', variables={
                'light-border': btop.get('cpu_box', colors['magenta']),
                'sound-border': btop.get('mem_box', colors['green']),
                'link-border': btop.get('net_box', colors['red']),
                'chart-low': btop.get('cpu_start', colors['cyan']),
                'chart-high': btop.get('cpu_end', colors['magenta']),
            }))
        self.theme = 'omarchy'

    def compose(self) -> ComposeResult:
        with VerticalScroll(id='page'):
            yield Static(f'sound lighting  ·  {VERSION}', id='brand')
            yield Static('Connecting…', id='health')
            with Horizontal(id='panels'):
                with Vertical(id='control-column'):
                    with Vertical(id='controls', classes='panel'):
                        yield Label('light', classes='eyebrow')
                        with Horizontal(classes='row', id='mode-buttons'):
                            yield Button('Standby', compact=True, id='mode-idle')
                            yield Button('Sound', compact=True, id='mode-sound')
                        with Vertical(id='effect-controls'):
                            yield Label('Effect')
                            with Horizontal(classes='row'):
                                yield Button('Flow', compact=True, id='frequency-flow')
                                yield Button('Warble', compact=True, id='frequency-warble')
                            with Horizontal(classes='row'):
                                yield Button('Punch', compact=True, id='frequency-punch')
                                yield Button('Sections', compact=True, id='frequency-sections')
                            yield Static('', id='effect-hint', classes='muted')
                            with Vertical(id='punch-control'):
                                yield Label('Punch · gentle ↔ vivid')
                                yield Slider(self.initial.punch, id='punch-slider',
                                             tooltip='Live intensity · fast attack at every setting')
                            with Vertical(id='sections-rate-control'):
                                yield Label(f'Sample rate · {MIN_HZ}–{MAX_HZ} Hz')
                                yield Slider(self.initial.sections_hz, id='sections-rate-slider',
                                             minimum=MIN_HZ, maximum=MAX_HZ, unit=' Hz',
                                             tooltip='Samples the smoothly changing color · higher rates move it faster along the strip')
                        with Vertical(id='palette-controls'):
                            yield Label('Palette', id='palette-label')
                            with Horizontal(classes='row', id='palette-entry'):
                                yield Select([(scene_label(s, self.initial), s) for s in SCENES if s != 'spectrum'],
                                             allow_blank=False, value=self.initial.scene, compact=True, id='scene')
                                yield Button('Color…', compact=True, id='pick-color')
                            with Vertical(id='combo-controls'):
                                yield Label('Saved color combo')
                                yield Select([(combo.name, combo.name) for combo in self.initial.combos],
                                             allow_blank=False, value=self.initial.combo, compact=True, id='combo')
                                with Horizontal(classes='row'):
                                    yield Button('Edit combo…', compact=True, id='edit-combo')
                                    yield Button('New combo…', compact=True, id='new-combo')
                        yield Label('Brightness', id='brightness-label')
                        yield Slider(round(self.initial.brightness / 255 * 100), id='brightness-slider',
                                     tooltip='Master level · Flow can pulse below this · silence dims · Shift-drag fine · arrows ±1 · wheel ±2 · PgUp/PgDn ±10 · Esc cancels drag')
                        with Vertical(id='white-control'):
                            yield Label('White · warm ↔ cool')
                            yield Slider(self.initial.white, id='white-slider', gradient=('#ff7828', '#bedcff'),
                                         tooltip='Moving this selects steady White. RGB tint, not calibrated Kelvin.')
                        yield Static('', id='saved', markup=False)
                    with Vertical(id='standby-preview', classes='panel'):
                        yield Label('strip · live output', classes='eyebrow')
                        yield Static('Colors boosted for clarity · one cell = one LED block', classes='muted')
                        yield LEDPreview(id='standby-leds')
                    with Vertical(id='stats-panel', classes='panel'):
                        yield Label('timing · milliseconds', classes='eyebrow')
                        yield Static('', id='timing-stats')
                    with Vertical(classes='panel', id='connection'):
                        yield Label(f"IP · SSH · {getattr(self.backend, 'host', 'Pi')}", classes='eyebrow')
                        yield Static('', id='path-health', markup=False)
                        with Collapsible(title='Diagnostics', collapsed=True, id='diagnostics'):
                            yield Static('', id='detail-health', markup=False)
                            yield Static('', id='runtime', markup=False)
                with Vertical(id='telemetry-column'):
                    yield SpectrumPane(id='spectrum-pane', classes='panel')
                    with Vertical(id='monitor', classes='panel'):
                        yield Label('Bluetooth audio · Pi input', classes='eyebrow')
                        yield Static('Checking route…', id='route', markup=False)
                        yield Static('Waiting for telemetry', id='level')
                        yield SoundHistory(list(self.history), id='wave')
                        yield Static('RMS · 20s · midpoint = average', classes='muted')
                        yield Static('', id='capture', markup=False)
        yield Footer()

    def on_mount(self):
        for name, tip in dict(flow='Flow · broad, softly moving bands of color', warble='Warble · gentle ripples from the center of each strip', punch='Punch · musical colors with adjustable intensity', sections='Sections · smooth musical color contours traveling along each strip').items():
            self.query_one('#frequency-' + name).tooltip = tip
        self.query_one('#wave').tooltip = '20-second rolling RMS average at half-height · twice average at the top · numeric RMS unchanged'
        self.query_one('#timing-stats').tooltip = ('Now / moving average over the last 10 seconds of observed samples. '
            'FFT compute: laptop analysis time. FFT SSH round trip: send to receiver acknowledgement. '
            'Pi FFT data age: time since Pi received its latest FFT packet, plus dashboard cache time. '
            'These do not measure sound-to-light latency. Missing samples are not zeroes.')
        if hasattr(self.backend, 'run'):
            self.run_worker(self.backend.run(), name='Pi connection')
        self.sync_controls()
        self.refresh_status()
        self.refresh_audio()
        self.set_interval(.2, self.refresh_status)
        self.set_interval(.05, self.refresh_spectrum)
        self.set_interval(5, self.refresh_audio)
        self.query_one('#scene').focus()

    def on_resize(self, event):
        self.query_one('#panels').set_class(event.size.width < 80, 'narrow')

    async def on_unmount(self):
        if hasattr(self.backend, 'close'):
            await self.backend.close()

    def on_descendant_blur(self, event):
        if isinstance(event.widget, Slider):
            self.call_after_refresh(self.sync_controls, keep_draft=True)

    def sync_controls(self, keep_draft=False):
        if not self.is_running or not self.query('#page'):
            return
        try:
            config = self.backend.settings()
        except (OSError, ValueError) as error:
            self.message(str(error))
            return
        previous = self.displayed
        self.displayed = config
        if previous is not None and previous.behavior != config.behavior:
            self.timings = TimingStats()
            self.history.clear()
            self.history_at = 0
        if previous is None or (previous.color, previous.combos, previous.combo) != (config.color, config.combos, config.combo):
            picker = self.query_one('#scene', Select)
            with picker.prevent(Select.Changed):
                picker.set_options([(scene_label(s, config), s) for s in SCENES if s != 'spectrum'])
            picker = self.query_one('#combo', Select)
            with picker.prevent(Select.Changed):
                picker.set_options([(combo.name, combo.name) for combo in config.combos])
        for name, value in [('scene', config.scene), ('combo', config.combo)]:
            widget = self.query_one('#' + name, Select)
            with widget.prevent(Select.Changed):
                widget.value = value
        for widget in self.query('#controls Button, #controls Input, #controls Select, #controls Slider, #spectrum-pane Button, #spectrum-pane Slider'):
            widget.disabled = not self.backend.controls_available
        if not self.slider_pending and not self.slider_saving:
            for name, value in [('brightness', round(config.brightness / 255 * 100)), ('white', config.white), ('punch', config.punch), ('sections-rate', config.sections_hz)]:
                slider = self.query_one('#' + name + '-slider', Slider)
                if not slider.dragging and not slider.has_focus:
                    slider.value = value
        self.show_choices(config)
        if self.backend.readonly:
            self.message('Read-only')

    def show_choices(self, config):
        sound = config.behavior == 'sound'
        self.query_one('#panels').set_class(not sound, 'standby')
        for value in ('idle', 'sound'):
            self.query_one('#mode-' + value, Button).variant = 'primary' if config.behavior == value else 'default'
        self.query_one('#effect-controls').display = sound
        self.query_one('#palette-controls').display = not sound
        self.query_one('#combo-controls').display = not sound and config.scene == 'sequence'
        self.query_one('#standby-preview').display = not sound
        for value in ('flow', 'warble', 'punch', 'sections'):
            self.query_one('#frequency-' + value, Button).variant = 'primary' if config.frequency_style == value else 'default'
        self.query_one('#effect-hint', Static).update(dict(flow=f'Motion {config.flow_motion}% · Pulse {config.flow_pulse}%', warble='Center-out ripples', punch='Adjustable contrast', sections=f'Blended colors · {config.sections_hz} samples/s')[config.frequency_style])
        for name in ('spectrum-pane', 'stats-panel', 'monitor'):
            self.query_one('#' + name).display = sound
        self.query_one('#telemetry-column').display = sound
        self.query_one('#punch-control').display = sound and config.frequency_style == 'punch'
        self.query_one('#sections-rate-control').display = sound and config.frequency_style == 'sections'
        self.query_one('#white-control').display = not sound and config.scene == 'workshop'
        self.refresh_bindings()

    def check_action(self, action, parameters):
        mode = getattr(getattr(self, 'displayed', None), 'behavior', None)
        if action in ('color', 'sound'):
            return mode == 'idle'
        if action in ('frequency', 'idle'):
            return mode == 'sound'
        return True

    def message(self, text):
        self.query_one('#saved', Static).update(text)
        self.query_one('#saved').display = bool(text)

    @work(group='controls')
    async def save(self, **values):
        try:
            await self.backend.apply(**values)
        except (OSError, ValueError) as error:
            self.message(str(error))
            return
        self.sync_controls()
        self.message('Saved')

    @on(Select.Changed, '#scene, #combo')
    def select_changed(self, event):
        if event.value is Select.NULL or event.value != event.select.value:
            return
        try:
            if getattr(self.backend.settings(), event.select.id) == event.value:
                return
        except (OSError, ValueError) as error:
            self.message(str(error))
            return
        changes = {event.select.id: event.value}
        if event.select.id == 'combo':
            changes.update(scene='sequence', color_source='palette')
        self.save(**changes)

    @on(Slider.Changed)
    def slider_changed(self, event):
        if not self.backend.controls_available:
            return
        if event.slider.id == 'brightness-slider':
            self.slider_pending['brightness'] = round(event.value * 255 / 100)
        elif event.slider.id == 'white-slider':
            self.slider_pending.update(white=event.value, scene='workshop', color_source='palette')
        elif event.slider.id == 'punch-slider':
            self.slider_pending['punch'] = event.value
        elif event.slider.id == 'sections-rate-slider':
            self.slider_pending['sections_hz'] = event.value
        if event.final and not self.slider_saving:
            if self.slider_timer:
                self.slider_timer.stop()
                self.slider_timer = None
            self.save_sliders()
        elif not self.slider_timer and not self.slider_saving:
            self.slider_timer = self.set_timer(.12, self.save_sliders)

    @work(group='sliders')
    async def save_sliders(self):
        # One acknowledged write at a time; retain only the newest drag values.
        self.slider_timer = None
        if self.slider_saving or not self.slider_pending:
            return
        if not self.backend.controls_available:
            self.slider_pending.clear()
            return
        self.slider_saving = True
        try:
            values, self.slider_pending = self.slider_pending, {}
            await self.backend.apply(**values)
            self.message('Saved')
        except (OSError, ValueError) as error:
            self.slider_pending.clear()  # Never replay a disconnected edit later.
            self.message(str(error))
        finally:
            self.slider_saving = False
            if self.slider_pending and self.is_running:
                self.slider_timer = self.set_timer(.12, self.save_sliders)
            self.sync_controls()

    def on_button_pressed(self, event):
        actions = {'pick-color': self.action_color, 'edit-combo': self.edit_combo,
                   'new-combo': lambda: self.edit_combo(new=True)}
        name = event.button.id or ''
        if name.startswith('mode-'):
            self.save(behavior=name.removeprefix('mode-'))
        elif name.startswith('frequency-'):
            self.save(color_source='spectrum', frequency_style=name.removeprefix('frequency-'))
        elif name in actions:
            actions[name]()

    def action_idle(self):
        if not isinstance(self.screen, ModalScreen):
            self.save(behavior='idle')

    def action_sound(self):
        if not isinstance(self.screen, ModalScreen):
            self.save(behavior='sound')

    def action_frequency(self):
        if not isinstance(self.screen, ModalScreen) and self.displayed and self.displayed.behavior == 'sound':
            self.save(color_source='spectrum', frequency_style='flow')

    def action_color(self):
        if (not self.backend.controls_available or isinstance(self.screen, ModalScreen)
                or not self.displayed or self.displayed.behavior != 'idle'):
            return
        try:
            color = self.backend.settings().color
        except (OSError, ValueError) as error:
            self.message(str(error))
            return
        self.push_screen(ColorPicker(color), self.color_chosen)

    def color_chosen(self, color):
        if color is not None:
            self.save(scene='custom', color=color, color_source='palette')

    def edit_combo(self, new=False):
        if not self.backend.controls_available or isinstance(self.screen, ModalScreen):
            return
        try:
            config = self.backend.settings()
        except (OSError, ValueError) as error:
            self.message(str(error))
            return
        original = None if new else config.selected_combo
        blocks, strips, known = strip_layout(self.backend.status())
        def chosen(combo):
            if combo is not None:
                self.save_combo(original, combo)
        self.push_screen(SequenceEditor(original, blocks, strips, known,
                                        [combo.name for combo in config.combos]), chosen)

    @work(group='controls')
    async def save_combo(self, original, combo):
        try:
            config = self.backend.settings()
            combos = list(config.combos)
            if original is not None:
                if original not in combos:
                    raise ValueError('This combo changed while editing. Reopen it to edit the latest version.')
                combos[combos.index(original)] = combo
            else:
                combos.append(combo)
            await self.backend.apply(combos=[asdict(item) for item in combos], combo=combo.name,
                                     scene='sequence', color_source='palette', behavior='idle')
        except (OSError, ValueError) as error:
            self.message(str(error))
            return
        self.sync_controls()
        self.message('Combo saved')

    def refresh_spectrum(self):
        if not self.is_running or not self.query('#page'):
            return
        pane = self.query_one(SpectrumPane)
        if pane.display:
            pane.show_status(self.backend.status())

    def refresh_status(self):
        if not self.is_running or not self.query('#page'):
            return
        self.data = d = self.backend.status()
        blocks, strips, known = strip_layout(d)
        self.query_one('#standby-leds', LEDPreview).show_colors(
            d.get('strip_preview', []) if not d.get('stale', True) and known else [], blocks, strips,
            'Live output unavailable' if d.get('stale', True) else 'Full strip preview requires the updated Pi engine')
        sound = getattr(self.displayed, 'behavior', None) == 'sound'
        self.query_one('#path-health', Static).update(link_summary(d, sound))
        self.query_one('#detail-health', Static).update(health_lines(d | {'audio_graph': d.get('audio_graph', self.graph)}) if sound else
            d.get('control_error', '') if not d.get('control_connected', not d.get('stale', True)) else 'Control connection healthy')
        if sound:
            self.timings.update(d)
            table = Table(box=None, expand=True, padding=(0, 1), pad_edge=False)
            table.add_column('Metric')
            table.add_column('Now', justify='right')
            table.add_column('10s avg', justify='right')
            for label, current, average in self.timings.rows():
                table.add_row(label, '—' if current is None else f'{current:.2f}',
                              '—' if average is None else f'{average:.2f}')
            self.query_one('#timing-stats', Static).update(table)
        stale = d['stale']
        self.query_one('#connection').tooltip = self.backend.connection_text
        if hasattr(self.backend, 'available') and not self.backend.available:
            self.query_one('#route', Static).update(self.backend.error)
        elif hasattr(self.backend, 'graph') and self.backend.graph != self.graph:
            self.refresh_audio()
        for widget in self.query('#controls Button, #controls Input, #controls Select, #controls Slider, #spectrum-pane Button, #spectrum-pane Slider'):
            widget.disabled = not self.backend.controls_available
        if not isinstance(self.screen, ModalScreen) and not isinstance(self.focused, Input):
            try:
                if self.backend.settings() != self.displayed:
                    self.sync_controls(keep_draft=True)
            except (OSError, ValueError):
                pass
        fault = music_fault(d) if sound else None
        self.query_one('#health', Static).update(Text(
            '● ' + fault if fault else
            '● OFFLINE · awaiting telemetry' if stale else
            f"● LIVE   {d.get('frequency_style', 'flow').upper() if d.get('effect_active', d.get('spectrum_active')) else d.get('scene', '?').upper()}  · {d.get('brightness_percent', '?')}%",
            style=(self.current_theme.warning or '#ffbf69') if stale or fault else
                  (self.current_theme.success or '#6ee7c4')))
        rms = 0 if stale else d.get('rms', 0)
        db = max(-60, 20 * math.log10(max(rms, 0.000001)))
        self.query_one('#level', Static).update('— dBFS' if stale else f'{db:5.1f} dBFS   /   RMS {rms:.4f}')
        tick = int(time.monotonic() * 5)
        if tick > self.history_at:
            # Interpolate a brief scheduling gap, not a false silence spike.
            # Long gaps and unavailable telemetry stay blank.
            missed = min(99, max(0, tick-self.history_at-1)) if self.history_at else 0
            previous = self.history[-1] if self.history else 0.
            self.history.extend(
                previous + (rms-previous) * (i+1)/(missed+1)
                if not stale and missed <= 2 else 0. for i in range(missed))
            self.history.append(rms)
            self.history_at = tick
        self.query_one('#wave', Sparkline).data = list(self.history)
        self.query_one('#capture', Static).update('Capture —' if stale else
            f"PCM {d.get('audio', '?')} · {d.get('sample_rate', 48000) / 1000:g} kHz mono" +
            (f" · retries {d.get('capture_retries')}" if d.get('capture_retries') else '') +
            (f" · clipped {d.get('clipped_blocks')}" if d.get('clipped_blocks') else ''))
        self.refresh_spectrum()
        frame_age = d.get('audio_age_seconds')
        age_text = 'no frames yet' if frame_age is None else f'frame {frame_age}s'
        self.query_one('#runtime', Static).update('Engine —' if stale else
            f"Up {d.get('uptime_seconds', 0) / 3600:.1f}h · PID {d.get('pid', '?')} · "
            f"recorder {d.get('recorder_pid') or 'waiting'} · {age_text}")
        if d.get('settings_error'):
            self.message('Engine rejected settings: ' + d['settings_error'])

    @work(exclusive=True, group='audio')
    async def refresh_audio(self):
        graph = await self.backend.audio(self.data.get('target', 'lighting_audio'))
        self.graph = graph
        text = graph.get('error')
        if not text:
            text = (f"{', '.join(graph['routed'])} → lighting_audio" if graph['routed'] else
                    'Bluetooth connected · audio route missing' if graph['peers'] else 'Bluetooth disconnected')
            if not graph['sink']:
                text += ' · lighting_audio sink missing'
        if self.is_running and self.query('#route'):
            self.query_one('#route', Static).update(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', default='/etc/sound-lighting.json')
    parser.add_argument('--status-file', default='/run/sound-lighting/status.json')
    parser.add_argument('--audio-user', default='pi')
    parser.add_argument('--read-only', action='store_true')
    parser.add_argument('--host', help='Run locally and reconnect to this Pi SSH alias automatically')
    parser.add_argument('--remote-repo', default='/home/pi/Sound-Lighting-Project')
    args = parser.parse_args()
    if args.host:
        from remote_backend import RemoteBackend
        backend = RemoteBackend(args.host, args.remote_repo, args.read_only)
    else:
        backend = Backend(args.config, args.status_file, args.audio_user, args.read_only)
    Dashboard(backend).run()


if __name__ == '__main__':
    main()
