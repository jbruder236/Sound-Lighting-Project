"""Compile and exercise the real RAOP packet function, without a speaker.

Usage: python tests/manual_homepod_packets.py BUILD_DIRECTORY PIPEWIRE_SOURCE
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def main(build, upstream):
    source = (build / 'module-raop-sink.c').read_text()
    bit_writer = source[source.index('static inline void bit_writer('):source.index('static int aes_encrypt(')]
    codec = source[source.index('static int write_codec_pcm('):source.index('static ssize_t send_packet(')]
    sender = source[source.index('static void stream_send_packet('):source.index('static int create_udp_socket(')]
    harness = r'''
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <arpa/inet.h>
#include "module-rtp/rtp.h"
#define pw_log_warn(...) ((void)0)
#define pw_log_debug(...) ((void)0)
enum { CODEC_PCM, CODEC_ALAC, CRYPTO_RSA, PROTO_TCP, PROTO_UDP };
struct impl {
    unsigned mtu, stride, recording, sync, sync_period, codec, encryption, protocol;
    uint32_t next_rtp_timestamp;
    int server_fd;
};
static unsigned char captured[4096];
static size_t captured_size;
static uint32_t sync_timestamp;
static int send_udp_sync_packet(struct impl *i, uint32_t t, unsigned first) {
    sync_timestamp = t; return 0;
}
static int aes_encrypt(struct impl *i, uint8_t *b, int n) { return n; }
static ssize_t send_packet(int fd, struct msghdr *m) {
    captured_size = 0;
    for (size_t i = 0; i < m->msg_iovlen; i++) {
        memcpy(captured + captured_size, m->msg_iov[i].iov_base, m->msg_iov[i].iov_len);
        captured_size += m->msg_iov[i].iov_len;
    }
    return captured_size;
}
'''
    checks = r'''
static uint32_t bits(const uint8_t *p, unsigned start, unsigned n) {
    uint32_t value = 0;
    for (unsigned j = 0; j < n; j++)
        value = (value << 1) | ((p[(start+j)/8] >> (7-(start+j)%8)) & 1);
    return value;
}
int main(void) {
    struct impl impl = { .mtu=1448, .stride=4, .recording=1,
        .sync_period=1, .codec=CODEC_PCM, .protocol=PROTO_UDP,
        .next_rtp_timestamp=1000 };
    uint8_t pcm[1408];
    for (unsigned j=0; j<sizeof(pcm); j++) pcm[j]=(j*17+3)&255;
    uint32_t input_timestamps[] = { 1000, 3000000000U, 20, 0xfffffff0U };
    uint32_t expected = 1000;
    int failures = 0;
    for (unsigned trial=0; trial<4; trial++) {
        struct rtp_header h = { .v=2, .m=1, .timestamp=htonl(input_timestamps[trial]) };
        struct iovec iov[] = {{&h,12},{pcm,trial==0?512:1408},{pcm+512,trial==0?896:0}};
        if (trial==3) impl.next_rtp_timestamp=expected=0xfffffff0U;
        stream_send_packet(&impl,iov,3);
        uint32_t timestamp=ntohl(((struct rtp_header*)captured)->timestamp);
        uint32_t frames=bits(captured+12,23,32);
        if (timestamp!=expected || sync_timestamp!=expected) {
            fprintf(stderr,"FAIL timestamp continuity trial %u: got %u expected %u\n",trial,timestamp,expected);
            failures++;
        }
        if (frames!=352) {
            fprintf(stderr,"FAIL wrapped PCM: encoded %u of 352 frames\n",frames);
            failures++;
        } else {
            for (unsigned j=0;j<704;j++) {
                unsigned sample=pcm[2*j] | (pcm[2*j+1]<<8);
                if (bits(captured+12,55+16*j,16)!=sample) {
                    fprintf(stderr,"FAIL PCM sample %u\n",j); failures++; break;
                }
            }
        }
        if (ntohl(h.timestamp)!=input_timestamps[trial]) {
            fprintf(stderr,"FAIL modified caller's RTP header\n"); failures++;
        }
        expected+=352;
        if (trial==3 && impl.next_rtp_timestamp!=expected) {
            fprintf(stderr,"FAIL timestamp wraparound\n"); failures++;
        }
    }
    if (failures) return 1;
    puts("PASS: complete wrapped PCM, continuous RTP/sync timestamps, timestamp wraparound, unchanged input header");
    return 0;
}
'''
    with tempfile.TemporaryDirectory(prefix='homepod-packet-test-') as directory:
        test = Path(directory) / 'test.c'
        test.write_text(harness + bit_writer + codec + sender + checks)
        binary = Path(directory) / 'test'
        subprocess.run(['cc', '-std=gnu11', '-O1', '-fsanitize=address,undefined',
                        '-I' + str(upstream / 'src/modules'), str(test), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True,
                       env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('upstream', type=Path)
    args = parser.parse_args()
    main(args.build, args.upstream)
