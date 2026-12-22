# oriole-audio - audio services for the Pixel 6 (google-oriole)
PREFIX     ?= /usr
SYSCONFDIR ?= /etc
LIBDIR     ?= $(PREFIX)/lib
PROGDIR     = $(LIBDIR)/oriole-audio
UNITDIR     = $(LIBDIR)/systemd/system

I755 = install -Dm755
I644 = install -Dm644

.PHONY: all install check

all:
	@echo "nothing to build; use 'make install DESTDIR=...' or 'make check'"

install:
	# programs
	$(I755) src/oriole-audio           $(DESTDIR)$(PROGDIR)/oriole-audio
	$(I755) src/oriole-speaker-tuning  $(DESTDIR)$(PROGDIR)/oriole-speaker-tuning
	$(I644) src/voice_tuning.py        $(DESTDIR)$(PROGDIR)/voice_tuning.py
	# units
	$(I644) systemd/oriole-audio.service           $(DESTDIR)$(UNITDIR)/oriole-audio.service
	$(I644) systemd/oriole-speaker-tuning.service  $(DESTDIR)$(UNITDIR)/oriole-speaker-tuning.service
	# configuration
	$(I644) config/google-oriole-aoc.conf  $(DESTDIR)$(PREFIX)/share/pulseaudio/alsa-mixer/profile-sets/google-oriole-aoc.conf
	$(I644) config/91-oriole-pulse.rules   $(DESTDIR)$(LIBDIR)/udev/rules.d/91-oriole-pulse.rules
	$(I644) config/90-oriole-48k.conf      $(DESTDIR)$(SYSCONFDIR)/pulse/daemon.conf.d/90-oriole-48k.conf
	# enable the services (wants symlinks)
	mkdir -p $(DESTDIR)$(UNITDIR)/multi-user.target.wants
	ln -sf ../oriole-audio.service           $(DESTDIR)$(UNITDIR)/multi-user.target.wants/oriole-audio.service
	ln -sf ../oriole-speaker-tuning.service  $(DESTDIR)$(UNITDIR)/multi-user.target.wants/oriole-speaker-tuning.service

check:
	for f in src/oriole-audio tools/waves/build.sh; do sh -n $$f || exit 1; done
	for f in src/oriole-speaker-tuning src/voice_tuning.py tests/*.py; do \
		python3 -I -c 'import ast, sys; ast.parse(open(sys.argv[1]).read(), sys.argv[1])' $$f || exit 1; done
	python3 -B tests/test_voice_tuning.py
	python3 -B tests/test_factory_calibration.py
