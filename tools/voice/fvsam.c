// SPDX-License-Identifier: GPL-2.0
/*
 * fvsam - fetch the voice tuning (Fortemedia) for a call from Android's HANDSET.dat, HANDSFREE.dat and BLUETOOTH.dat (Pixel 6).
 *
 * Calls libfvsam_prm_parser.so like Android's audio_fortemedia_aoc.so (forte_init, get_tuning; reverse engineering 2026-12-17)
 * and writes
 *   "FVS1", u32 length transmit, u32 length receive, u32 length volume table, u32 steps, u32 extra, u32 MCPS, then the data
 * to stdout.   fvsam <device: 0 earpiece, 32 speaker, 67/68 Bluetooth> <bandwidth: 8000|16000|32000|48000>
 * Built without the NDK like tools/waves (tools/waves/build.sh <dir> tools/voice/fvsam.c), runs with qemu-aarch64 (see tools/README.md).
 */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef unsigned long size_t;
int dprintf(int, const char *, ...); int atoi(const char *);
void *dlopen(const char *, int); void *dlsym(void *, const char *); char *dlerror(void);
long write(int, const void *, size_t); void _exit(int);

struct request { u8 client, device, condition, direction; u32 rate; };
struct answer {
	const void *tx; u32 tx_n, p0;
	const void *rx; u32 rx_n, p1;
	const void *rx1; u32 rx1_n, p2;
	const void *steps; u32 steps_n, p3;
	u16 count, p4; u32 extra;
	const void *steps1; u32 steps1_n; u16 p5, count1; u32 p6, p7;
	u32 mcps, p8;
};
struct handle;
struct handle { const struct { int (*start)(struct handle *, const char *); int (*load)(struct handle *, struct request *, struct answer *); } *ops; };

int main(int argc, char **argv)
{
	static struct answer a;
	struct request f = { 0, 0, 0, 2, 0 };
	struct handle *(*get)(void), *h;
	void *l = dlopen("/vendor/lib64/libfvsam_prm_parser.so", 2);
	u32 head[7];
	int r;

	if (argc < 3)
		return 2;
	if (!l || !(get = dlsym(l, "fvsam_parser_get_handle"))) {
		dprintf(2, "%s\n", dlerror());
		return 1;
	}
	h = get();
	if (!h || (r = h->ops->start(h, "/vendor/etc/aoc/"))) {
		dprintf(2, "parser does not start\n");
		return 1;
	}
	f.device = atoi(argv[1]);
	f.rate = atoi(argv[2]);
	r = h->ops->load(h, &f, &a);
	dprintf(2, "device %d, %u Hz: %d, transmit %u, receive %u/%u, table %u/%u with %u/%u steps, extra %#x, MCPS %u\n", f.device, f.rate, r,
		a.tx_n, a.rx_n, a.rx1_n, a.steps_n, a.steps1_n, a.count, a.count1, a.extra, a.mcps);
	if (r)
		return 1;
	head[0] = 0x31535646; head[1] = a.tx_n; head[2] = a.rx_n; head[3] = a.steps_n;
	head[4] = a.count; head[5] = a.extra; head[6] = a.mcps;
	write(1, head, sizeof(head));
	write(1, a.tx, a.tx_n);
	write(1, a.rx, a.rx_n);
	write(1, a.steps, a.steps_n);
	_exit(0);
	return 0;
}
