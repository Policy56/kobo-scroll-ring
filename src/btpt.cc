#include <string.h>
#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <time.h>
#include <stdlib.h>
#include <cstddef>
#include <cstdlib>
#include <sys/ioctl.h>
#include <sys/stat.h>

#include <linux/uinput.h>

#include <NickelHook.h>

#include <QApplication>
#include <QDir>
#include <QFileSystemWatcher>
#include <QFile>
#include <QRegExp>
#include <QWidget>
#include <QTextStream>
#include <QThread>

#include "btpt.h"
#include "eventcodes.h"

/* Directory in which to look for device configuration */
#define BTPT_DIR "/mnt/onboard/.btpt/"

/* Stop Bluetooth heartbeat after this many seconds of inactivity */
#define BLUETOOTH_TIMEOUT (10*60)

/* Time of the last page turn, for the Bluetooth heartbeat */
static struct timespec last_event = { 0, 0 };

static const char *swipeNames[SWIPE_COUNT] = {
	"LEFT", "RIGHT", "UP", "DOWN", "TAP"
};

/* Suffixes that recent kernels append to the names of the input devices of a
 * multi-collection HID device ("J06 Consumer Control", ...).  A configuration
 * file named after the bare Bluetooth name also applies to those. */
static const char *nameSuffixes[] = {
	" Consumer Control", " System Control", " Wireless Radio Control",
	" Keyboard", " Keypad", " Mouse", " Touchscreen", " Touchpad",
	" Stylus", " Pen", " Gamepad", " Joystick", " Dial", " UNKNOWN",
	NULL
};

static void *(*BluetoothHeartbeat)(void *, long long);
static void (*BluetoothHeartbeat_beat)(void *);

static void *(*MainWindowController_sharedInstance)();
static QWidget *(*MainWindowController_currentView)(void *);

static QObject *(*PowerManager_sharedInstance)();
static int (*PowerManager_filter)(QObject *, QObject *, QEvent *);
static QEvent::Type (*TimeEvent_eventType)();

static void invokeMainWindowController(const char *method)
{
	QString name = QString();
	void *mwc = MainWindowController_sharedInstance();
	if (!mwc) {
		nh_log("invalid MainWindowController");
		return;
	}
	QWidget *cv = MainWindowController_currentView(mwc);
	if (!cv) {
		nh_log("invalid View");
		return;
	}
	name = cv->objectName();
	if (name == "ReadingView") {
		nh_log("%s", method);
		QMetaObject::invokeMethod(cv, method, Qt::QueuedConnection);
	}
	else {
		nh_log("not reading view");
	}
}

/* Keys whose press/release delimit a contact: touch screens and pens report
 * BTN_TOUCH / BTN_TOOL_*, rings that emulate a mouse drag report BTN_LEFT. */
static unsigned contactBit(int code)
{
	switch (code) {
	case BTN_TOUCH:       return 1;
	case BTN_TOOL_PEN:    return 2;
	case BTN_TOOL_FINGER: return 4;
	case BTN_LEFT:        return 8;
	default:              return 0;
	}
}

