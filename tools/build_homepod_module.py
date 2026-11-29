#!/usr/bin/env python3
"""Build the local PipeWire 1.6.8 HomePod compatibility module.

Usage: python3 tools/build_homepod_module.py /path/to/pipewire-1.6.8 /path/to/build
Uses installed development headers/libraries; does not install anything.
"""
import argparse
from pathlib import Path
import shlex
import subprocess


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError('Unexpected upstream source; patch anchor did not match once')
    return source.replace(old, new)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('build', type=Path)
    args = parser.parse_args()
    version = subprocess.check_output(
        ['pkg-config', '--modversion', 'libpipewire-0.3'], text=True).strip()
    if version != '1.6.8':
        parser.error('This backport is for installed PipeWire 1.6.8 only')
    src, build = args.source.resolve(), args.build.resolve()
    build.mkdir(parents=True, exist_ok=True)
    source = (src / 'src/modules/module-raop-sink.c').read_text()
    source = replace_once(source,
        'pw_properties_set(impl->headers, "User-Agent", DEFAULT_USER_NAME "/" PACKAGE_VERSION);',
        '''const char *user_agent = pw_properties_get(impl->props, "raop.user-agent");
	pw_properties_set(impl->headers, "User-Agent",
			user_agent ? user_agent : DEFAULT_USER_NAME "/" PACKAGE_VERSION);''')
    source = replace_once(source,
        'impl->timing_port = RAOP_UDP_TIMING_PORT;',
        '''impl->timing_port = pw_properties_get_uint32(impl->props,
				"raop.timing.port", RAOP_UDP_TIMING_PORT);''')
    # A configured timing port must be exclusive: never share it with LocalSend
    # or silently move to a different, firewall-blocked port if it is occupied.
    source = replace_once(source,
        'val = 1;\n\tif (setsockopt(fd, SOL_SOCKET, SO_REUSEADDR',
        '''val = (*port == pw_properties_get_uint32(impl->props, "raop.timing.port", 0)) ? 0 : 1;
	if (setsockopt(fd, SOL_SOCKET, SO_REUSEADDR''')
    source = replace_once(source,
        'if (ret < 0 && errno != EADDRINUSE) {',
        '''if (ret < 0 && (errno != EADDRINUSE ||
		    *port == pw_properties_get_uint32(impl->props, "raop.timing.port", 0))) {''')
    source = replace_once(source, 'struct pw_timer feedback_timer;',
        'struct pw_timer feedback_timer;\n\tstruct pw_timer reconnect_timer;\n\tbool destroying;')
    # The receiver's timeline must follow the samples actually transmitted,
    # rather than jumps in the shared Bluetooth/ALSA graph clock.
    source = replace_once(source, 'uint32_t sync_period;',
        'uint32_t sync_period;\n\tuint32_t next_rtp_timestamp;')
    source = replace_once(source,
        'rtptime = rtp_stream_get_time(impl->stream, &impl->rate);',
        'rtptime = rtp_stream_get_time(impl->stream, &impl->rate);\n\timpl->next_rtp_timestamp = rtptime;')
    source = replace_once(source, 'struct rtp_header *header;',
        'struct rtp_header *header, packet_header;\n\tuint8_t pcm[impl->mtu];\n\tsize_t pcm_size = 0;')
    source = replace_once(source,
        'header = (struct rtp_header*)iov[0].iov_base;',
        '''if (iovlen < 2 || iov[0].iov_len < sizeof(packet_header))
		return;
	memcpy(&packet_header, iov[0].iov_base, sizeof(packet_header));
	header = &packet_header;
	/* A ring-buffer wrap splits the PCM samples across two iovecs. */
	for (size_t i = 1; i < iovlen; i++) {
		if (iov[i].iov_len > sizeof(pcm) - pcm_size)
			return;
		if (iov[i].iov_len > 0)
			memcpy(pcm + pcm_size, iov[i].iov_base, iov[i].iov_len);
		pcm_size += iov[i].iov_len;
	}
	if (pcm_size == 0 || pcm_size % impl->stride != 0)
		return;
	header->timestamp = htonl(impl->next_rtp_timestamp);''')
    source = replace_once(source, 'n_frames = iov[1].iov_len / impl->stride;',
        'n_frames = pcm_size / impl->stride;\n\timpl->next_rtp_timestamp += n_frames;')
    source = replace_once(source,
        'len = write_codec_pcm(dst, (void *)iov[1].iov_base, n_frames);',
        'len = write_codec_pcm(dst, pcm, n_frames);')
    source = replace_once(source,
        'pw_log_debug("raop sending %zu", out_vec[0].iov_len + out_vec[1].iov_len + out_vec[2].iov_len);',
        'pw_log_debug("raop sending %u frames", n_frames);')
    source = replace_once(source,
        'static void connection_cleanup(struct impl *impl)\n{\n\timpl->ready = false;',
        '''static void connection_cleanup(struct impl *impl)
{
	impl->ready = false;
	impl->recording = false;
	pw_properties_set(impl->headers, "Session", NULL);
	pw_properties_set(impl->headers, "RTP-Info", NULL);''')
    source = replace_once(source, 'static void rtsp_disconnected(void *data)',
        '''static int rtsp_do_connect(struct impl *impl);
static void rtsp_retry_connect(void *data);

static void rtsp_schedule_reconnect(struct impl *impl)
{
	uint32_t delay = pw_properties_get_uint32(impl->props, "raop.reconnect.ms", 0);
	if (!impl->destroying && delay > 0 && impl->stream != NULL)
		pw_timer_queue_add(impl->timer_queue, &impl->reconnect_timer,
				NULL, (int64_t)delay * SPA_NSEC_PER_MSEC,
				rtsp_retry_connect, impl);
}

static void rtsp_retry_connect(void *data)
{
	struct impl *impl = data;
	if (!impl->destroying && !impl->connected && impl->stream != NULL &&
	    rtp_stream_get_state(impl->stream, NULL) == PW_STREAM_STATE_STREAMING) {
		pw_log_info("reconnecting dropped AirPlay session");
		rtsp_do_connect(impl);
	}
}

static void rtsp_disconnected(void *data)''')
    source = replace_once(source, 'static const struct rtp_stream_events stream_events = {',
        '''static void stream_open_connection(void *data, int *result)
{
	struct impl *impl = data;
	/* Format negotiation may try to connect while the stream is still
	 * PAUSED. Ensure a failed initial connection is retried on playback. */
	if (!impl->connected)
		rtsp_schedule_reconnect(impl);
	if (result != NULL)
		*result = 1;
}

static const struct rtp_stream_events stream_events = {''')
    source = replace_once(source, '.report_error = stream_report_error,',
        '.report_error = stream_report_error,\n\t.open_connection = stream_open_connection,')
    source = replace_once(source,
        'impl->connected = false;\n\tconnection_cleanup(impl);',
        'impl->connected = false;\n\tconnection_cleanup(impl);\n\trtsp_schedule_reconnect(impl);')
    source = replace_once(source, 'impl->connected = true;',
        'impl->connected = true;\n\tpw_timer_queue_cancel(&impl->reconnect_timer);')
    source = replace_once(source,
        'return pw_rtsp_client_connect(impl->rtsp, hostname, atoi(port), impl->session_id);',
        '''res = pw_rtsp_client_connect(impl->rtsp, hostname, atoi(port), impl->session_id);
	if (res < 0)
		rtsp_schedule_reconnect(impl);
	return res;''')
    source = replace_once(source, 'static int rtsp_do_teardown(struct impl *impl)\n{',
        'static int rtsp_do_teardown(struct impl *impl)\n{\n\tpw_timer_queue_cancel(&impl->reconnect_timer);')
    source = replace_once(source, 'static void impl_destroy(struct impl *impl)\n{',
        '''static void impl_destroy(struct impl *impl)
{
	impl->destroying = true;
	pw_timer_queue_cancel(&impl->reconnect_timer);''')
    (build / 'module-raop-sink.c').write_text(source)
    (build / 'config.h').write_text('#define PACKAGE_VERSION "1.6.8"\n#define HAVE_OPUS 1\n')
    flags = shlex.split(subprocess.check_output(
        ['pkg-config', '--cflags', '--libs', 'libpipewire-0.3', 'openssl', 'opus'], text=True))
    subprocess.run([
        'cc', '-std=gnu11', '-O2', '-g', '-fPIC', '-fvisibility=hidden', '-shared',
        '-Wl,-z,defs', '-D_GNU_SOURCE', f'-I{build}', f'-I{src}/src/modules',
        str(build / 'module-raop-sink.c'),
        str(src / 'src/modules/module-raop/rtsp-client.c'),
        str(src / 'src/modules/module-rtp/stream.c'),
        '-o', str(build / 'libpipewire-module-raop-sink.so'),
        *flags, '-lm', '-ldl', '-lrt'], check=True)
    print(build / 'libpipewire-module-raop-sink.so')


if __name__ == '__main__':
    main()
