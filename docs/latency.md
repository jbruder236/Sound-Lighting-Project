# Timing the garage

The laptop analyzes the Garage output and sends features to the Pi over SSH.
The speaker plays the same source on a separate path. Studio displays sampled
commands from the Pi. Closing the browser leaves both paths running.

## What changed

In two one-minute runs on December 29, 2026, with **Sound → Flow** at 20%
and one 100-group strip,
the median time a newly observed frame was scheduled to wait on the Pi fell
by **94.6 ms**. The Pi continued rendering at about 60 fps. The shorter buffer
occasionally skips a late analysis or holds the previous one for another tick.

| Measurement | Before | After |
| --- | ---: | ---: |
| Time from Pi receipt to scheduled playback, median | 130.2 ms | 35.6 ms |
| Same interval, 95th percentile | 156.8 ms | 62.8 ms |
| Pi receipt to render start for the selected frame, median | unavailable | 42.7 ms |
| Same interval, 95th percentile | unavailable | 80.0 ms |
| Laptop FFT compute, median | 0.162 ms | 0.163 ms |
| SSH round trip, median | 29.8 ms | 28.3 ms |
| SSH round trip, 95th percentile | 65.3 ms | 64.2 ms |
| Median render rate | 59.9 fps | 59.9 fps |
| Median distinct FFT frames used per second | 59.9 | 58.7 |

The old scheduler started 100 ms after the first arrival, so a delayed first
packet could affect the whole session. The [adaptive scheduler](spectrum.md)
estimates recent arrival jitter. Its target ranged from 54 to 83 ms in this
run. Individual frames can spend less time waiting if they arrive in a burst.

**How the samples were taken.** On the Pi, a read-only probe checked the
atomic spectrum file every 2.5 ms and sampled the newest frame when the file
changed. It recorded 2,581 observations before and 2,681 after. Several frames
can arrive between reads. The scheduled interval is the last frame’s due
time minus `received_at`, using one monotonic clock. A negative value means
an arrival was already late. Each frame carries the publisher’s latest known
round trip. Engine statistics were sampled separately at 4 Hz, 240 times per
run. Rates are rolling 10-second measurements.

**Longer check.** After roughly 40 minutes, the laptop had sent 143,243
packets. The Pi had rejected 160 (0.11%) for arriving with an expired lease.
The sender had also discarded 39 queued frames. The publisher reported zero
SSH reconnects and zero capture retries. The sender count can include
old frames discarded while the initial SSH session connects. These counters
are separate from frames skipped during playback.

## Flow response