SwipeDirection SwipeTracker::feed(const struct input_event &e)
{
	switch (e.type) {
	case EV_KEY: {
		unsigned bit = contactBit(e.code);
		if (!bit || e.value == 2) {
			break;
		}
		unsigned before = contacts;
		if (e.value) {
			contacts |= bit;
		}
		else {
			contacts &= ~bit;
		}
		if (!before && contacts) {
			/* The position of this contact is only complete at the
			 * end of the current frame (SYN_REPORT). */
			startPending = true;
			endPending = false;
			relX = relY = 0;
		}
		else if (before && !contacts) {
			endPending = true;
		}
		break;
	}
	case EV_ABS:
		/* The kernel only reports values that changed, so the current
		 * position is remembered across contacts. */
		if (e.code == ABS_X) {
			curX = e.value;
			haveAbsX = true;
		}
		else if (e.code == ABS_Y) {
			curY = e.value;
			haveAbsY = true;
		}
		else if (e.code == ABS_MT_POSITION_X && !haveAbsX) {
			curX = e.value;
		}
		else if (e.code == ABS_MT_POSITION_Y && !haveAbsY) {
			curY = e.value;
		}
		break;
	case EV_REL:
		/* Only motion while the contact is held (the release frame
		 * is ignored, like for absolute positions below) */
		if (contacts || startPending) {
			if (e.code == REL_X) {
				relX += e.value;
			}
			else if (e.code == REL_Y) {
				relY += e.value;
			}
		}
		break;
	case EV_SYN: {
		if (e.code != SYN_REPORT) {
			break;
		}
		bool startedNow = false;
		if (startPending) {
			startX = curX;
			startY = curY;
			startPending = false;
			startedNow = true;
		}
		if (endPending) {
			endPending = false;
			/* The end of the contact is where it was in the last
			 * frame while still held: some rings move the "finger"
			 * in the release frame itself (the J06 jumps to Y=0
			 * when its OK button is released), which would turn a
			 * tap into a swipe. */
			int endX = startedNow ? startX : heldX;
			int endY = startedNow ? startY : heldY;
			heldX = curX;
			heldY = curY;
			lastDx = (long)(endX - startX) + relX;
			lastDy = (long)(endY - startY) + relY;
			long t = threshold > 0 ? threshold : autoThreshold;
			long ax = labs(lastDx), ay = labs(lastDy);
			if (ax < t && ay < t) {
				return SWIPE_TAP;
			}
			if (ax >= ay) {
				return lastDx < 0 ? SWIPE_LEFT : SWIPE_RIGHT;
			}
			return lastDy < 0 ? SWIPE_UP : SWIPE_DOWN;
		}
		heldX = curX;
		heldY = curY;
		break;
	}
	}
	return SWIPE_NONE;
}

static bool openConfig(QFile &cfg, const QString &name, const QString &uniq)
{
	/* A file named after the Bluetooth address takes precedence */
	QStringList list = QDir(BTPT_DIR).entryList(QDir::Files);
	for (int i = 0; i < list.size(); ++i) {
		QString filename = list.at(i);
		if (!uniq.isEmpty() && filename.toLower() == uniq.toLower()) {
			cfg.setFileName(BTPT_DIR + filename);
			return cfg.open(QIODevice::ReadOnly | QIODevice::Text);
		}
	}

	/* Then the device name, with and without a kernel-added suffix */
	cfg.setFileName(BTPT_DIR + name);
	if (cfg.open(QIODevice::ReadOnly | QIODevice::Text)) {
		return true;
	}
	for (int i = 0; nameSuffixes[i]; i++) {
		if (name.endsWith(nameSuffixes[i])) {
			QString bare = name.left(
				name.size() - (int)strlen(nameSuffixes[i]));
			cfg.setFileName(BTPT_DIR + bare);
			if (cfg.open(QIODevice::ReadOnly | QIODevice::Text)) {
				return true;
			}
		}
	}
	return false;
}

