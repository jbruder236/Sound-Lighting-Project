import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('audio_link', Path(__file__).resolve().parents[1] / 'tools/connect_garage_audio.py')
link = importlib.util.module_from_spec(spec)
spec.loader.exec_module(link)


class AudioLinkTests(unittest.TestCase):
    def test_pi_reconnection_does_not_replace_homepod_output(self):
        bt = 'bluez_output.AA_BB_CC_DD_EE_FF.1'
        sinks = [{'name': name, 'index': index, 'mute': False}
                 for index, name in enumerate(('wired', link.COMBINED))]
        modules = [{'name': 'module-combine-sink',
                    'argument': f'sink_name=garage_dual slaves=wired,{bt}'}]
        calls = []
        def command(*args):
            calls.append(args)
            if args[:2] == ('pactl', 'get-default-sink'):
                return link.HOMEPOD_COMBINED
            if args[:2] == ('pactl', 'set-card-profile'):
                sinks.append({'name': bt, 'index': 3, 'mute': False})
            return ''
        def listing(kind):
            return {'sinks': sinks, 'modules': modules,
                    'cards': [{'name': 'bluez_card.AA_BB_CC_DD_EE_FF',
                               'profiles': {'a2dp-sink': {}}}]}[kind]
        with patch.object(link, 'listing', listing), patch.object(link, 'call', command):
            link.ensure_audio('AA:BB:CC:DD:EE:FF', 'wired', select_output=False)
        self.assertTrue(any(c[:2] == ('pactl', 'set-card-profile') for c in calls))
        self.assertFalse(any(c[:2] in (('pactl', 'set-default-sink'),
                                      ('pactl', 'move-sink-input')) for c in calls))

    def test_lighting_follows_garage_output_without_moving_other_recorders(self):
        for target in (link.COMBINED, link.HOMEPOD_COMBINED, link.BOSE_COMBINED):
            with self.subTest(target=target):
                sources = [{'name': target + '.monitor', 'index': 42}]
                streams = [
                    {'index': 1, 'source': 10, 'properties': {'application.name': 'Sound Lighting Spectrum'}},
                    {'index': 2, 'source': 10, 'properties': {'application.name': 'Other recorder'}},
                    {'index': 3, 'source': 42, 'properties': {'application.name': 'Sound Lighting Spectrum'}},
                ]
                with patch.object(link, 'listing', side_effect=lambda kind:
                                  sources if kind == 'sources' else streams), \
                        patch.object(link, 'call') as command:
                    link.sync_spectrum_monitor(target)
                    link.sync_spectrum_monitor('unrelated_output')
                command.assert_called_once_with('pactl', 'move-source-output', '1', target + '.monitor')

    def test_background_repair_preserves_other_selected_output(self):
        bt = 'bluez_output.AA_BB_CC_DD_EE_FF.1'
        sinks = [{'name': name, 'index': index, 'mute': False}
                 for index, name in enumerate(('wired', bt, link.COMBINED))]
        module = {'name': 'module-combine-sink',
                  'argument': f'sink_name=garage_dual slaves=wired,{bt}'}
        with patch.object(link, 'listing', side_effect=lambda kind:
                          sinks if kind == 'sinks' else [module]), \
                patch.object(link, 'call', return_value='garage_homepod_pi\n') as command:
            link.ensure_audio('AA:BB:CC:DD:EE:FF', 'wired', select_output=False)
        command.assert_called_once_with('pactl', 'get-default-sink')

    def test_rebuilds_when_bluetooth_endpoint_changes(self):
        module = {'argument': 'sink_name=garage_dual slaves=wired,bluez.1'}
        self.assertTrue(link.module_matches(module, 'wired', 'bluez.1'))
        self.assertFalse(link.module_matches(module, 'wired', 'bluez.2'))

    def test_only_owns_named_combined_sink(self):
        unrelated = {'name': 'module-combine-sink', 'argument': 'sink_name=another slaves=a,b'}
        own = {'name': 'module-combine-sink', 'argument': 'sink_name=garage_dual slaves=a,b'}
        self.assertEqual(link.combined_module([unrelated, own]), own)
        self.assertIsNone(link.combined_module([unrelated]))

    def test_mute_and_unmute_follow_physical_output_without_volume_changes(self):
        states = {'wired': False, link.COMBINED: False, 'bluez_output.AA_BB_CC_DD_EE_FF.1': False}
        calls = []
        def command(*args):
            calls.append(args)
            self.assertEqual(args[:2], ('pactl', 'set-sink-mute'))
            states[args[2]] = args[3] == '1'
        def sinks(kind):
            return [{'name': name, 'mute': mute} for name, mute in states.items()]
        with patch.object(link, 'listing', sinks), patch.object(link, 'call', command):
            previous = dict(states)
            states['wired'] = True
            previous = link.sync_mute('AA:BB:CC:DD:EE:FF', 'wired', previous)
            self.assertTrue(all(states.values()))
            states[link.COMBINED] = False
            previous = link.sync_mute('AA:BB:CC:DD:EE:FF', 'wired', previous)
            self.assertFalse(any(states.values()))
            link.sync_mute('AA:BB:CC:DD:EE:FF', 'wired', previous)
            self.assertEqual(len(calls), 4)