Flow now responds to the current FFT while limiting how far each color
boundary can move. With a mixed spectrum switching to bass at constant RMS,
88 of 100 group commands changed on the first 60 Hz tick at 80% brightness.
A sustained note takes longer to spread. At the default speed, a boundary can
cover at most 16% of the strip in one second. See the
[response tests](../tests/test_flow.py) and [Flow settings](spectrum.md#flow--warble--punch).

Two sets of six-band readings (3,916 and 2,535 frames) were replayed separately
at 60 Hz through the former fixed 45% Punch path and through Flow at 16%/s.
For each group and adjacent frame pair, the largest absolute R, G or B change
was measured as a fraction of the full channel range, after sound normalization
and before master brightness and integer rounding. The two runs were pooled
without a transition between them.

| Measurement | Former Flow | Current Flow |
| --- | ---: | ---: |
| Channel change per group, median | 1.02% | 0.39% |
| Channel change per group, 95th percentile | 4.79% | 1.01% |
| Channel change per group, maximum | 12.74% | 2.26% |
| Hue speed, 95th percentile | 181°/s | 37°/s |

On the Pi 4, a separate synthetic benchmark of 600 frames for 100 groups
measured median color calculation time of 4.32 ms before and 0.95 ms after
(4.63 and 1.19 ms at the 95th percentile). It included the shared Punch
state update, color generation, applicable filters and normalization.
It excluded capture, scheduling, LED transmission and disk writes.

A 52-second live check after deployment showed a median 59.8 fps and
59.7 distinct FFT frames/s. The selected frame's time from Pi receipt to
render start was 23.9 ms at the median and 39.4 ms at the 95th percentile.
Network conditions varied between runs. These observations describe commands
and timing inside the renderer. Physical light output and synchronization
with a speaker require a separate measurement.

## Reading Signal

- **Pi receipt → render start** follows the frame the engine actually used,
  including time spent holding it. The latest FFT file can be newer. The timer
  ends before pixel computation and LED transmission.
- **SSH round trip · 10 s p95** shows the time within which about 95% of
  recent acknowledgements returned. It includes the Pi’s work and return trip.
- **PipeWire** shows the fixed latency reported for the active default Garage
  output when available. The Bose route reported **141.2 ms** during the test.
  An idle route or an unsupported latency format gives a dash.

These readings cannot be added to infer sound-to-light alignment. The FFT uses
a 42.7 ms window updated every 16.7 ms. Capture buffering, speaker processing,
light response and where you listen also affect what you perceive.

### Compare two readings

In **Signal → Garage hardware → Compare timing**, let Sound run for 10 seconds,
then choose **Pin baseline**. Change one thing, let the connection settle and
give the new route at least 10 seconds. The live column rolls forward alongside
the saved column. Choose **Clear baseline** to start another comparison.

The two Pi wait rows are the median and 95th percentile of distinct sampled
engine updates in this tab. SSH p95 and the distinct FFT rate come from the
publisher and Pi over their own 10-second windows. PipeWire is the current
output estimate. The baseline lasts until cleared or the tab reloads.
No test sound plays and pinning does not change any settings.

## What to test in the garage

1. **Try Ethernet or 5 GHz on the laptop first.** The laptop used 2.4 GHz
   while the Pi already used 5 GHz. In 120 pings per destination, the gateway
   averaged 31.4 ms with a 121 ms maximum. The Pi averaged 30.1 ms with a
   114 ms maximum. Neither sample lost packets. Similar variation to both
   points makes the laptop-to-access-point path worth testing. Repeat with
   the same source and watch SSH p95, the buffer target and distinct frame rate.
2. **Compare the Bose route with wired AUX.** Keep the speaker level and
   effect comparable. Bluetooth playback can shift the sound later than the
   lights. The Pi’s Bluetooth feed is the fallback when laptop features expire.
3. **Measure the actual gap.** Record the real strip and a series of isolated
   clicks from the speaker together with a camera that captures synchronized
   audio. From the listening position, compare each sound onset in the waveform
   with the first frame of changing light. Use several events and report
   whether the lights lead or lag. At 60 fps each video frame spans 16.7 ms.
   Check camera A/V alignment with an in-frame hand clap if precision matters.

## Deployment

For an existing installation, back up local edits and update matching revisions
of the laptop and Pi code. Keep the Pi service’s existing output, group count
and configuration paths. The Pi changes are in `tools/spectrum_receiver.py`
and `RpiLightStripCodes/{addy_bluetooth,flow,punch,settings,spectrum}.py`.
Install `flow.py` alongside `settings.py` on both hosts and update
`tools/lights.py` for the optional `flow-speed` command. The laptop needs
the publisher, health and web tools along with the whole `web/` directory,
including its local Three.js modules.

Restart the Pi engine once with `sudo systemctl restart addy-bluetooth.service`.
On the laptop run the following to reconnect the receiver and reload Studio.

```sh
systemctl --user restart sound-lighting-spectrum.service sound-lighting-web.service
```

For a Flow-only update to an existing low-latency installation, leave
the spectrum publisher running. Restart the Pi LED service and the laptop
web service so their settings readers agree.

Refresh open Studio tabs once. Check **Signal** for the expected output,
fresh FFT frames and a moving receipt-to-render reading in Sound mode.