bool BluetoothPageTurner::addDevice(
	const QString &name, const QString &uniq, const QString &handler)
{
	int fd;

	if (devices.contains(handler)) {
		return false;
	}

	QFile cfg;
	if (!openConfig(cfg, name, uniq)) {
		nh_log("no configuration for \"%s\" (%s)",
		       name.toStdString().c_str(),
		       uniq.toStdString().c_str());
		return false;
	}

	QString path = "/dev/input/" + handler;
	fd = open(path.toStdString().c_str(), O_RDONLY | O_NONBLOCK);
	if (fd < 0) {
		nh_log("error opening %s", path.toStdString().c_str());
		return false;
	}

	/* Found a config file and a /dev/input handler, so configure device */
	Device &device = devices[handler];
	device.fd = fd;
	device.name = name;
	device.uniq = uniq;
	device.cfg.clear();
	device.hasSwipe = false;
	for (int i = 0; i < SWIPE_COUNT; i++) {
		device.swipe[i] = QString();
	}
	device.tracker = SwipeTracker();

	/* Default swipe threshold: 5% of the largest absolute axis */
	struct input_absinfo ai;
	int range = 0;
	if (ioctl(fd, EVIOCGABS(ABS_X), &ai) == 0) {
		range = ai.maximum - ai.minimum;
	}
	if (ioctl(fd, EVIOCGABS(ABS_Y), &ai) == 0 &&
	    ai.maximum - ai.minimum > range) {
		range = ai.maximum - ai.minimum;
	}
	device.tracker.autoThreshold = range > 20 ? range / 20 : 10;

	QByteArray text = cfg.readAll();
	cfg.close();
	QTextStream in(&text);

	while (!in.atEnd()) {
		/* Configuration file format, one per line:
		 *
		 *   METHOD TYPE CODE VALUE
		 *       Invoke METHOD on the reading view when an input
		 *       event matches TYPE, CODE and VALUE (which can be
		 *       #defines from <linux/input-event-codes.h>).
		 *
		 *   METHOD SWIPE DIRECTION
		 *       Invoke METHOD when a contact (touch, pen or mouse
		 *       drag) ends after moving LEFT, RIGHT, UP or DOWN, or
		 *       hardly moving at all (TAP).
		 *
		 *   SWIPE_THRESHOLD N
		 *       Minimum distance of a swipe, in device units.
		 *
		 * Empty lines and lines starting with # are ignored.
		 */

		QString line = in.readLine().trimmed();
		if (line.isEmpty() || line.startsWith('#')) {
			continue;
		}
		QList<QString> parts =
			line.split(QRegExp("\\s+"), QString::SkipEmptyParts);

		if (parts.size() == 2 &&
		    parts[0].toUpper() == "SWIPE_THRESHOLD") {
			bool ok;
			int t = parts[1].toInt(&ok, 0);
			if (ok && t > 0) {
				device.tracker.threshold = t;
			}
			else {
				nh_log("invalid threshold: %s",
				       line.toStdString().c_str());
			}
			continue;
		}

		if (parts.size() == 3 && parts[1].toUpper() == "SWIPE") {
			int dir = -1;
			for (int i = 0; i < SWIPE_COUNT; i++) {
				if (parts[2].toUpper() == swipeNames[i]) {
					dir = i;
				}
			}
			if (dir < 0) {
				nh_log("invalid swipe direction: %s",
				       line.toStdString().c_str());
				continue;
			}
			device.swipe[dir] = parts[0];
			device.hasSwipe = true;
			continue;
		}

		if (parts.size() != 4) {
			nh_log("invalid config line: %s",
			       line.toStdString().c_str());
			continue;
		}

		struct input_event event;
		memset(&event, 0, sizeof(event));
		bool ok;

		event.type = parseEventCode(&ok, parts[1]);
		if (!ok) {
			nh_log("invalid type: %s",
			       parts[1].toStdString().c_str());
			continue;
		}

		event.code = parseEventCode(&ok, parts[2]);
		if (!ok) {
			nh_log("invalid code: %s",
			       parts[2].toStdString().c_str());
			continue;
		}

		event.value = parseEventCode(&ok, parts[3]);
		if (!ok) {
			nh_log("invalid value: %s",
			       parts[3].toStdString().c_str());
			continue;
		}

		QPair<struct input_event, QString> map(event, parts[0]);
		device.cfg.append(map);
	}

	nh_log("acquired device %s: \"%s\" %s (%d mappings, swipe %s, "
	       "threshold %d)",
	       handler.toStdString().c_str(),
	       name.toStdString().c_str(),
	       uniq.toStdString().c_str(),
	       device.cfg.size(),
	       device.hasSwipe ? "on" : "off",
	       device.tracker.threshold > 0 ? device.tracker.threshold
	                                    : device.tracker.autoThreshold);

	return true;
}

void BluetoothPageTurner::directoryChanged(const QString &path)
{
	(void)path;
	mutex.lock();
	deviceChanges++;
	newDevice.wakeAll();
	mutex.unlock();
}

