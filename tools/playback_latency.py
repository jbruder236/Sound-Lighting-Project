"""Read only the selected Garage sink's reported latency from laptop PipeWire."""
import json
import subprocess

from connect_garage_audio import BOSE_COMBINED, COMBINED, HOMEPOD_COMBINED

ROUTES = {COMBINED: 'AUX + Pi', BOSE_COMBINED: 'Bose + Pi', HOMEPOD_COMBINED: 'HomePod + Pi'}


def garage_latency(objects):
    """Report fixed input latency only. Rate/quantum terms need extra clock data."""
    default = next((item.get('value') for obj in objects if obj.get('type') == 'PipeWire:Interface:Metadata'
                    for item in obj.get('metadata', []) if item.get('subject') == 0
                    and item.get('key') == 'default.audio.sink'), None)
    name = default.get('name') if isinstance(default, dict) else None
    if name not in ROUTES:
        return None
    for obj in objects:
        info = obj.get('info') or {}
        props = info.get('props') or {}
        if props.get('node.name') != name or props.get('media.class') != 'Audio/Sink':
            continue
        if info.get('state') != 'running':
            return None
        for entry in info.get('params', {}).get('Latency', []):
            ns = entry.get('minNs')
            if (entry.get('direction') == 'Input' and type(ns) is int and 0 < ns <= 60_000_000_000
                    and ns == entry.get('maxNs')
                    and not any(entry.get(key) for key in ('minRate', 'maxRate', 'minQuantum', 'maxQuantum'))):
                return {'route': ROUTES[name], 'ms': round(ns / 1e6, 1)}
    return None


def playback_latency():
    try:
        raw = subprocess.check_output(['pw-dump'], stderr=subprocess.DEVNULL, timeout=2)
        return garage_latency(json.loads(raw))
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, AttributeError):
        # Optional on machines without PipeWire, or during an audio graph rebuild.
        return None
