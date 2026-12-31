"""PipeWire estimates must describe the current Garage output, not a different sink."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from playback_latency import garage_latency, playback_latency, BOSE_COMBINED


class PlaybackTests(unittest.TestCase):
    def setUp(self):
        self.default = {'subject': 0, 'key': 'default.audio.sink', 'value': {'name': BOSE_COMBINED}}
        self.timing = {'direction': 'Input', 'minNs': 141167799, 'maxNs': 141167799,
                       'minQuantum': 0., 'maxQuantum': 0., 'minRate': 0, 'maxRate': 0}
        self.info = {'state': 'running', 'params': {'Latency': [self.timing]},
                     'props': {'node.name': BOSE_COMBINED, 'media.class': 'Audio/Sink'}}
        self.objects = [{'type': 'PipeWire:Interface:Metadata', 'metadata': [self.default]},
                        {'type': 'PipeWire:Interface:Node', 'info': self.info}]

    def test_only_fixed_input_estimates_on_active_default(self):
        self.assertEqual(garage_latency(self.objects), {'route': 'Bose + Pi', 'ms': 141.2})
        self.info['state'] = 'suspended'
        self.assertIsNone(garage_latency(self.objects))
        self.info['state'] = 'running'
        self.default['value'] = {'name': 'other'}
        self.assertIsNone(garage_latency(self.objects))

    def test_missing_variable_and_zero_delays_stay_unknown(self):
        for changes in ({'direction': 'Output'}, {'maxRate': 512}, {'minQuantum': 1.},
                        {'maxNs': 121}, {'minNs': 0, 'maxNs': 0}):
            with patch.dict(self.timing, changes):
                self.assertIsNone(garage_latency(self.objects))
        self.assertIsNone(garage_latency([]))
        with patch('playback_latency.subprocess.check_output', side_effect=FileNotFoundError):
            self.assertIsNone(playback_latency())