bool BluetoothPageTurner::scanDevices()
{
	bool devicesAdded = false;

	QFile file("/proc/bus/input/devices");
	if (!file.open(QIODevice::ReadOnly | QIODevice::Text)) {
		nh_log("error opening /proc/bus/input/devices");
		return devicesAdded;
	}

	nh_log("checking /proc/bus/input/devices for new devices");

	QByteArray text = file.readAll();

	file.close();

	QTextStream in(&text);
	QString i;
	QString u;
	QString n;
	while (!in.atEnd()) {
		QString line = in.readLine();
		QString type = line.section(": ", 0, 0);
		if (type == "I") {
			i = line.section(": ", 1);
			u = QString();
			n = QString();
		}
		else if (type == "U") {
			/* Bluetooth address without the ':'s */
			u = line.section(": Uniq=", 1);
			u.remove(':');
		}
		else if (type == "N") {
			/* Bluetooth name without surrounding double-quotes */
			n = line.section(": Name=", 1);
			n.chop(1);
			n.remove(0, 1);
		}
		else if (type == "H") {
			/* Skip if not Bluetooth device */
			if (!i.startsWith("Bus=0005 ")) {
				continue;
			}

			/* Configure the device */
			nh_log("found %s \"%s\"", i.toStdString().c_str(),
			       n.toStdString().c_str());
			QList<QString> handlers =
				line.section("Handlers=", 1).split(" ");
			foreach(const QString &handler, handlers) {
				if (handler.startsWith("event")) {
					devicesAdded |=
						addDevice(n, u, handler);
				}
			}
		}
	}

	nh_log("devices scanned");

	return devicesAdded;
}

void BluetoothPageTurner::trigger(const QString &method)
{
	/* Update Bluetooth heartbeat time */
	clock_gettime(CLOCK_MONOTONIC, &last_event);

	/* Update PowerManager::timeLastUsed */
	emit notify();

	/* Invoke the configured method (keep the bytes alive meanwhile) */
	QByteArray m = method.toLatin1();
	invokeMainWindowController(m.constData());
}

void BluetoothPageTurner::run()
{
	void *bluetoothHeartbeat = NULL;
	fd_set rfds;
	struct timeval tv;
	struct timespec now = { 0, 0 };

	nh_log("starting (swipe edition)");

	/* FileSystemWatcher will increment devicesChanges and wake us up when
	 * /dev/input changes */
	QObject::connect(
		&watcher, &QFileSystemWatcher::directoryChanged,
		this, &BluetoothPageTurner::directoryChanged);
	watcher.addPath("/dev/input");

	while (1) {
		struct input_event evs[64];
		int ret;

		/* Scan input devices for new devices */
		mutex.lock();
		if (deviceChanges == 0 && devices.empty()) {
			nh_log("waiting for input devices");
			newDevice.wait(&mutex);
			deviceChanges = 0;
			mutex.unlock();
			if (!scanDevices()) {
				continue;
			}
		}
		else if (deviceChanges > 0) {
			deviceChanges = 0;
			mutex.unlock();
			if (!scanDevices() && devices.empty()) {
				continue;
			}
		}
		else {
			mutex.unlock();
		}

		/* Bluetooth heartbeat to prevent Bluetooth from turning off */
		clock_gettime(CLOCK_MONOTONIC, &now);
		if (last_event.tv_sec > 0 &&
		    now.tv_sec - last_event.tv_sec < BLUETOOTH_TIMEOUT) {
			if (bluetoothHeartbeat == NULL) {
				bluetoothHeartbeat = alloca(1024);
				new(bluetoothHeartbeat) QObject();
				BluetoothHeartbeat(bluetoothHeartbeat, 0);
			}
			BluetoothHeartbeat_beat(bluetoothHeartbeat);
		}

		/* Poll devices for input events */
		tv.tv_sec = 1;
		tv.tv_usec = 0;

		FD_ZERO(&rfds);

		foreach(const Device &device, devices.values()) {
			FD_SET(device.fd, &rfds);
		}

		ret = select(FD_SETSIZE, &rfds, NULL, NULL, &tv);
		if (ret <= 0) {
			continue;
		}

		/* Process events for each device */
		for (auto it = devices.begin(); it != devices.end();) {
			Device &device = it.value();

			if (!FD_ISSET(device.fd, &rfds)) {
				it++;
				continue;
			}

			ssize_t len = read(device.fd, evs, sizeof(evs));
			if (len < 0 && (errno == EAGAIN ||
			                errno == EWOULDBLOCK ||
			                errno == EINTR)) {
				it++;
				continue;
			}
			if (len < (ssize_t)sizeof(struct input_event)) {
				nh_log("lost device %s",
				       it.key().toStdString().c_str());
				close(device.fd);
				it = devices.erase(it);
				continue;
			}

			bool lost = false;
			int count = len / sizeof(struct input_event);
			for (int k = 0; k < count; k++) {
				const struct input_event &e = evs[k];

				if (e.type == 0x00 &&
				    e.code == 0x00 &&
				    e.value == 0x0001) {
					lost = true;
					break;
				}

				/* Exact event mappings */
				for (int i = 0; i < device.cfg.size(); i++) {
					const struct input_event &test =
						device.cfg[i].first;
					if (e.type == test.type &&
					    e.code == test.code &&
					    e.value == test.value) {
						trigger(device.cfg[i].second);
					}
				}

				/* Swipe detection */
				SwipeDirection dir = device.tracker.feed(e);
				if (dir != SWIPE_NONE) {
					nh_log("swipe %s (dx=%ld dy=%ld)",
					       swipeNames[dir],
					       device.tracker.lastDx,
					       device.tracker.lastDy);
					if (device.hasSwipe &&
					    !device.swipe[dir].isEmpty()) {
						trigger(device.swipe[dir]);
					}
				}
			}

			if (lost) {
				nh_log("lost device %s",
				       it.key().toStdString().c_str());
				close(device.fd);
				it = devices.erase(it);
				continue;
			}

			it++;
		}
	}
}

