# HomePod and Pi output

The laptop has a persistent `Garage-HomePod-and-Pi` output (`garage_homepod_pi`).
It sends audio to the Bluetooth Pi `DC:A6:32:04:6E:C9` and the HomePod advertising
the AirPlay identity `4A18E8C01B66` (currently named `meli ball`). It does not include
the laptop AUX jack. `Garage-AUX-and-Pi` remains available separately.

The PipeWire configuration is in `install/60-garage-homepod.conf`, installed as
`~/.config/pipewire/pipewire.conf.d/60-garage-homepod.conf`. Discovery follows the
HomePod's advertised address, and the combine rules attach returning devices
automatically. Latency compensation is enabled; acoustic synchronization has
not been measured.

The garage audio service now preserves the selected output in watch mode. Its
explicit one-shot command still selects AUX and Pi. The service also moves only
the `Sound Lighting Spectrum` capture stream between the two garage monitors
as the selected output changes.

## AirPlay support installed without administrator access

The matching `pipewire-zeroconf` package was unavailable on the configured mirror,
so version `1:1.6.8-1` was retrieved from the official Arch package archive. Its
SHA256 matched the local pacman repository database:
`75e55d40a4f8d16653992d4819a3fc0a0b7d05c7c436e94a5f03f1f20a6ce066`.

Only the RAOP discovery/sink modules, package metadata, and license were copied
into `~/.local/lib/pipewire-homepod/1.6.8/`. The user service drop-in
`~/.config/systemd/user/pipewire.service.d/60-homepod-modules.conf` adds this
directory after `/usr/lib/pipewire-0.3` in `PIPEWIRE_MODULE_DIR`. No root password
was used and pacman's installed-package database was not changed.

### HomePod OS 27 compatibility and firewall

The packaged 1.6.8 sink needed two local fixes. The HomePod returned
`403 Forbidden` to `OPTIONS` with `User-Agent: PipeWire/1.6.8`; the identical
probe with `AirPlay/380.20.1` returned `200 OK`. Once that was corrected, the
HomePod's setup timed out because UFW dropped its UDP timing requests to local
port 6002 (confirmed in the kernel journal).

`tools/build_homepod_module.py` rebuilds only the RAOP sink from the upstream
1.6.8 source, adding configurable `raop.user-agent`, `raop.timing.port`, and
`raop.reconnect.ms`.
The original packaged binary is retained beside it as
`libpipewire-module-raop-sink.so.packaged`.

Source archive:
`https://github.com/PipeWire/pipewire/archive/refs/tags/1.6.8.tar.gz`

Archive SHA256:
`8181172a1d95131f6af8bbc0b98f90b2a33349b042b84c3ce57dd5d11348cc58`

Build using the installed PipeWire 1.6.8 headers and libraries:

```sh
python3 tools/build_homepod_module.py /path/to/pipewire-1.6.8 /path/to/build
```

The installed configuration uses timing port 53317, which was already allowed
by UFW and unused. The patch binds that port exclusively and fails explicitly
if occupied. **LocalSend cannot use UDP port 53317 at the same time.** No firewall
rules were changed. A future administrator can instead allow HomePod timing
traffic on UDP 6002 and remove `raop.timing.port` from the configuration.

After a system PipeWire upgrade, update the local modules to match, or migrate
to a packaged release supporting the required HomePod identifier plus a firewall
rule for its timing port. Packaged modules take precedence over this local
fallback; installing the unpatched 1.6.8 package would lose these fixes.

### Dropped-session recovery

A subsequent dropout left the HomePod sink marked `RUNNING` even though the
RTSP connection and UDP sockets were gone. The original module did not reconnect
on disconnect and retained its recording state. The local module now clears that
state and the old Session/RTP-Info headers, and retries a dropped session after
five seconds while the stream remains active. It cancels pending retry timers
when playback stops, a connection succeeds, or the module is destroyed.

The real rebuilt module passed an isolated integration test: a local simulated
receiver forcibly closed the first two accepted recording sessions; the same
sink established a third session with no stale Session headers. To rerun:

```sh
python3 tests/manual_homepod_reconnect.py /path/to/build
```

The test creates a temporary virtual sink and sends silence to its local fake
receiver; it requires access to the running user audio session. The garage
watcher also preserves the selected output across Bluetooth profile recovery.

An additional startup failure was reproduced after the laptop temporarily lost
its network route: initial format negotiation attempted to connect while the
stream was still paused, so the first reconnect implementation never queued a
retry. The module now queues that retry regardless of the current stream state
and also schedules recovery when playback starts. The callback still connects
only while playback is active. This regression test failed with zero recording
sessions on the previous module and is exercised with:

```sh
python3 tests/manual_homepod_reconnect.py /path/to/build --fail-first-connect
```

This option injects one `ENETUNREACH` error into only the isolated test worker's
first connection, followed by the same two receiver disconnects. It does not
alter the laptop's network or firewall.

### Complete packets and continuous playback timestamps

The local sender also gathers all PCM payload iovecs before encoding. Upstream
1.6.8's RAOP callback used only the first PCM segment, losing the second segment
when the RTP ring buffer wrapped. A packet regression test reproduced 128 frames
sent from a 352-frame split buffer. The sender now emits all 352 frames.

Each recording session starts its outgoing timestamp at the value announced in
RECORD, then advances by the number of transmitted audio frames. This prevents
Bluetooth/ALSA graph-clock jumps from jumping the HomePod's playback timeline.
The same timestamp is used for RTP audio and synchronization packets. This is a
local compatibility patch, not an assertion that all HomePod dropout causes are
resolved.

`tests/manual_homepod_packets.py BUILD SOURCE` compiles the actual packet sender
and encoder with address/undefined-behavior checks. It verifies wrapped-buffer
sample contents, clock discontinuities, 32-bit timestamp rollover, and that the
caller's RTP header is unchanged. The previous module fails these checks; the
corrected module passes them and the existing network-recovery integration test.
The pre-change binary is retained as `.so.before-packet-continuity`.

To remove this addition, delete the two `60-` configuration files listed above,
then run `systemctl --user daemon-reload` and restart the PipeWire services.
The existing AUX/Pi setup remains separate.
