#ifndef BTPT_H
#define BTPT_H

#include <time.h>

#include <linux/input.h>
#include <linux/uinput.h>

#include <QFileSystemWatcher>
#include <QList>
#include <QMap>
#include <QMutex>
#include <QPair>
#include <QThread>
#include <QWaitCondition>

/* Swipe directions, in screen coordinates (X grows to the right, Y grows
 * downwards).  A contact that moves less than the threshold is a TAP. */
enum SwipeDirection {
	SWIPE_NONE = -1,
	SWIPE_LEFT = 0,
	SWIPE_RIGHT,
	SWIPE_UP,
	SWIPE_DOWN,
	SWIPE_TAP,
	SWIPE_COUNT
};

/* Tracks one contact (finger/pen down -> up) of a device that emulates a
 * touch screen, a pen or a mouse drag, to work out which way it moved. */
class SwipeTracker
{
public:
	int threshold = 0;          /* 0 = automatic, from the axis range */
	int autoThreshold = 10;

	unsigned contacts = 0;      /* bitmask of contact keys held */
	bool startPending = false;
	bool endPending = false;
	bool haveAbsX = false;
	bool haveAbsY = false;
	int curX = 0, curY = 0;     /* last known absolute position */
	int heldX = 0, heldY = 0;   /* position at the end of the last frame */
	int startX = 0, startY = 0;
	long relX = 0, relY = 0;    /* relative motion during the contact */
	long lastDx = 0, lastDy = 0; /* movement of the last contact */

	/* Feed one input event.  Returns the direction of a contact that just
	 * ended, or SWIPE_NONE. */
	SwipeDirection feed(const struct input_event &e);
};

class Device
{
public:
	int fd = -1;
	QString name;
	QString uniq;
	QList<QPair<struct input_event, QString>> cfg;
	QString swipe[SWIPE_COUNT];   /* method to invoke for each direction */
	bool hasSwipe = false;
	SwipeTracker tracker;
};

class BluetoothPageTurner : public QThread
{
	Q_OBJECT

	void run() override;

private:
	bool addDevice(
		const QString &name,
		const QString &uniq,
		const QString &handler);
	bool scanDevices();
	void trigger(const QString &method);
	QFileSystemWatcher watcher;
	/* Keyed by event handler ("event3"), so that every input device of a
	 * multi-collection Bluetooth device is handled, not only the first. */
	QMap<QString, Device> devices;
	QMutex mutex;
	QWaitCondition newDevice;
	int deviceChanges = 0;

public slots:
	void directoryChanged(const QString &path);

signals:
	void notify();
};

class TimeLastUsedUpdater : public QObject
{
	Q_OBJECT

public slots:
	void notify();
};

#endif /* BTPT_H */