void TimeLastUsedUpdater::notify()
{
	/* Update PowerManager::timeLastUsed to prevent sleep */
	QEvent timeEvent(TimeEvent_eventType());

	QObject *pm = PowerManager_sharedInstance();
	if (pm == NULL) {
		nh_log("invalid PowerManager");
		return;
	}

	PowerManager_filter(pm, this, &timeEvent);
}

static int btpt_init()
{
	mkdir(BTPT_DIR, 0755);
	TimeLastUsedUpdater *timeLastUsedUpdater = new TimeLastUsedUpdater();
	BluetoothPageTurner *btpt = new BluetoothPageTurner();
	QObject::connect(
		btpt, &BluetoothPageTurner::notify,
		timeLastUsedUpdater, &TimeLastUsedUpdater::notify,
		Qt::QueuedConnection);
	QObject::connect(
		btpt, &QThread::finished,
		btpt, &QObject::deleteLater);
	QObject::connect(
		btpt, &QThread::finished,
		timeLastUsedUpdater, &QObject::deleteLater);
	btpt->start();

	return 0;
}

static struct nh_info btpt_info = {
	.name           = "BluetoothPageTurner",
	.desc           = "Turn pages with Bluetooth device (swipe edition)",
	.uninstall_flag = BTPT_DIR "/uninstall",
};

static struct nh_hook btpt_hook[] = {
	{0},
};

static struct nh_dlsym btpt_dlsym[] = {
	{
		.name = "_ZN18BluetoothHeartbeatC1Ex",
		.out = nh_symoutptr(BluetoothHeartbeat)
	},
	{
		.name = "_ZN18BluetoothHeartbeat4beatEv",
		.out = nh_symoutptr(BluetoothHeartbeat_beat)
	},
	{
		.name = "_ZN20MainWindowController14sharedInstanceEv",
		.out = nh_symoutptr(MainWindowController_sharedInstance)
	},
	{
		.name = "_ZNK20MainWindowController11currentViewEv",
		.out = nh_symoutptr(MainWindowController_currentView)
	},
	{
		.name = "_ZN9TimeEvent9eventTypeEv",
		.out = nh_symoutptr(TimeEvent_eventType)
	},
	{
		.name = "_ZN12PowerManager14sharedInstanceEv",
		.out = nh_symoutptr(PowerManager_sharedInstance)
	},
	{
		.name = "_ZN12PowerManager6filterEP7QObjectP6QEvent",
		.out = nh_symoutptr(PowerManager_filter)
	},
	{0},
};

NickelHook(
	.init  = btpt_init,
	.info  = &btpt_info,
	.hook  = btpt_hook,
	.dlsym = btpt_dlsym,
)
