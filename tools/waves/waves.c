// SPDX-License-Identifier: GPL-2.0
/*
 * waves - compute the coefficients of the "Waves MaxxAudio" speaker tuning (Pixel 6).
 *
 * Lets Google's libmahalcontroller.so compute them from waves_preset.mps, with the same call sequence as Android's
 * audio_waves_aoc.so (waves_init, set_waves_tuning_from_sink, StereoDefault; reverse engineering 2026-12-17), and writes
 * the finished block to stdout. oriole-speaker-tuning sends it to the AoC. Runs in a small bionic environment, without
 * devices and without privileges; build without the NDK: build.sh
 *
 *   waves <volume 0..1> <rotation 0|90|180|270> <output device> <audio mode> [bypass]
 *     output device: 1 earpiece, 2 speaker; audio mode like Android: 0 normal, 1 ringing, 2 call
 */
typedef unsigned long size_t; typedef long ssize_t;
int dprintf(int, const char *, ...); int strcmp(const char *, const char *);
double atof(const char *); int atoi(const char *);
void *dlopen(const char *, int); void *dlsym(void *, const char *); char *dlerror(void);
ssize_t write(int, const void *, size_t); void _exit(int);

#define INSTANCE 1	/* audio_platform_configuration.xml: audio_waves_aoc.so argu="Sink=SPK:1" */
enum { VOLUME = 0, ROTATION = 1, BYPASS = 6, DEVICE_AND_MODE = 0x100 };	/* IDs for ma_set_data */

static int blocks;

/* Callback: this is where Android sends the data to the AoC. 0 = accepted */
static int block(void *h, unsigned instance, const char *data, unsigned n, void *answer, unsigned *answer_n, void *ctx)
{
	if (answer_n)
		*answer_n = 0;
	if (blocks++ || instance != INSTANCE)
		return 0;
	while (n) {
		ssize_t r = write(1, data, n);

		if (r <= 0)
			return 1;
		data += r;
		n -= r;
	}
	return 0;
}

#define F(name) if (!(ma_##name = dlsym(l, "ma_" #name))) { dprintf(2, "ma_" #name " missing\n"); return 1; }
#define CHECK(x) if (!((x) & 1)) { dprintf(2, "error: %s\n", #x); return 1; }

int main(int argc, char **argv)
{
	void *l, *h = 0;
	static char ctx[4096];
	double volume;
	int rotation, action[2];
	char bypass;
	int (*ma_create)(void **, void *), (*ma_initialize)(void *, const char *, const char *, const char *, void *);
	int (*ma_set_data)(void *, int, int, const void *, int), (*ma_flush)(void *, int);
	int (*ma_wait_for_flush)(void *, int), (*ma_on_dsp_wakeup)(void *, int);

	if (argc < 5) {
		dprintf(2, "waves <volume> <rotation> <output device> <audio mode> [bypass]\n");
		return 2;
	}
	volume = atof(argv[1]);
	rotation = atoi(argv[2]);
	action[0] = atoi(argv[3]);
	action[1] = atoi(argv[4]);
	bypass = argc > 5 && !strcmp(argv[5], "bypass");
	l = dlopen("/vendor/lib64/libmahalcontroller.so", 2);
	if (!l) {
		dprintf(2, "dlopen: %s\n", dlerror());
		return 1;
	}
	F(create) F(initialize) F(set_data) F(flush) F(wait_for_flush) F(on_dsp_wakeup)
	CHECK(ma_create(&h, ctx));
	CHECK(ma_initialize(h, "/vendor/etc/waves_preset.mps", "", "/vendor/etc/waves_config.ini", block));
	CHECK(ma_wait_for_flush(h, INSTANCE));
	CHECK(ma_on_dsp_wakeup(h, INSTANCE));
	CHECK(ma_set_data(h, INSTANCE, BYPASS, &bypass, 1));
	CHECK(ma_set_data(h, INSTANCE, VOLUME, &volume, 8));
	CHECK(ma_set_data(h, INSTANCE, ROTATION, &rotation, 4));
	CHECK(ma_set_data(h, INSTANCE, DEVICE_AND_MODE, action, 8));
	CHECK(ma_flush(h, INSTANCE));
	CHECK(ma_wait_for_flush(h, INSTANCE));
	if (blocks != 1)
		dprintf(2, "%d blocks instead of one\n", blocks);
	_exit(blocks != 1);
	return 1;
}
