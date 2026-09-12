"""Plain-language health for the two independent audio/SSH paths."""
import time

# The heartbeat is written and read at 5 Hz. Allow both sampling intervals
# before calling capture stalled; the sender's raw PCM cutoff remains 150 ms.
CAPTURE_DISPLAY_GRACE = .6


def link_summary(data, sound=True):
    connected = data.get('control_connected', not data.get('stale', True))
    lines = ['Control: ' + ('connected' if connected else 'offline · ' + data.get('control_error', 'waiting for Pi'))]
    lines.append('Engine: ' + ('unknown' if not connected else 'status stale' if data.get('stale', True) else 'running'))
    if not sound:
        return '\n'.join(lines)
    publisher = data.get('publisher')
    if publisher is not None:
        if not publisher.get('fresh'):
            lines.append('FFT sender: ' + publisher.get('problem', 'unavailable'))
        else:
            state = publisher.get('transport', 'unknown')
            lines.append('FFT delivery: ' + {'receiving': 'acknowledged', 'delayed': 'late packet rejected',
                         'connecting': 'connecting', 'retrying': 'reconnecting · see Diagnostics'}.get(state, state))
            if publisher.get('rejected') or publisher.get('reconnects'):
                lines.append(f"Late {publisher.get('rejected', 0)} · reconnects {publisher.get('reconnects', 0)}")
    lines.append('Pi FFT feed: ' + ('unknown while control SSH is offline' if not connected else
                 'fresh' if data.get('spectrum') == 'receiving' else data.get('spectrum_reason', 'missing or expired')))
    events = (publisher or {}).get('events', [])
    if events:
        lines.append('Last FFT fault ' + time.strftime('%H:%M:%S', time.localtime(events[0]['at'])) + ' · Diagnostics')
    if data.get('control_last_fault'):
        lines.append('Last control fault ' + time.strftime('%H:%M:%S', time.localtime(data['control_last_fault']['at'])) + ' · Diagnostics')
    return '\n'.join(lines)

def music_fault(data, now=None):
    now = time.monotonic() if now is None else now
    if data.get('control_connected') is False:
        return 'Dashboard SSH offline — Pi receipt unknown; see Link'
    publisher = data.get('publisher')
    if publisher is not None:
        if not publisher.get('fresh'):
            return publisher.get('problem', 'Publisher health unavailable')
        if publisher.get('capture') != 'receiving':
            return 'Laptop audio capture unavailable — see Link for the capture error'
        if now - publisher.get('capture_at', 0) > CAPTURE_DISPLAY_GRACE:
            return 'Laptop audio capture stalled — no fresh PCM samples'
        if publisher.get('transport') == 'retrying':
            return 'FFT SSH reconnecting — ' + publisher.get('transport_error', 'see Link')
        if publisher.get('transport') == 'connecting':
            return 'FFT SSH connecting — waiting for Pi receiver startup'
        if publisher.get('transport') == 'delayed':
            return 'Pi rejected a delayed FFT packet — refreshing on the same SSH link'
        if now - publisher.get('ack_at', 0) > .75:
            return 'FFT delivery delayed — no recent Pi acknowledgement'
    if data.get('spectrum') != 'receiving':
        return data.get('spectrum_reason', 'Pi FFT feed missing or expired — receipt details unavailable from this Pi version')
    return None


def health_lines(data, now=None):
    now = time.monotonic() if now is None else now
    lines = []
    publisher = data.get('publisher')
    if publisher is not None:
        if not publisher.get('fresh'):
            lines.append('Laptop publisher: ' + publisher.get('problem', 'health unknown'))
        else:
            age = max(0, now - publisher.get('capture_at', now))
            capture = publisher.get('capture', 'unknown')
            if capture == 'receiving':
                capture = f'{"live" if age <= CAPTURE_DISPLAY_GRACE else "stalled"} · {age * 1000:.0f} ms since PCM'
            else:
                capture += ' · ' + publisher.get('capture_error', 'opening audio monitor')
            lines.append(f"Laptop audio: {capture} · {publisher.get('target')}.monitor")
            if publisher.get('fft_at'):
                lines.append(f"Laptop FFT: {publisher.get('fft_ms', 0):g} ms compute · analyzed {max(0, now-publisher['fft_at']):.1f}s ago")
            else:
                lines.append('Laptop FFT: waiting for audio and receiver connection')
            transport = publisher.get('transport', 'unknown')
            if transport == 'receiving':
                age = max(0, now - publisher.get('ack_at', now))
                transport = f'{"acknowledged" if age < .75 else "ack delayed"} {age:.1f}s ago · RTT {publisher.get("ssh_rtt_ms", 0):g} ms'
            elif transport == 'retrying':
                transport = f'retry in {max(0, publisher.get("retry_at", now)-now):.0f}s · {publisher.get("transport_error", "SSH failed")}'
            lines.append('FFT → Pi over SSH: ' + transport)
            lines.append(f"Publisher totals: {publisher.get('accepted', 0)} accepted · {publisher.get('rejected', 0)} late · {publisher.get('reconnects', 0)} reconnects · {publisher.get('capture_retries', 0)} capture retries")
    connected = data.get('control_connected', True)
    control_age = data.get('control_age_ms')
    if not connected:
        lines.append('Dashboard SSH: offline · ' + data.get('control_error', 'connection unavailable'))
    else:
        lines.append('Dashboard SSH: connected' + (f' · snapshot {control_age} ms ago' if control_age is not None else ' / local dashboard'))
    if not connected:
        lines.extend(['Pi FFT receipt: unknown while dashboard SSH is offline',
                      'Pi engine / Bluetooth audio: unknown while dashboard SSH is offline'])
    else:
        lines.append('Pi FFT receipt: ' + data.get('spectrum_reason',
            'fresh' if data.get('spectrum') == 'receiving' else 'missing or expired; update Pi for details'))
        lines.append('Pi engine: ' + ('status missing or stale · inspect addy-bluetooth.service' if data.get('stale', True) else 'running'))
        graph = data.get('audio_graph', {})
        if graph.get('error'):
            bt = 'unknown · ' + graph['error']
        elif graph.get('routed'):
            bt = 'routed to lighting_audio'
        elif graph.get('peers'):
            bt = 'peer connected, but no active audio route'
        elif graph:
            bt = 'disconnected · no connected Pi Bluetooth peer'
        else:
            bt = 'awaiting Pi audio inspection'
        lines.append('Bluetooth → Pi: ' + bt)
        lines.append('Pi audio capture: ' + ('unknown; engine status stale' if data.get('stale', True) else
            'receiving PCM' if data.get('audio') == 'receiving' else 'waiting / retrying; check Bluetooth route and Pi recorder'))
    for event in (publisher or {}).get('events', [])[:2]:
        when = time.strftime('%H:%M:%S', time.localtime(event['at']))
        lines.append(f"Last fault {when} · {event['stage']}: {event['detail']}")
    if data.get('control_last_fault'):
        event = data['control_last_fault']
        when = time.strftime('%H:%M:%S', time.localtime(event['at']))
        lines.append(f"Last dashboard SSH fault {when}: {event['detail']}")
    return '\n'.join(lines)
